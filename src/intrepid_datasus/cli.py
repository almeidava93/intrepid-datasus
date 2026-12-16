"""datasus — download and query DATASUS data: SIA/SUS outpatient care (the default),
SIM mortality and the CNES facility register.

Choose the database with --database/-D (sia, sim, cnes) and its tables with --table/-T.
"""
from __future__ import annotations

import re
import shutil
import sys
import time
from collections import defaultdict
from decimal import Decimal
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path
from typing import Annotated, Optional

import typer
from rich.console import Console
from rich.table import Table

from . import catalog, query as q
from .catalog import FileType, Partition
from .store import LockedError, Store, default_root

app = typer.Typer(
    help=__doc__,
    no_args_is_help=True,
    add_completion=False,
    rich_markup_mode="rich",
    context_settings={"help_option_names": ["-h", "--help"]},
)
console = Console()
err = Console(stderr=True)

StatesOpt = Annotated[str, typer.Option(
    "--states", "-s",
    help="States: 'all', codes like 'SP,RJ', or a region (Norte, Nordeste, Sudeste, Sul, Centro-Oeste).",
)]
FromOpt = Annotated[Optional[str], typer.Option("--from", "-f", help="First month: YYYYMM or YYYY.")]
ToOpt = Annotated[Optional[str], typer.Option("--to", "-t", help="Last month: YYYYMM or YYYY (default: same as --from).")]
TableOpt = Annotated[Optional[str], typer.Option(
    "--table", "-T",
    help="Tables of the chosen database(s): a code like 'pa', several like 'pa,bi', or 'all' "
         "(default: pa for SIA, do for SIM, st for CNES). "
         + " ".join(f"{db.code}: {', '.join(c.lower() for c in db.types)}." for db in catalog.DATABASES.values()),
)]
DatabaseOpt = Annotated[Optional[str], typer.Option(
    "--database", "-D",
    help="DATASUS database: " + ", ".join(f"{db.code.lower()} ({db.name})" for db in catalog.DATABASES.values())
         + "; several like 'sia,sim', or 'all'. Default: sia.",
)]


# ------------------------------------------------------------------ helpers
def _store(ctx: typer.Context) -> Store:
    return ctx.obj


