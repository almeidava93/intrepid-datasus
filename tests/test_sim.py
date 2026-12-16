"""SIM (mortality): the second database. Registry, --database, yearly partitions,
preliminary files, conversion, typed view and CLI, and that SIA behaves as before."""
import json

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from typer.testing import CliRunner

from intrepid_datasus import catalog as c, convert, dictionary_sim, query
from intrepid_datasus.cli import app
from intrepid_datasus.store import Store

FINAL, PRELIM = c.FTP_SIM_DIR, c.FTP_SIM_PRELIM_DIR

# Real columns (DOAC2022.dbc, 87 columns, the layout of 2019-2026) with their DBF widths.
DO_2022 = [
    ("ORIGEM", 1), ("TIPOBITO", 1), ("DTOBITO", 8), ("HORAOBITO", 5), ("NATURAL", 3), ("CODMUNNATU", 7),
    ("DTNASC", 8), ("IDADE", 3), ("SEXO", 1), ("RACACOR", 1), ("ESTCIV", 1), ("ESC", 1), ("ESC2010", 1),
    ("SERIESCFAL", 1), ("OCUP", 6), ("CODMUNRES", 7), ("LOCOCOR", 1), ("CODESTAB", 8), ("ESTABDESCR", 40),
    ("CODMUNOCOR", 7), ("IDADEMAE", 2), ("ESCMAE", 1), ("ESCMAE2010", 1), ("SERIESCMAE", 1), ("OCUPMAE", 6),
    ("QTDFILVIVO", 2), ("QTDFILMORT", 2), ("GRAVIDEZ", 1), ("SEMAGESTAC", 3), ("GESTACAO", 1), ("PARTO", 1),
    ("OBITOPARTO", 1), ("PESO", 4), ("TPMORTEOCO", 1), ("OBITOGRAV", 1), ("OBITOPUERP", 1), ("ASSISTMED", 1),
    ("EXAME", 1), ("CIRURGIA", 1), ("NECROPSIA", 1), ("LINHAA", 20), ("LINHAB", 20), ("LINHAC", 20),
    ("LINHAD", 20), ("LINHAII", 30), ("CAUSABAS", 4), ("CB_PRE", 4), ("COMUNSVOIM", 7), ("DTATESTADO", 8),
    ("CIRCOBITO", 1), ("ACIDTRAB", 1), ("FONTE", 1), ("NUMEROLOTE", 8), ("TPPOS", 1), ("DTINVESTIG", 8),
    ("CAUSABAS_O", 4), ("DTCADASTRO", 8), ("ATESTANTE", 1), ("STCODIFICA", 1), ("CODIFICADO", 1),
    ("VERSAOSIST", 7), ("VERSAOSCB", 7), ("FONTEINV", 8), ("DTRECEBIM", 8), ("ATESTADO", 50),
    ("DTRECORIGA", 8), ("CAUSAMAT", 4), ("ESCMAEAGR1", 2), ("ESCFALAGR1", 2), ("STDOEPIDEM", 1),
    ("STDONOVA", 1), ("DIFDATA", 8), ("NUDIASOBCO", 4), ("NUDIASOBIN", 4), ("DTCADINV", 8),
    ("TPOBITOCOR", 1), ("DTCONINV", 8), ("FONTES", 6), ("TPRESGINFO", 2), ("TPNIVELINV", 1),
    ("NUDIASINF", 4), ("DTCADINF", 8), ("MORTEPARTO", 1), ("DTCONCASO", 8), ("FONTESINF", 7),
    ("ALTCAUSA", 1), ("CONTADOR", 8),
]
# DOAC1996.dbc: 40 columns, 7-digit municipality codes, lower-case 'contador'.
DO_1996 = [
    ("contador", 8), ("TIPOBITO", 8), ("DTOBITO", 8), ("NATURAL", 7), ("DTNASC", 8), ("IDADE", 5),
    ("SEXO", 4), ("RACACOR", 7), ("ESTCIV", 6), ("ESC", 3), ("OCUP", 5), ("CODBAIRES", 9), ("CODMUNRES", 9),
    ("LOCOCOR", 7), ("CODMUNOCOR", 10), ("IDADEMAE", 8), ("ESCMAE", 6), ("OCUPMAE", 7), ("QTDFILVIVO", 10),
    ("QTDFILMORT", 10), ("GRAVIDEZ", 8), ("GESTACAO", 8), ("PARTO", 5), ("OBITOPARTO", 10), ("PESO", 4),
    ("OBITOGRAV", 9), ("OBITOPUERP", 10), ("ASSISTMED", 9), ("EXAME", 5), ("CIRURGIA", 8), ("NECROPSIA", 9),
    ("CAUSABAS", 8), ("LINHAA", 6), ("LINHAB", 6), ("LINHAC", 6), ("LINHAD", 6), ("LINHAII", 7),
    ("CIRCOBITO", 9), ("ACIDTRAB", 8), ("FONTE", 5),
]
# Every column seen in any DO file 1996-2026 (all 27 states, every year; 13 column sets).
DO_ALL = {n.upper() for n, _ in DO_2022 + DO_1996} | {
    "UFINFORM", "CODBAIOCOR", "TPASSINA", "NUMERODN", "DTRECORIG", "CODMUNCART", "CODCART", "NUMREGCART",
    "DTREGCART", "EXPDIFDATA", "CRM",
}


