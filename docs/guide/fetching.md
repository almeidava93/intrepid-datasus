# Fetching data

`datasus fetch` downloads files from the DATASUS FTP, converts them to Parquet and stores
them under `./data` (see [how data is stored](../concepts.md#how-data-is-stored)). Every
command below works the same way for every database and file type: choose the database
with `--database/-D` (`sia`, the default, or `sim`) and its tables with `--table/-T`.

## Look before you download

```bash
# what's on the FTP for SP in 2025, and how big (nothing is downloaded)
uv run datasus available -s SP -f 2025

# the plan for a fetch, without running it
uv run datasus fetch -s all -f 2024 --dry-run
```

## Fetch

```bash
# one state, one year
uv run datasus fetch -s SP -f 2025

# several states, a range of months
uv run datasus fetch -s SP,RJ,MG -f 202401 -t 202406

# a region, or the whole country
uv run datasus fetch -s Nordeste -f 2025
uv run datasus fetch -s all -f 202605

# other SIA file types (pa is the default)
uv run datasus fetch -T aq -s SC -f 2025          # chemotherapy APACs
uv run datasus fetch -T pa,atd -s SE -f 202605    # two file types
uv run datasus fetch -T all -s AC -f 202605       # every file type

# SIM: deaths, one file per state and year (do is SIM's only table so far)
uv run datasus fetch -D sim -s SP -f 2022         # deaths of SP residents in 2022
uv run datasus fetch -D sim -f 1996 -t 2025       # every state, every closed year

# procedure, diagnosis and occupation names (SIGTAP)
uv run datasus sigtap fetch
```

## Options

| Option | Meaning |
|---|---|
| `--database/-D` | Which database: `sia` (default) or `sim`; several like `sia,sim`, or `all`. A table code from another database is an error that names the right one. |
| `--table/-T` | Which tables of the chosen database(s): a code like `pa`, several like `pa,bi`, or `all`. Default `pa` (SIA), `do` (SIM). The codes are listed in `datasus fetch --help` and on the [SIA overview](../databases/sia/index.md#tables-at-a-glance). Note the capital `-T`: lower-case `-t` is `--to`. |
| `--states/-s` | `all` (default), codes like `SP,RJ`, or a region: `Norte`, `Nordeste`, `Sudeste`, `Sul`, `Centro-Oeste`. |
| `--from/-f`, `--to/-t` | `YYYY` or `YYYYMM`. `--to` defaults to the end of `--from` (`-f 2025` = all of 2025). For a yearly system (SIM) only the year counts. |
| `--workers/-w` | Parallel downloads (default 3). |
| `--dry-run` | Show the plan only. |
| `--force` | Download again even if up to date. |
| `--keep-dbc` | Keep the original `.dbc` files. |
| `--yes/-y` | Don't ask for confirmation. |

`available`, `status` and `remove` take the same `-D`, `-T`, `-s`, `-f`, `-t` options (`schema` takes `-D` and `-T`).

To keep data somewhere other than `./data`, set `DATASUS_DATA_DIR` or pass `--data-dir/-d`
**before** the command: `uv run datasus -d /mnt/big/datasus fetch -s SP -f 2025`.

## Keeping data up to date

Re-running the same command is safe and cheap: state-months that match the FTP are skipped;
any whose files changed (DATASUS silently revises recent months, and sometimes re-splits
them into parts) are rebuilt. An interrupted run resumes where it stopped.

SIM publishes the current year as **preliminary** (`available` lists those years). They are
fetched like any other and rebuilt when DATASUS closes the year and moves the file to the
final folder.

```bash
uv run datasus status              # what's stored locally (pa)
uv run datasus status -T all       # ... for every SIA file type
uv run datasus status -D all -T all   # ... for every table of every database
uv run datasus remove -s RR -f 2026   # delete local data
```

## How much space?

| What | Download | Parquet |
|---|---|---|
| PA, one month, all 27 states (May/2026) | ~2.7 GB | ~1 GB, ~71M rows |
| PA, one year, all states | | ~11–13 GB |
| BI, 2008–2026, all states | ~188 GB | ~0.4× that |
| PA, one month of Acre | a few MB | |
| SIM, one year, all states (2024) | ~130 MB | ~66 MB, ~1.5M rows |
| SIM, 1996–2025, all states | ~2.5 GB | ~1.3 GB |

While converting, each worker needs a few GB of temporary disk. Start with one state and
one month, then grow.