def human(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1000 or unit == "TB":
            return f"{n:,.0f} {unit}" if unit in ("B", "KB") else f"{n:,.1f} {unit}"
        n /= 1000
    return str(n)


def fmt_comp(c: int) -> str:
    return f"{c // 100}-{c % 100:02d}"


def tname(ft: FileType) -> str:
    """Name of a table in messages: 'pa' for SIA, 'sim do' for other databases."""
    return ft.label.lower()


def unit(ft: FileType) -> str:
    return "Months" if ft.period == "month" else "Years"


def _range(start: str | None, end: str | None, *, required: bool) -> tuple[int, int]:
    try:
        if start is None:
            if required:
                raise typer.BadParameter("give a month or year with --from (e.g. --from 2025 or --from 202605)")
            return 0, 999912  # every month
        s = catalog.parse_period(start, is_end=False)
        e = catalog.parse_period(end, is_end=True) if end else catalog.parse_period(start, is_end=True)
    except ValueError as ex:
        raise typer.BadParameter(str(ex)) from None
    if e < s:
        raise typer.BadParameter("--to is before --from")
    return s, e


def _states(value: str) -> set[str] | None:
    try:
        return catalog.parse_states(value)
    except ValueError as ex:
        raise typer.BadParameter(str(ex)) from None


def _tables(value: str | None, database: str | None = None) -> list[FileType]:
    try:
        return catalog.parse_tables(value, database)
    except ValueError as ex:
        raise typer.BadParameter(str(ex)) from None


def _remote(types: list[FileType], states: set[str] | None, start: int, end: int) -> list[Partition]:
    with console.status("Listing files on ftp.datasus.gov.br ..."):
        files = catalog.list_remote(types, start, end)
    return catalog.select(catalog.group(files), states, start, end, {ft.id for ft in types})


def _parts_word(types: list[FileType]) -> str:
    kinds = {ft.period for ft in types}
    return "state-months" if kinds == {"month"} else "state-years" if kinds == {"year"} else "state-periods"


def _parquet_estimate(parts: list[Partition]) -> float:
    return sum(p.size * p.file_type.parquet_ratio for p in parts)


MAX_CRASHES = 3  # times a state-month may be interrupted by a dead worker before it counts as failed


def _crashed(p: Partition, crashes: dict, queue: list, failed: list) -> None:
    """A worker died while p was running: queue p again, unless that keeps happening."""
    crashes[p.label] += 1
    if crashes[p.label] >= MAX_CRASHES:
        msg = f"worker process crashed {crashes[p.label]} times"
        failed.append((p, msg))
        err.print(f"[red]✗[/] {p.label}: {msg}")
    else:
        queue.insert(0, p)
        err.print(f"[yellow]↻[/] {p.label}: worker process crashed; retrying")

def _local(store: Store, types: list[FileType], states: set[str] | None, start: int, end: int) -> dict[str, dict]:
    """Manifest entries (by key) of the chosen tables, states and months (YYYYMM; yearly tables by year)."""
    spans = {ft.id: ft.span(start, end) for ft in types}
    return {k: v for k, v in store.manifest().items()
            if v["table"] in spans and spans[v["table"]][0] <= v["competencia"] <= spans[v["table"]][1]
            and (states is None or v["uf"] in states)}


@app.callback()
def main(
    ctx: typer.Context,
    data_dir: Annotated[Optional[Path], typer.Option(
        "--data-dir", "-d", envvar="DATASUS_DATA_DIR",
        help="Where data is stored (default: ./data, or $DATASUS_DATA_DIR).",
    )] = None,
):
    # Windows consoles with legacy code pages can't print characters like ✓; don't crash on them.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            # files and pipes get UTF-8 (so accents survive `> out.csv`); terminals keep their encoding
            stream.reconfigure(errors="replace", **({} if stream.isatty() else {"encoding": "utf-8"}))
    ctx.obj = Store(data_dir or default_root())


# ---------------------------------------------------------------- available
@app.command()
def available(
    states: StatesOpt = "all",
    start: FromOpt = None,
    end: ToOpt = None,
    table: TableOpt = None,
    database: DatabaseOpt = None,
    by: Annotated[str, typer.Option(help="Group rows by 'state' or 'year'.")] = "state",
):
    """Show what DATASUS has on the FTP (nothing is downloaded).

    Examples:  datasus available -s SP -f 2025      datasus available -T all -s AC -f 202605
               datasus available -D sim -s SP      (SIM deaths, one file per state and year)
               datasus available -D cnes -T all -s AC  (CNES facilities, teams, professionals)
    """
    types = _tables(table, database)
    s, e = _range(start, end, required=False)
    parts = _remote(types, _states(states), s, e)
    if not parts:
        console.print("No files match.")
        return
    for ft in types:
        mine = [p for p in parts if p.table == ft.id]
        if mine:
            _available_table(ft, mine, by)
    console.print(f"Estimated local size as Parquet: ~{human(_parquet_estimate(parts))}")


def _available_table(ft: FileType, parts: list[Partition], by: str) -> None:
    year = (lambda p: p.competencia // 100) if ft.period == "month" else (lambda p: p.competencia)
    key = (lambda p: p.uf) if by == "state" else year
    groups: dict = defaultdict(list)
    for p in parts:
        groups[key(p)].append(p)

    t = Table(title=f"Available on DATASUS FTP: {tname(ft)} ({ft.name})", show_footer=True)
    t.add_column("State" if by == "state" else "Year", footer="Total")
    t.add_column(unit(ft), justify="right", footer=f"{len({p.competencia for p in parts}):,}")
    t.add_column("From")
    t.add_column("To")
    t.add_column("Files", justify="right", footer=f"{sum(len(p.files) for p in parts):,}")
    t.add_column("Download", justify="right", footer=human(sum(p.size for p in parts)))
    for k in sorted(groups):
        g = groups[k]
        comps = sorted({p.competencia for p in g})
        t.add_row(str(k), f"{len(comps):,}", ft.fmt(comps[0]), ft.fmt(comps[-1]),
                  f"{sum(len(p.files) for p in g):,}", human(sum(p.size for p in g)))
    console.print(t)
    prelim = sorted({p.competencia for p in parts if p.preliminary})
    if prelim:
        console.print(f"[yellow]Preliminary[/] (DATASUS has not closed them yet): {', '.join(map(ft.fmt, prelim))}.")


# -------------------------------------------------------------------- fetch
@app.command()
def fetch(
    ctx: typer.Context,
    states: StatesOpt = "all",
    start: FromOpt = None,
    end: ToOpt = None,
    table: TableOpt = None,
    database: DatabaseOpt = None,
    workers: Annotated[int, typer.Option("--workers", "-w", min=1, max=8,
        help="State-months processed in parallel. Each needs a few GB of temporary disk.")] = 3,
    force: Annotated[bool, typer.Option(help="Re-download even if the local copy is current.")] = False,
    keep_dbc: Annotated[bool, typer.Option(help="Keep the raw .dbc files in <data-dir>/dbc.")] = False,
    dry_run: Annotated[bool, typer.Option("--dry-run", "-n", help="Show the plan and exit.")] = False,
    yes: Annotated[bool, typer.Option("--yes", "-y", help="Don't ask for confirmation.")] = False,
):
    """Download state-months from DATASUS and convert them to Parquet.

    Re-running is safe: up-to-date state-months are skipped, and ones DATASUS has
    revised (file sizes changed, or re-split into parts) are rebuilt.

    Examples:  datasus fetch -s SP -f 2025      datasus fetch -s all -f 202401 -t 202406
               datasus fetch -T all -s AC -f 202605      datasus fetch -T bi -s AC -f 2026
               datasus fetch -T am -s SP -f 2025   (APAC Medicamentos)
               datasus fetch -T aq -s SC -f 2024   (APAC Quimioterapia)
               datasus fetch -T ar -s SC -f 2024   (APAC Radioterapia)
               datasus fetch -T ad -s SC -f 2024   (APAC Laudos Diversos)
               datasus fetch -T atd -s SC -f 2024  (APAC Tratamento Dialítico, from 2014-08)
               datasus fetch -T an -s SC -f 2013   (APAC Nefrologia, 2008 to 2014-07)
               datasus fetch -T ps -s SC -f 2024   (RAAS Psicossocial, CAPS, from 2012-11)
               datasus fetch -T sad -s SC -f 2015  (RAAS Atenção Domiciliar, 2012-04 to 2018-10)
               datasus fetch -T ab -s SP -f 2016   (APAC bariatric follow-up, 2008 to 2017-04)
               datasus fetch -T abo -s SP -f 2024  (APAC post-bariatric follow-up, from 2014)
               datasus fetch -T acf -s SP -f 2024  (APAC arteriovenous fistula for dialysis, from 2014-08)
               datasus fetch -T amp -s SP -f 2025  (APAC pre-dialysis kidney disease follow-up, from 2016-03)
               datasus fetch -D sim -s SP -f 2022  (SIM deaths of SP residents in 2022)
               datasus fetch -D sim -f 1996 -t 2025  (SIM, every state, 1996-2025)
               datasus fetch -D cnes -T st,ep -f 2023  (CNES facilities and teams, every state, 2023)
    """
    store = _store(ctx)
    types = _tables(table, database)
    s, e = _range(start, end, required=True)
    parts = _remote(types, _states(states), s, e)
    if not parts:
        console.print("Nothing on the FTP matches those tables, states and months.")
        raise typer.Exit()

    todo = parts if force else [p for p in parts if not store.is_current(p)]
    download = sum(p.size for p in todo)
    console.print(
        f"[bold]{len(parts):,}[/] {_parts_word(types)} match: {len(parts) - len(todo):,} already up to date, "
        f"[bold]{len(todo):,}[/] to fetch ({sum(len(p.files) for p in todo):,} files, {human(download)} download, "
        f"~{human(_parquet_estimate(todo))} on disk)."
    )
    if not todo:
        raise typer.Exit()

    store.root.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(store.root).free
    need = _parquet_estimate(todo) + min(workers, len(todo)) * 5e9  # + temporary .dbf files
    if free < need:
        err.print(f"[yellow]Warning:[/] {human(free)} free in {store.root.resolve()}, "
                  f"this needs roughly {human(need)} (including temporary files).")
    if dry_run:
        for p in todo[:50]:
            console.print(f"  {p.label}  {', '.join(f.name for f in p.files)}  {human(p.size)}")
        if len(todo) > 50:
            console.print(f"  ... and {len(todo) - 50:,} more")
        raise typer.Exit()
    if not yes and not typer.confirm("Proceed?", default=True):
        raise typer.Abort()

    from .fetch import build_partition

    failed: list[tuple[Partition, str]] = []
    crashes: defaultdict[str, int] = defaultdict(int)
    done_bytes = 0
    t0 = time.time()
    try:
        with store.lock():
            shutil.rmtree(store.tmp, ignore_errors=True)  # leftovers from interrupted runs
            # biggest first keeps the workers busy until the end
            queue = sorted(todo, key=lambda p: -p.size)
            running: dict = {}
            pool = ProcessPoolExecutor(max_workers=workers)
            try:
                while queue or running:
                    while queue and len(running) < workers:
                        p = queue.pop(0)
                        try:
                            running[pool.submit(build_partition, p, str(store.root), keep_dbc)] = p
                        except BrokenProcessPool:
                            queue.insert(0, p)
                            break
                    finished = wait(running, return_when=FIRST_COMPLETED)[0] if running else set()
                    broken = False
                    for fut in finished:
                        p = running.pop(fut)
                        try:
                            r = fut.result()
                        except BrokenProcessPool:
                            broken = True
                            _crashed(p, crashes, queue, failed)
                            continue
                        except Exception as ex:
                            failed.append((p, str(ex)))
                            err.print(f"[red]✗[/] {p.label}: {ex}")
                            continue
                        store.record(p, r.rows, r.nbytes)
                        done_bytes += p.size
                        n_done = len(todo) - len(queue) - len(running)
                        rate = done_bytes / max(time.time() - t0, 1)
                        left = (download - done_bytes) / rate if rate else 0
                        console.print(
                            f"[green]✓[/] [{n_done}/{len(todo)}] {p.label}: "
                            f"{r.rows:,} rows, {human(r.nbytes)} ({r.seconds:.0f}s)"
                            + (f"  — ~{left / 60:.0f} min left" if queue or running else "")
                        )
                    if broken or (not finished and queue):
                        # A worker died (a crash in native code, or killed by the OS). That breaks
                        # the whole pool: every running state-month fails with it. Start a new
                        # pool and put the interrupted ones back in the queue.
                        for fut in list(running):
                            p = running.pop(fut)
                            if fut.done() and fut.exception() is None:
                                r = fut.result()
                                store.record(p, r.rows, r.nbytes)
                                done_bytes += p.size
                            else:
                                _crashed(p, crashes, queue, failed)
                        pool.shutdown(wait=True, cancel_futures=True)
                        pool = ProcessPoolExecutor(max_workers=workers)
            except KeyboardInterrupt:
                err.print("\n[yellow]Interrupted.[/] Finished state-months are saved; run the same command to continue.")
                pool.shutdown(wait=False, cancel_futures=True)
                raise typer.Exit(130)
            pool.shutdown()
    except LockedError as ex:
        err.print(f"[red]{ex}[/]")
        raise typer.Exit(1)

    console.print(f"Done in {(time.time() - t0) / 60:.1f} min: {len(todo) - len(failed):,} fetched, {len(failed):,} failed.")
    if failed:
        err.print("Run the same command again to retry the failures.")
        raise typer.Exit(1)


# ------------------------------------------------------------------- status
@app.command()
def status(
    ctx: typer.Context,
    states: StatesOpt = "all",
    start: FromOpt = None,
    end: ToOpt = None,
    table: TableOpt = None,
    database: DatabaseOpt = None,
    by: Annotated[str, typer.Option(help="Group rows by 'state', 'year' or 'month' (yearly tables: as 'year').")] = "state",
):
    """Show what is stored locally.

    Examples:  datasus status      datasus status -T all      datasus status -D sim      datasus status -D all -T all
    """
    store = _store(ctx)
    types = _tables(table, database)
    st = _states(states)
    s, e = _range(start, end, required=False)
    if by not in ("state", "year", "month"):
        raise typer.BadParameter("--by must be state, year or month")
    entries = list(_local(store, types, st, s, e).values())
    if not entries:
        console.print(f"No data in {store.root.resolve()} for that selection. Try: datasus fetch --help")
        return
    for ft in types:
        mine = [v for v in entries if v["table"] == ft.id]
        if mine:
            _status_table(store, ft, mine, by)
    if by == "state":
        console.print("[dim]Gaps = months (years, for yearly tables) missing between From and To for that state.[/]")


def _status_table(store: Store, ft: FileType, entries: list[dict], by: str) -> None:
    # One row per file period (states counted) for --by month, or --by year on a yearly table.
    per_period = by == "month" or (by == "year" and ft.period == "year")
    keyf = (lambda v: v["uf"]) if by == "state" else (lambda v: v["competencia"]) if per_period \
        else (lambda v: v["competencia"] // 100)
    groups: dict = defaultdict(list)
    for v in entries:
        groups[keyf(v)].append(v)

    t = Table(title=f"Local data: {tname(ft)} ({ft.name})", caption=str(store.root.resolve()), show_footer=True)
    label = "State" if by == "state" else ("Month" if ft.period == "month" else "Year") if per_period else "Year"
    t.add_column(label, footer="Total")
    if per_period:
        t.add_column("States", justify="right")
    else:
        t.add_column(unit(ft), justify="right")
        t.add_column("From")
        t.add_column("To")
        t.add_column("Gaps", justify="right", footer="")
    t.add_column("Rows", justify="right", footer=f"{sum(v['rows'] for v in entries):,}")
    t.add_column("Size", justify="right", footer=human(sum(v["bytes"] for v in entries)))
    for k in sorted(groups):
        g = groups[k]
        rows, size = f"{sum(v['rows'] for v in g):,}", human(sum(v["bytes"] for v in g))
        if per_period:
            t.add_row(ft.fmt(k), str(len({v["uf"] for v in g})), rows, size)
            continue
        comps = sorted({v["competencia"] for v in g})
        gaps = 0
        if by == "state":
            gaps = len(ft.periods(comps[0], comps[-1])) - len(comps)
        t.add_row(str(k), str(len(comps)), ft.fmt(comps[0]), ft.fmt(comps[-1]),
                  str(gaps) if by == "state" else "", rows, size)
    console.print(t)


# ------------------------------------------------------------------- schema
@app.command()
def schema(
    ctx: typer.Context,
    table: TableOpt = None,
    database: DatabaseOpt = None,
    legacy: Annotated[bool, typer.Option("--legacy",
        help="Show the older layout(s) instead of the current one (for pa: view pa_legacy, 1994-2007).")] = False,
):
    """List the columns of each chosen table's view with short descriptions.

    Default: the 'pa' view; with --legacy, 'pa_legacy'.
    Examples:  datasus schema      datasus schema --legacy      datasus schema -T am      datasus schema -T aq      datasus schema -T ar      datasus schema -T ad      datasus schema -T atd      datasus schema -T an      datasus schema -T ps      datasus schema -T sad      datasus schema -T ab      datasus schema -T abo      datasus schema -T acf      datasus schema -T amp      datasus schema -T all
               datasus schema -D sim
    """
    types = _tables(table, database)
    con = q.connect(_store(ctx))
    have = set(q.views(con))
    for ft in types:
        eras = ft.eras[:-1] if legacy else ft.eras[-1:]
        if not eras:
            console.print(f"[dim]{tname(ft)} has only one layout; showing it.[/]")
            eras = ft.eras
        for era in eras:
            if era.view in have:
                cols = [(r[0], r[1]) for r in con.execute(f"DESCRIBE {era.view}").fetchall()]
            else:
                console.print(f"[dim]No local data for {era.view} yet; showing the documented layout.[/]")
                cols = [(c, "") for c in era.dictionary]
            # by upper-case name: DuckDB names are case-insensitive, and SIM's CONTADOR is
            # 'contador' in older files
            desc = {k.upper(): v for k, v in era.dictionary.items()}
            t = Table(title=f"View {era.view}")
            t.add_column("Column", style="bold")
            t.add_column("Type")
            t.add_column("Description")
            for name, typ in cols:
                t.add_row(name, typ, desc.get(name.upper(), ""))
            console.print(t)


# -------------------------------------------------------------------- query
def _print_result(con, sql: str, max_rows: int) -> None:
    t0 = time.time()
    cur = con.execute(sql)
    if cur.description is None:
        console.print(f"[dim]OK ({time.time() - t0:.2f}s)[/]")
        return
    names = [d[0] for d in cur.description]
    rows = cur.fetchmany(max_rows + 1)
    more = len(rows) > max_rows
    plain = [bool(_ID_LIKE.search(n)) for n in names]
    t = Table(show_lines=False)
    for i, n in enumerate(names):
        numeric = bool(rows) and isinstance(rows[0][i], (int, float, Decimal)) and not isinstance(rows[0][i], bool)
        t.add_column(n, justify="right" if numeric and not plain[i] else "left")
    for r in rows[:max_rows]:
        t.add_row(*[_cell(v, p) for v, p in zip(r, plain)])
    console.print(t)
    note = f"first {max_rows} rows shown (use --max-rows or -o FILE for more)" if more else f"{len(rows)} rows"
    console.print(f"[dim]{note} — {time.time() - t0:.2f}s[/]")


# Columns that hold codes or months: print them as-is, without thousands separators.
_ID_LIKE = re.compile(r"competencia|versao|^ano|year|^mes|month|cod|_id$|^id|cnes|ibge|mun|cid|cbo|uf", re.I)


def _cell(v, plain: bool = False) -> str:
    if v is None:
        return "[dim]NULL[/]"
    if plain or isinstance(v, bool):
        return str(v)
    if isinstance(v, (float, Decimal)):
        return f"{v:,.2f}"
    if isinstance(v, int):
        return f"{v:,}"
    return str(v)


def _stream(con, sql: str, fmt: str) -> None:
    """Print a full result as CSV or JSON lines, batch by batch (keeps integer types)."""
    import csv
    import json

    reader = con.sql(sql).to_arrow_reader(100_000)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    if fmt == "csv":
        writer.writerow(reader.schema.names)
    for batch in reader:
        names = batch.schema.names
        for row in batch.to_pylist():
            if fmt == "csv":
                writer.writerow(["" if row[n] is None else row[n] for n in names])
            else:
                sys.stdout.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
    sys.stdout.flush()


@app.command("query")
def query_cmd(
    ctx: typer.Context,
    sql: Annotated[Optional[str], typer.Argument(help="SQL to run. Tables: pa, pa_legacy, pa_raw, bi, ..., sim_do, sim_do_raw, ufs, ... (.tables in `datasus shell` lists them).")] = None,
    file: Annotated[Optional[Path], typer.Option("--file", "-F", help="Read the SQL from a file.")] = None,
    output: Annotated[Optional[Path], typer.Option("--output", "-o", help="Write the full result to a file (.csv, .parquet, .json).")] = None,
    fmt: Annotated[Optional[str], typer.Option("--format", help="table (default), csv or json on screen; or force the file format.")] = None,
    max_rows: Annotated[int, typer.Option(help="Rows shown on screen.")] = 50,
    memory_limit: Annotated[Optional[str], typer.Option(help="DuckDB memory limit, e.g. 8GB.")] = None,
):
    """Run SQL (DuckDB dialect) on the local data.

    Example:
      datasus query "SELECT uf, SUM(PA_QTDAPR) qtd FROM pa WHERE competencia = 202605 GROUP BY uf ORDER BY qtd DESC"
    """
    if file:
        sql = file.read_text(encoding="utf-8")
    if not sql:
        raise typer.BadParameter("give SQL as an argument or with --file")
    sql = q.clean(sql)
    con = q.connect(_store(ctx), memory_limit=memory_limit)
    try:
        if output:
            kind = fmt or output.suffix.lstrip(".").lower()
            if kind not in ("csv", "parquet", "json"):
                raise typer.BadParameter("output must end in .csv, .parquet or .json (or pass --format)")
            t0 = time.time()
            q.copy_to(con, sql, output, kind)
            console.print(f"Wrote {output} ({human(output.stat().st_size)}, {time.time() - t0:.1f}s)")
        elif fmt in ("csv", "json"):
            _stream(con, sql, fmt)
        else:
            _print_result(con, sql, max_rows)
    except Exception as ex:
        if isinstance(ex, (typer.Exit, typer.BadParameter)):
            raise
        err.print(f"[red]{type(ex).__name__}:[/] {ex}")
        if "does not exist" in str(ex) and any(e.view in str(ex) for e in catalog.all_eras()):
            err.print("No local data for that table yet. Fetch some first: datasus fetch --help")
        raise typer.Exit(1)


# -------------------------------------------------------------------- shell
@app.command()
def shell(
    ctx: typer.Context,
    max_rows: Annotated[int, typer.Option(help="Rows shown per result.")] = 50,
    memory_limit: Annotated[Optional[str], typer.Option(help="DuckDB memory limit, e.g. 8GB.")] = None,
):
    """Interactive SQL prompt. End statements with ';'. Commands: .tables  .schema <table>  .quit"""
    con = q.connect(_store(ctx), memory_limit=memory_limit)
    console.print("Tables: " + ", ".join(q.views(con)) + "\nEnd each statement with ';'. Type .quit to exit.")
    buf: list[str] = []
    while True:
        try:
            line = input("datasus> " if not buf else "   ...> ")
        except (EOFError, KeyboardInterrupt):
            console.print()
            return
        stripped = line.strip()
        if not buf and stripped.startswith("."):
            cmd, _, arg = stripped.partition(" ")
            if cmd in (".quit", ".exit", ".q"):
                return
            if cmd == ".tables":
                console.print(", ".join(q.views(con)))
            elif cmd == ".schema" and arg:
                _safe(lambda: _print_result(con, f"DESCRIBE {arg.strip()}", 500))
            else:
                console.print(".tables | .schema <table> | .quit")
            continue
        buf.append(line)
        if stripped.endswith(";"):
            sql = q.clean("\n".join(buf))
            buf.clear()
            if sql:
                _safe(lambda: _print_result(con, sql, max_rows))


def _safe(fn) -> None:
    try:
        fn()
    except KeyboardInterrupt:
        err.print("[yellow]cancelled[/]")
    except Exception as ex:
        err.print(f"[red]{type(ex).__name__}:[/] {ex}")


# ------------------------------------------------------------------- remove
@app.command()
def remove(
    ctx: typer.Context,
    states: StatesOpt = "all",
    start: FromOpt = None,
    end: ToOpt = None,
    table: TableOpt = None,
    database: DatabaseOpt = None,
    yes: Annotated[bool, typer.Option("--yes", "-y", help="Don't ask for confirmation.")] = False,
):
    """Delete local state-months (state-years for SIM) of the chosen tables (nothing on DATASUS is touched).

    Examples:  datasus remove -s SP -f 2025      datasus remove -T all -f 2008 -t 2010      datasus remove -D sim -f 2020
    """
    store = _store(ctx)
    types = _tables(table, database)
    st = _states(states)
    s, e = _range(start, end, required=True)
    selected = _local(store, types, st, s, e)
    keys = list(selected)
    if not keys:
        console.print("Nothing stored locally matches.")
        return
    size = sum(v["bytes"] for v in selected.values())
    console.print(f"{len(keys):,} partitions (state-months or state-years), {human(size)}.")
    if not yes and not typer.confirm("Delete them?", default=False):
        raise typer.Abort()
    try:
        with store.lock():
            freed = store.remove(keys)
    except LockedError as ex:
        err.print(f"[red]{ex}[/]")
        raise typer.Exit(1)
    console.print(f"Removed {len(keys):,} partitions ({human(freed)}).")


# ------------------------------------------------------------------- sigtap
sigtap_app = typer.Typer(
    help="SIGTAP procedure table: names, groups, prices and rules for every procedure code.",
    no_args_is_help=True,
)
app.add_typer(sigtap_app, name="sigtap")


def _sigtap_versions(start: str | None, end: str | None, yearly: bool):
    from . import sigtap

    try:
        s = catalog.parse_period(start, is_end=False) if start else None
        e = catalog.parse_period(end, is_end=True) if end else (catalog.parse_period(start, is_end=True) if start and not yearly else None)
    except ValueError as ex:
        raise typer.BadParameter(str(ex)) from None
    with console.status("Listing SIGTAP versions on ftp2.datasus.gov.br ..."):
        versions = sigtap.list_versions()
    if not versions:
        err.print("[red]No SIGTAP versions found on the FTP.[/]")
        raise typer.Exit(1)
    if s is None and e is None:
        return versions, [versions[-1]]  # default: the latest version only
    return versions, sigtap.pick(versions, s, e, yearly)


@sigtap_app.command("fetch")
def sigtap_fetch(
    ctx: typer.Context,
    start: FromOpt = None,
    end: ToOpt = None,
    yearly: Annotated[bool, typer.Option(help="Only the last version of each year in the range.")] = False,
    force: Annotated[bool, typer.Option(help="Re-download versions already stored.")] = False,
):
    """Download SIGTAP versions (about 2 MB each). Default: the latest version.

    Codes are retired over time, so to name every code in older data fetch past
    versions too, e.g.:  datasus sigtap fetch --from 2008 --yearly
    """
    from .sigtap import SigtapStore

    st = SigtapStore(_store(ctx).root)
    _, chosen = _sigtap_versions(start, end, yearly)
    todo = [v for v in chosen if force or not st.has(v)]
    console.print(f"{len(chosen)} version(s) selected, {len(chosen) - len(todo)} already stored, "
                  f"{len(todo)} to fetch ({human(sum(v.size for v in todo))}).")
    failed = 0
    for v in todo:
        try:
            counts = st.fetch(v)
        except Exception as ex:
            failed += 1
            err.print(f"[red]✗[/] {fmt_comp(v.competencia)}: {ex}")
            continue
        console.print(f"[green]✓[/] {fmt_comp(v.competencia)}: {counts.get('tb_procedimento', 0):,} procedures, "
                      f"{len(counts)} tables")
    if failed:
        raise typer.Exit(1)


@sigtap_app.command("available")
def sigtap_available(
    ctx: typer.Context,
    start: FromOpt = None,
    end: ToOpt = None,
):
    """List SIGTAP versions on the FTP and which ones are stored locally."""
    from .sigtap import SigtapStore

    st = SigtapStore(_store(ctx).root)
    versions, _ = _sigtap_versions(None, None, False)
    s = catalog.parse_period(start, is_end=False) if start else 0
    e = catalog.parse_period(end, is_end=True) if end else 999912
    stored = st.index()
    by_year: dict[int, list] = defaultdict(list)
    for v in versions:
        if s <= v.competencia <= e:
            by_year[v.competencia // 100].append(v)
    t = Table(title="SIGTAP versions")
    for c in ("Year", "Versions", "From", "To", "Stored locally"):
        t.add_column(c)
    for y in sorted(by_year):
        vs = by_year[y]
        have = [fmt_comp(v.competencia) for v in vs if str(v.competencia) in stored]
        t.add_row(str(y), str(len(vs)), fmt_comp(vs[0].competencia), fmt_comp(vs[-1].competencia),
                  ", ".join(have) if have else "-")
    console.print(t)


@sigtap_app.command("search")
def sigtap_search(
    ctx: typer.Context,
    text: Annotated[str, typer.Argument(help="Words in the name (accents and case ignored) or a code prefix, e.g. 'teleconsulta' or 030101.")],
    max_rows: Annotated[int, typer.Option(help="Rows shown.")] = 50,
):
    """Find procedures by name or code."""
    con = q.connect(_store(ctx))
    if "procedimentos" not in q.views(con):
        err.print("No SIGTAP data yet. Run: datasus sigtap fetch")
        raise typer.Exit(1)
    if text.isdigit():
        where = f"codigo LIKE '{text}%'"
    else:
        words = [w.replace("'", "''") for w in text.split()]
        where = " AND ".join(f"strip_accents(lower(nome)) LIKE '%' || strip_accents(lower('{w}')) || '%'" for w in words)
    _print_result(con, f"""SELECT codigo, nome, complexidade, financiamento, valor_ambulatorial,
        primeira_versao, ultima_versao, ativo FROM procedimentos WHERE {where} ORDER BY codigo""", max_rows)

# -------------------------------------------------------------------- sisab
sisab_app = typer.Typer(
    help="SISAB primary care production reports (sisab.saude.gov.br Relatório de Produção), "
         "fetched by replaying the site's form over HTTP.",
    no_args_is_help=True,
)
app.add_typer(sisab_app, name="sisab")


def _csv_list(value: str | None) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()] if value else []


def _sisab_form():
    from . import sisab

    with console.status("Reading the SISAB report form ..."):
        for attempt in range(1, 4):
            try:
                return sisab.Client().open()
            except sisab.SisabError:
                raise
            except Exception as ex:  # the site drops connections when busy
                if attempt == 3:
                    err.print(f"[red]Could not read the SISAB form: {ex}[/]")
                    raise typer.Exit(1)
                time.sleep(5 * attempt)


@sisab_app.command("options")
def sisab_options(
    dimension: Annotated[Optional[str], typer.Argument(
        help="A dimension or filter name (e.g. sexo, tipo-equipe, local-atendimento) to list its values.")] = None,
):
    """List the dimensions usable as --row/--col/--filter, or the values of one of them."""
    from . import sisab

    if dimension is None:
        t = Table(title="SISAB dimensions")
        for c in ("Name", "Label", "Row", "Column", "Filter", "Production type"):
            t.add_column(c)
        types = {v: k for k, v in sisab.PRODUCTION_TYPES.items()}
        for d in sisab.DIMENSIONS:
            filt = "yes" if d.alias in sisab.FILTERS else ("--cid" if d.alias == "cid" else
                                                            "--sigtap" if d.alias == "sigtap" else "")
            t.add_row(d.alias, d.label, "yes", "" if d.row_only else "yes", filt, types.get(d.producao, ""))
        console.print(t)
        console.print("Production types (--producao): " + ", ".join(sisab.PRODUCTION_TYPES))
        console.print("Geographies (--geo): " + ", ".join(sisab.GEO_LEVELS)
                      + ". Values: `datasus sisab options <name>`. CID/CIAP and SIGTAP codes: `datasus sisab codes`.")
        return
    if dimension not in sisab.FILTERS:
        raise typer.BadParameter(f"{dimension!r} has no list of values. Choose from: {', '.join(sisab.FILTERS)}")
    form = _sisab_form()
    t = Table(title=dimension)
    t.add_column("Value")
    t.add_column("Label")
    for v, label in form.selects.get(form.field_name(sisab.FILTERS[dimension]), []):
        if v:
            t.add_row(v, label)
    console.print(t)


@sisab_app.command("codes")
def sisab_codes(
    text: Annotated[str, typer.Argument(help="Code prefix (F32, P76, 0301) or words in the name (accents ignored).")],
    sigtap: Annotated[bool, typer.Option("--sigtap", help="Search SIGTAP procedures instead of CID/CIAP.")] = False,
    max_rows: Annotated[int, typer.Option(help="Rows shown.")] = 50,
):
    """Find CID-10/CIAP-2 (or SIGTAP) codes the report accepts, for --cid / --sigtap."""
    from . import sisab

    form = _sisab_form()
    found = sisab.search(form.codes["sigtap" if sigtap else "cid"], text)
    t = Table()
    t.add_column("Use as")
    t.add_column("Label")
    for code, label in found[:max_rows]:
        use = code if sigtap else (code[:-2] if code.endswith("-1") else "ciap:" + code[:-2])
        t.add_row(use, label)
    console.print(t)
    console.print(f"[dim]{len(found)} match(es)[/]")


@sisab_app.command("months")
def sisab_months():
    """Show the range of months the report offers."""
    ms = _sisab_form().months
    console.print(f"{len(ms)} months: {fmt_comp(ms[0])} to {fmt_comp(ms[-1])}.")


@sisab_app.command("fetch")
def sisab_fetch(
    ctx: typer.Context,
    start: FromOpt = None,
    end: ToOpt = None,
    row: Annotated[str, typer.Option("--row", "-r", help="Row dimension (see `datasus sisab options`).")] = "uf",
    col: Annotated[str, typer.Option("--col", "-c", help="Column dimension.")] = "tipo-producao",
    producao: Annotated[Optional[str], typer.Option(
        "--producao", "-p",
        help="Production type: atendimento-individual, atendimento-odontologico, procedimento, visita-domiciliar. "
             "Set automatically when a dimension or code needs one.")] = None,
    states: Annotated[Optional[str], typer.Option(
        "--states", "-s", help="Only these states, e.g. 'SP,RJ' or a region name (Nordeste).")] = None,
    municipios: Annotated[Optional[str], typer.Option(
        "--municipios", "-m", help="Only these municipalities: IBGE codes (6 or 7 digits), comma-separated.")] = None,
    regioes_saude: Annotated[Optional[str], typer.Option(
        "--regioes-saude", help="Only these health regions: ids as in the report's 'Cod Região de Saúde'.")] = None,
    filters: Annotated[Optional[list[str]], typer.Option(
        "--filter", "-F", help="Filter as name=v1,v2, e.g. sexo=1 or local-atendimento=1,4. Repeatable. "
                               "Values: `datasus sisab options <name>`.")] = None,
    cid: Annotated[Optional[str], typer.Option(
        help="CID-10 / CIAP-2 codes, e.g. 'F32,F33,ciap:P76' (only Atendimento Individual). "
             "Each code matches only itself: list subcodes (F320, F321, ...) too if wanted.")] = None,
    sigtap: Annotated[Optional[str], typer.Option(help="SIGTAP procedure codes (only Procedimento).")] = None,
    age: Annotated[Optional[str], typer.Option(help="Age range, e.g. 10-19.")] = None,
    age_days: Annotated[bool, typer.Option("--age-days", help="The --age range is in days, not years.")] = False,
    whole: Annotated[bool, typer.Option(
        "--whole", help="One query for all months instead of one per month (fewer requests, more timeouts).")] = False,
    output: Annotated[Optional[Path], typer.Option(
        "--output", "-o", help="Write the result to .csv or .parquet (long format: one row per cell).")] = None,
    refresh: Annotated[bool, typer.Option(help="Ignore cached answers and ask the site again.")] = False,
    timeout: Annotated[int, typer.Option(
        help="Seconds to wait without an answer before retrying a request (4 tries). Raise it for heavy queries.")] = 180,
    workers: Annotated[int, typer.Option(
        "--workers", "-w", min=1, max=8,
        help="Requests sent at once, each in its own session (1-8). 8 fetches a year in about a minute. The site is public: keep it modest.")] = 1,
):
    """Download a SISAB production report for a range of months.

    Each month (and each state, for --municipios) is one request to the site; answers
    are cached under <data-dir>/sisab/raw, so an interrupted run resumes where it stopped.

    Example: adolescents' depression visits by municipality and month, São Paulo state:

      datasus sisab fetch --from 2023 --to 2023 --states SP --row municipio --col competencia
        --cid F32,F33,ciap:P76 --age 10-19 -o depressao_sp.parquet
    """
    from . import sisab

    if not start:
        raise typer.BadParameter("--from is required.")
    try:
        s = catalog.parse_period(start, is_end=False)
        e = catalog.parse_period(end, is_end=True) if end else catalog.parse_period(start, is_end=True)
    except ValueError as ex:
        raise typer.BadParameter(str(ex)) from None
    geo, places = "brasil", []
    if sum(bool(x) for x in (states, municipios, regioes_saude)) > 1:
        raise typer.BadParameter("Use only one of --states, --municipios, --regioes-saude.")
    if states:
        st = _states(states)
        if st is not None:
            geo, places = "uf", sorted(st)
    elif municipios:
        geo, places = "municipio", [m[:6] for m in _csv_list(municipios)]
    elif regioes_saude:
        geo, places = "regiao-saude", _csv_list(regioes_saude)
    fdict: dict[str, list[str]] = {}
    for f in filters or []:
        name, _, values = f.partition("=")
        if not values:
            raise typer.BadParameter(f"--filter {f!r}: expected name=v1,v2")
        fdict.setdefault(name.strip(), []).extend(_csv_list(values))
    age_range = None
    if age:
        m = re.fullmatch(r"\s*(\d+)\s*-\s*(\d+)\s*", age)
        if not m:
            raise typer.BadParameter("--age: expected a range like 10-19.")
        age_range = (int(m.group(1)), int(m.group(2)))
    query = sisab.Query(
        months=catalog.months(s, e), row=row, col=col, geo=geo, places=places, producao=producao or "",
        filters=fdict, cids=_csv_list(cid), sigtap=_csv_list(sigtap), age=age_range,
        age_unit="dias" if age_days else "ano",
    )
    try:
        query.validate()
    except ValueError as ex:
        raise typer.BadParameter(str(ex)) from None
    parts = sisab.split(query, by_month=not whole)
    cache = sisab.Cache(_store(ctx).root)
    if refresh:
        for p in parts:
            cache.path(p).unlink(missing_ok=True)
    cached = sum(cache.get(p) is not None for p in parts)
    console.print(f"{len(parts)} request(s), {cached} already cached.")
    done = 0

    def progress(part, status, secs):
        nonlocal done
        done += 1
        where = f" {part.places[0][:2]}" if part.geo == "municipio" else ""
        months = fmt_comp(part.months[0]) + (f"..{fmt_comp(part.months[-1])}" if len(part.months) > 1 else "")
        console.print(f"[green]✓[/] [{done}/{len(parts)}] {months}{where}: {status} ({secs:.1f}s)")

    try:
        df = sisab.fetch(query, cache=cache, by_month=not whole, progress=progress, workers=workers, timeout=timeout)
    except (sisab.SisabError, ValueError) as ex:
        err.print(f"[red]{ex}[/]")
        raise typer.Exit(1)
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        if output.suffix.lower() == ".parquet":
            df.to_parquet(output, index=False)
        else:
            df.to_csv(output, index=False)
        console.print(f"Wrote {len(df):,} rows to {output}.")
    else:
        t = Table()
        for c in df.columns:
            t.add_column(c, justify="right" if c == "quantidade" else "left")
        for r in df.head(30).itertuples(index=False):
            t.add_row(*[f"{v:,}" if isinstance(v, int) and not isinstance(v, bool) and c == "quantidade" else str(v)
                        for c, v in zip(df.columns, r)])
        console.print(t)
        console.print(f"[dim]{len(df):,} rows; first {min(30, len(df))} shown. Use -o FILE to save them all.[/]")


@sisab_app.command("verify")
def sisab_verify(
    ctx: typer.Context,
    delete: Annotated[bool, typer.Option(
        "--delete", help="Delete cached answers that fail, so the next fetch asks the site again.")] = False,
    max_rows: Annotated[int, typer.Option(help="Failures shown.")] = 20,
):
    """Check every cached answer against the query it is stored for.

    Each CSV the site sends starts with its own summary of the filters it applied;
    this compares it, and the table's rows and columns, with the stored query.
    New answers get the same check before they are cached.
    """
    from . import sisab

    cache = sisab.Cache(_store(ctx).root)
    if not cache.dir.exists():
        console.print("Nothing cached yet.")
        return
    form = _sisab_form()
    with console.status("Checking cached answers ..."):
        results = sisab.verify_cache(cache, form)
    bad = [r for r in results if r[2].problems]
    warned = [r for r in results if r[2].warnings and not r[2].problems]
    console.print(f"{len(results):,} cached answers: {len(results) - len(bad):,} OK, {len(bad):,} wrong"
                  + (f", {len(warned):,} with label differences" if warned else "") + ".")
    for path, q, c in bad[:max_rows]:
        what = f"{', '.join(map(str, q.months))} {q.row} x {q.col}" if q else path.name
        err.print(f"[red]✗[/] {path.stem} ({what}): " + "; ".join(c.problems))
    for path, q, c in warned[:max_rows]:
        console.print(f"[yellow]![/] {path.stem}: " + "; ".join(c.warnings))
    if bad and delete:
        for path, _, _ in bad:
            cache.remove(path)
        console.print(f"Deleted {len(bad):,} wrong answers; fetch again to replace them.")
    elif bad:
        console.print("Run with --delete to remove them, then fetch again.")
        raise typer.Exit(1)


@sisab_app.command("irregular")
def sisab_irregular(
    path: Annotated[Path, typer.Argument(help="A file written by `datasus sisab fetch -o` (.csv or .parquet), "
                                              "with municipalities (or other places) as rows and one row per month.")],
    producao: Annotated[str, typer.Option(
        "--producao", "-p", help="When the file has a tipo_producao column: the type to check.")] = "Atendimento Individual",
    ratio: Annotated[float, typer.Option(help="Flag a month at least this many times larger, or this many times "
                                              "smaller, than the previous month.")] = 3.0,
    min_volume: Annotated[int, typer.Option(help="Skip the change rules when both months are below this count.")] = 100,
    output: Annotated[Optional[Path], typer.Option("--output", "-o", help="Write all flags to .csv or .parquet.")] = None,
    max_rows: Annotated[int, typer.Option(help="Flags shown.")] = 40,
):
    """Flag municipality-months that look like reporting problems, with the reason.

    Rules: missing (no row for a month), zero (0 in a month), drop / jump (the count
    changed by --ratio or more from the previous month).
    """
    import pandas as pd

    from . import sisab

    df = pd.read_parquet(path) if path.suffix.lower() == ".parquet" else pd.read_csv(path, dtype=str)
    df["competencia"] = df["competencia"].astype(int)
    df["quantidade"] = pd.to_numeric(df["quantidade"])
    if "tipo_producao" in df.columns:
        if producao not in set(df["tipo_producao"]):
            raise typer.BadParameter(f"{producao!r} not in the file: {', '.join(sorted(set(df['tipo_producao'])))}")
        df = df[df["tipo_producao"] == producao].drop(columns="tipo_producao")
    keys = [c for c in df.columns if c not in ("competencia", "quantidade")]
    if df.duplicated(keys + ["competencia"]).any():
        err.print(f"[red]More than one row per place and month (columns {', '.join(keys)}). "
                  "Fetch with --col competencia or --col tipo-producao.[/]")
        raise typer.Exit(1)
    flags = sisab.irregular(df, ratio=ratio, min_volume=min_volume, keys=tuple(keys))
    places = flags[keys].drop_duplicates()
    counts = flags["regra"].value_counts()
    console.print(f"{len(flags):,} flags in {len(places):,} of {len(df[keys].drop_duplicates()):,} places: "
                  + ", ".join(f"{r} {counts.get(r, 0):,}" for r in sisab.RULES))
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        flags.to_parquet(output, index=False) if output.suffix.lower() == ".parquet" else flags.to_csv(output, index=False)
        console.print(f"Wrote {len(flags):,} flags to {output}.")
    t = Table()
    for c in keys + ["regra", "motivo"]:
        t.add_column(c)
    for r in flags.head(max_rows).itertuples(index=False):
        d = r._asdict()
        t.add_row(*[str(d[c]) for c in keys + ["regra", "motivo"]])
    console.print(t)
    if len(flags) > max_rows:
        console.print(f"[dim]first {max_rows} shown; use -o FILE for all.[/]")


if __name__ == "__main__":
    app()