# ------------------------------------------------------------------ registry
def test_databases_keep_sia_as_it_was():
    assert list(c.DATABASES)[:2] == ["SIA", "SIM"] and c.DEFAULT_DATABASES == ("SIA",)
    assert c.DATABASES["SIA"].types is c.REGISTRY and c.DATABASES["SIA"].default == c.DEFAULT_TABLES == ("PA",)
    assert "DO" not in c.REGISTRY  # REGISTRY stays SIA's
    assert all(ft.id == ft.code and ft.database == "SIA" and ft.period == "month" for ft in c.REGISTRY.values())
    assert c.file_type("PA") is c.PA and c.file_type("pa") is c.PA and c.file_type("SIM/DO") is c.DO
    assert c.all_types()[len(c.REGISTRY)] is c.DO and c.DO.eras[0] in c.all_eras()


def test_do_registered():
    do = c.DATABASES["SIM"].types["DO"]
    assert do is c.DO and c.DATABASES["SIM"].default == ("DO",)
    assert (do.id, do.label, do.database, do.period, do.period_col) == ("SIM/DO", "SIM DO", "SIM", "year", "ano")
    assert [(e.key, e.ftp_dir, e.prelim_dir, e.first, e.last) for e in do.eras] == [
        ("sim_do", FINAL, PRELIM, 1996, 9999)]
    assert do.eras[0].ftp_dirs == (FINAL, PRELIM)
    assert do.eras[0].quantity_cols == dictionary_sim.DO_QUANTITY_COLS
    with pytest.raises(ValueError):
        do.era_for(1995)


def test_yearly_periods():
    do = c.DO
    assert do.span(202201, 202412) == (2022, 2024) and do.span(0, 999912) == (0, 9999)
    assert c.PA.span(202201, 202412) == (202201, 202412)
    assert (do.fmt(2022), c.PA.fmt(202605)) == ("2022", "2026-05")
    assert do.periods(2020, 2022) == [2020, 2021, 2022] and c.PA.periods(202511, 202602) == [202511, 202512, 202601, 202602]
    with pytest.raises(ValueError, match="own pattern"):
        c.FileType("XX", "x", (), period="year")
    with pytest.raises(ValueError):
        c.FileType("XX", "x", (), period="week")


def test_dictionary_covers_every_column():
    assert {k.upper() for k in dictionary_sim.DO} == DO_ALL | {"ANO", "UF", "_ARQUIVO_ORIGEM"}
    assert all(d.strip() for d in dictionary_sim.DO.values())
    assert [n for n, _ in dictionary_sim.DO_DERIVED] == list(dictionary_sim.DO_DERIVED_DOC)
    # derived names must not clash with raw ones (DuckDB names are case-insensitive)
    assert not {n.upper() for n, _ in dictionary_sim.DO_DERIVED} & DO_ALL
    assert set(dictionary_sim.DO_QUANTITY_COLS) <= DO_ALL


# ------------------------------------------------------------------ names
@pytest.mark.parametrize("name,uf,year", [
    ("DOAC1996.dbc", "AC", 1996), ("DOSP2022.dbc", "SP", 2022), ("DORR2022.DBC", "RR", 2022),
    ("DORO2026.dbc", "RO", 2026), ("DOPA2010.dbc", "PA", 2010),
])
def test_do_names(name, uf, year):
    rf = c.parse_name(name, 5)
    assert (rf.table, rf.uf, rf.competencia, rf.part, rf.preliminary) == ("SIM/DO", uf, year, "", False)
    assert all(ft.parse(name) is None for ft in c.REGISTRY.values())


@pytest.mark.parametrize("name", [
    "DOBR2022.dbc",   # national file: the sum of the state files
    "DORAC79.DBC",    # CID-9 era (1979-1995), not supported yet
    "DOEXT22.dbc", "DOFET22.dbc", "DOINF22.dbc", "DOMAT22.dbc", "DOREXT22.dbc",  # national extracts
    "DOSP22.dbc", "DOSP2022a.dbc", "DOXX2022.dbc", "DOSP2022.dbf",
])
def test_do_rejects_other_names(name):
    assert c.DO.parse(name) is None


def test_sia_names_are_not_claimed_by_sim():
    for name in ("PASP2605a.dbc", "BISP2605_1.dbc", "ADPA2605.dbc"):
        assert c.parse_name(name).table == name[:2]


# ------------------------------------------------------- listing, partitions
def test_wanted_dirs_and_preliminary_listing():
    assert c.wanted_dirs([c.DO], 202201, 202212) == {FINAL: [c.DO.eras[0]], PRELIM: [c.DO.eras[0]]}
    assert c.wanted_dirs([c.DO], 199001, 199512) == {}
    assert c.wanted_dirs([c.PA, c.DO], 202501, 202512) == {
        c.FTP_CURRENT_DIR: [c.PA.eras[1]], FINAL: [c.DO.eras[0]], PRELIM: [c.DO.eras[0]]}

    got = c.match_listing([("DOSP2026.dbc", 9), ("DOBR2026.dbc", 99), ("Leia-me.txt", 1)], [c.DO], [c.DO.eras[0]],
                          preliminary=True)
    assert [(f.name, f.preliminary) for f in got] == [("DOSP2026.dbc", True)]


def test_final_file_wins_over_preliminary():
    final = c.parse_name("DOSP2025.dbc", 100)
    from dataclasses import replace
    prelim_same = replace(c.parse_name("DOSP2025.dbc", 90), preliminary=True)
    prelim_new = replace(c.parse_name("DOSP2026.dbc", 50), preliminary=True)
    parts = c.group([prelim_same, final, prelim_new])
    assert [(p.key, p.preliminary, p.size) for p in parts] == [
        ("SIM/DO/SP/2025", False, 100), ("SIM/DO/SP/2026", True, 50)]
    assert parts[1].label == "SIM DO SP 2026 (preliminary)" and parts[0].label == "SIM DO SP 2025"
    assert parts[1].signature() == {"PRELIM/DOSP2026.dbc": 50} and parts[0].signature() == {"DOSP2025.dbc": 100}


def test_select_by_year():
    parts = c.group([c.parse_name(n, 1) for n in ("DOSP2021.dbc", "DOSP2022.dbc", "DOAC2022.dbc", "PASP2205.dbc")])
    # a yearly table matches any month of its year; PA 2022-05 is outside March
    assert [p.key for p in c.select(parts, {"SP"}, 202203, 202203)] == ["SIM/DO/SP/2022"]
    assert [p.key for p in c.select(parts, None, 202201, 202212, {"SIM/DO"})] == ["SIM/DO/AC/2022", "SIM/DO/SP/2022"]
    assert [p.key for p in c.select(parts, None, 202205, 202205, {"PA"})] == ["PA/SP/202205"]


# ---------------------------------------------------------- --database / -T
def test_parse_databases_and_tables():
    assert c.parse_databases(None) == [c.DATABASES["SIA"]] and c.parse_databases("SIM") == [c.DATABASES["SIM"]]
    assert [d.code for d in c.parse_databases("sim, sia")] == ["SIA", "SIM"]
    assert [d.code for d in c.parse_databases("all")] == list(c.DATABASES)
    with pytest.raises(ValueError, match="unknown database"):
        c.parse_databases("sih")

    assert c.parse_tables(None) == [c.PA] and c.parse_tables("all") == list(c.REGISTRY.values())  # as before
    assert c.parse_tables(None, "sim") == [c.DO] and c.parse_tables("do", "sim") == [c.DO]
    assert c.parse_tables("all", "sim") == [c.DO]
    assert c.parse_tables(None, "all") == [c.PA, c.DO, *(db.types[t] for db in list(c.DATABASES.values())[2:] for t in db.default)]
    assert c.parse_tables("do,bi", "sia,sim") == [c.BI, c.DO]
    assert c.parse_tables("all", "all") == c.all_types()
    with pytest.raises(ValueError, match="do is a SIM table: add --database sim"):
        c.parse_tables("do")
    with pytest.raises(ValueError, match="pa is a SIA table"):
        c.parse_tables("pa", "sim")


# ------------------------------------------------------------- store, views
def add(store, p, rows):
    built = store.tmp / "b"
    built.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(rows), built / (p.files[0].name[:-4] + ".parquet"))
    store.record(p, len(rows), store.publish(p, built))


def part(name, size=100, preliminary=False):
    from dataclasses import replace
    rf = c.parse_name(name, size)
    return c.group([replace(rf, preliminary=preliminary)])[0]


def do_row(fields, **kw):
    base = {n: "" for n, _ in fields}
    base.update(kw)
    return [base[n] for n, _ in fields]


@pytest.fixture
def store(tmp_path, make_dbf):
    """SIA PA plus SIM DO for AC 1996 (old layout) and 2022, and SP 2026 (preliminary),
    converted from DBF files with the real column names."""
    s = Store(tmp_path / "data")
    add(s, c.group([c.parse_name("PAAC2205.dbc", 10)])[0], [{"PA_QTDAPR": "4"}])
    for name, fields, rows, prelim in [
        ("DOAC1996", DO_1996, [do_row(DO_1996, contador="1", TIPOBITO="2", DTOBITO="05031996", IDADE="465",
                                      SEXO="1", CODMUNRES="1200401", CODMUNOCOR="1200401", CAUSABAS="I219")], False),
        ("DOAC2022", DO_2022, [
            do_row(DO_2022, CONTADOR="7", TIPOBITO="2", DTOBITO="10022022", DTNASC="01011950", IDADE="472", SEXO="2",
                   CODMUNRES="120040", CODMUNOCOR="120040", CAUSABAS="J189", PESO="", QTDFILVIVO="03"),
            do_row(DO_2022, CONTADOR="8", TIPOBITO="2", DTOBITO="11022022", IDADE="203", SEXO="1",
                   CODMUNRES="120040", CODMUNOCOR="130260", CAUSABAS="P369", PESO="0850", IDADEMAE="19"),
            do_row(DO_2022, CONTADOR="9", TIPOBITO="2", DTOBITO="12022022", IDADE="999", SEXO="0",
                   CODMUNRES="120040", CAUSABAS="R99", PESO="x")], False),
        ("DOSP2026", DO_2022, [do_row(DO_2022, CONTADOR="1", DTOBITO="01012026", IDADE="501", SEXO="2",
                                      CODMUNRES="355030", CAUSABAS="I10")], True),
    ]:
        p = part(name + ".dbc", preliminary=prelim)
        built = s.tmp / "b"
        built.mkdir(parents=True, exist_ok=True)
        dbf = make_dbf(name + ".dbf", fields, rows)
        n = convert.dbf_to_parquet(dbf, built / (name + ".parquet"), origin=name + ".dbc")
        s.record(p, n, s.publish(p, built))
    return s


def test_layout_and_manifest(store):
    assert (store.root / "sim_do" / "ano=2022" / "uf=AC" / "DOAC2022.parquet").exists()
    assert store.partition_dir("SP", 2026, "SIM/DO") == store.root / "sim_do" / "ano=2026" / "uf=SP"
    m = store.manifest()
    assert m["SIM/DO/AC/2022"] | {"fetched_at": "", "bytes": 0} == {
        "table": "SIM/DO", "uf": "AC", "competencia": 2022, "files": {"DOAC2022.dbc": 100}, "rows": 3,
        "bytes": 0, "fetched_at": ""}
    assert m["SIM/DO/SP/2026"]["files"] == {"PRELIM/DOSP2026.dbc": 100}
    assert store.is_current(part("DOAC2022.dbc"))
    assert not store.is_current(part("DOSP2026.dbc"))  # moved to the final folder: rebuild
    assert store.is_current(part("DOSP2026.dbc", preliminary=True))
    assert "PA/AC/202205" in m and store.is_current(c.group([c.parse_name("PAAC2205.dbc", 10)])[0])


def test_manifest_written_by_an_older_version_still_reads(store):
    """Old entries carry no 'table' only for PA; a SIM key with four parts must keep its id."""
    raw = json.loads(store.manifest_path.read_text())
    for v in raw.values():
        v.pop("table")
    store.manifest_path.write_text(json.dumps(raw))
    m = store.manifest()
    assert m["SIM/DO/AC/2022"]["table"] == "SIM/DO" and m["PA/AC/202205"]["table"] == "PA"


def test_remove_sim_partition(store):
    assert store.remove(["SIM/DO/AC/2022"]) > 0
    assert "SIM/DO/AC/2022" not in store.manifest() and not store.partition_dir("AC", 2022, "SIM/DO").exists()
    assert "SIM/DO/AC/1996" in store.manifest()


def test_sim_views(store):
    con = query.connect(store)
    assert {"pa", "pa_raw", "sim_do", "sim_do_raw"} <= set(query.views(con))
    rows = con.execute("""SELECT ano, uf, COUNT(*), COUNT(CONTADOR), MIN(length(CODMUNRES)), MIN(length(mun_res))
                          FROM sim_do GROUP BY ALL ORDER BY ano""").fetchall()
    # 'contador' (1996) and 'CONTADOR' (2022) are one column; mun_res is always 6 digits
    assert rows == [(1996, "AC", 1, 1, 7, 6), (2022, "AC", 3, 3, 6, 6), (2026, "SP", 1, 1, 6, 6)]
    got = con.execute("""SELECT IDADE, idade_anos, sexo_mf, data_obito, data_nasc, mun_ocor, PESO, IDADEMAE, QTDFILVIVO
                         FROM sim_do WHERE ano = 2022 ORDER BY CONTADOR""").fetchall()
    import datetime as dt
    assert got == [
        ("472", 72, "F", dt.date(2022, 2, 10), dt.date(1950, 1, 1), "120040", None, None, 3),
        ("203", 0, "M", dt.date(2022, 2, 11), None, "130260", 850, 19, None),
        ("999", None, None, dt.date(2022, 2, 12), None, None, None, None, None),  # 'x' -> NULL
    ]
    assert con.execute("SELECT idade_anos, mun_res FROM sim_do WHERE ano = 1996").fetchone() == (65, "120040")
    assert con.execute("SELECT idade_anos FROM sim_do WHERE ano = 2026").fetchone() == (101,)
    assert con.execute("SELECT typeof(PESO), typeof(ano), typeof(CAUSABAS) FROM sim_do LIMIT 1").fetchone() == (
        "BIGINT", "INTEGER", "VARCHAR")
    assert con.execute("SELECT SUM(PA_QTDAPR) FROM pa").fetchone() == (4,)


# ------------------------------------------------------------------- CLI
runner = CliRunner()

# Rich draws header rows with heavy borders on some terminals (┃ on Linux CI) and light
# ones (│) on others: compare cell text, not border characters.
_BORDERS = "│┃|"


def rows(output: str) -> list[list[str]]:
    """The table rows of a CLI output, as lists of stripped cell texts."""
    out = []
    for ln in output.splitlines():
        if ln[:1] in _BORDERS:
            for b in _BORDERS[1:]:
                ln = ln.replace(b, _BORDERS[0])
            out.append([c.strip() for c in ln.strip(_BORDERS[0]).split(_BORDERS[0])])
    return out


def run(store, *args):
    return runner.invoke(app, ["--data-dir", str(store.root), *args])


def test_cli_status_by_database(store):
    r = run(store, "status")  # default: SIA's PA, as before
    assert r.exit_code == 0, r.output
    assert "pa (" in r.output and "sim do" not in r.output
    r = run(store, "status", "-D", "sim")
    assert r.exit_code == 0, r.output
    assert "sim do (Declarações de Óbito)" in r.output and "pa (" not in r.output
    assert "Years" in r.output and "1996" in r.output and "2026" in r.output
    assert ["AC", "2", "1996", "2022", "25"] in [r_[:5] for r_ in rows(r.output)]  # 25 years missing in between
    r = run(store, "status", "-D", "sim", "--by", "year")  # one row per year, states counted
    table = rows(r.output)
    assert table[0] == ["Year", "States", "Rows", "Size"] and ["2022", "1", "3"] in [r_[:3] for r_ in table]
    r = run(store, "status", "-D", "all", "-T", "all", "--by", "month")
    assert r.exit_code == 0, r.output
    assert "pa (" in r.output and "sim do" in r.output
    r = run(store, "status", "-T", "do")
    assert r.exit_code != 0 and "SIM table" in r.output


def test_cli_remove_and_schema(store):
    r = run(store, "remove", "-D", "sim", "-f", "2022", "-y")
    assert r.exit_code == 0, r.output
    assert "SIM/DO/AC/2022" not in store.manifest() and "PA/AC/202205" in store.manifest()
    r = run(store, "remove", "-f", "2026", "-y")  # SIA by default: the SIM 2026 file stays
    assert "SIM/DO/SP/2026" in store.manifest()
    r = run(store, "schema", "-D", "sim")
    assert r.exit_code == 0, r.output
    assert "View sim_do" in r.output and "idade_anos" in r.output and "UNDERLYING" in r.output
    # no column without a description (contador is looked up as CONTADOR)
    starts = [r_ for r_ in rows(r.output)[1:] if len(r_) == 3 and r_[0]]  # first line of each column's row
    expected = len({c.upper() for c, _ in DO_1996 + DO_2022}) + 3 + len(dictionary_sim.DO_DERIVED)
    assert len(starts) == expected and all(r_[2] for r_ in starts), [r_ for r_ in starts if not r_[2]]


def test_cli_fetch_and_available_sim(store, monkeypatch):
    seen = []

    def fake_list(types, start, end):
        seen.append(([t.id for t in types], start, end))
        from dataclasses import replace
        files = [c.parse_name(n, 10) for n in ("DOAC2022.dbc", "DOSP2025.dbc", "PAAC2205.dbc")]
        files.append(replace(c.parse_name("DOSP2026.dbc", 100), preliminary=True))
        return [f for f in files if f.table in {t.id for t in types}]

    monkeypatch.setattr(c, "list_remote", fake_list)
    r = run(store, "fetch", "-D", "sim", "-f", "2022", "-t", "2026", "--dry-run")
    assert r.exit_code == 0, r.output
    assert seen[-1] == (["SIM/DO"], 202201, 202612)
    # AC 2022 is stored with another size; SP 2026 was stored as the same preliminary file
    assert "SIM DO AC 2022" in r.output and "SIM DO SP 2025" in r.output and "SIM DO SP 2026" not in r.output
    assert "3 state-years match: 1 already up to date" in r.output
    r = run(store, "fetch", "-s", "AC", "-f", "202205", "--dry-run")  # SIA by default
    assert seen[-1][0] == ["PA"] and "1 state-months match: 1 already up to date" in r.output
    r = run(store, "available", "-D", "sim")
    assert r.exit_code == 0, r.output
    assert "Available on DATASUS FTP: sim do" in r.output and "Preliminary" in r.output and "2026" in r.output
