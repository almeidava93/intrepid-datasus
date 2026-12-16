# SISAB (primary care production)

The *Sistema de Informação em Saúde para a Atenção Básica* (SISAB) holds what primary care
teams record in e-SUS APS: individual consultations, dental care, procedures and home
visits by community health workers, by month since Apr/2013.

SISAB is **not** on the DATASUS FTP. The public way to get it is the
[Relatório de Produção](https://sisab.saude.gov.br/paginas/acessoRestrito/relatorio/federal/saude/RelSauProducao.xhtml)
web form, which returns **aggregated counts**: you pick a row and a column dimension and
some filters, and get a cross-table. There are no individual records.

`datasus sisab` fills in that form for you over HTTP, one request per month, and stacks
the answers into one long table.

## Quick start

```bash
uv run datasus sisab options                  # dimensions you can use as --row / --col / --filter
uv run datasus sisab options local-atendimento   # the values of one filter
uv run datasus sisab codes depress            # CID-10 / CIAP-2 codes the form accepts
uv run datasus sisab months                   # months on offer

# Individual consultations by state and month, 2024
uv run datasus sisab fetch --from 2024 -p atendimento-individual --row uf --col competencia -o ai_2024.csv

# Adolescents' depression-related consultations, by municipality and month, São Paulo state
uv run datasus sisab fetch --from 2023 --states SP --row municipio --col competencia \
    --cid F32,F33,ciap:P76 --age 10-19 -o depressao_sp.parquet

# Home visits by reason, two municipalities (IBGE codes), Jan-Jun 2025
uv run datasus sisab fetch --from 202501 --to 202506 -m 355030,330455 \
    --row municipio --col motivo-visita -o visitas.csv
```

## The output

One row per cell of the site's table, with the row's label columns, the column
dimension's value and `quantidade`:

| uf | ibge | municipio | competencia | quantidade |
|---|---|---|---|---|
| SP | 355030 | SÃO PAULO | 202401 | 1378318 |

`competencia` is `YYYYMM`. It is there whenever each request covered one month (the
default) or when `competencia` is the column. `ibge` is the 6-digit municipality code, the
one used by SIA and SIM.

## Options

| Option | What it does |
|---|---|
| `--from`, `--to` | Months, `YYYY` or `YYYYMM`. |
| `--row`, `--col` | Dimensions (`datasus sisab options`). Geographic ones (`brasil`, `regiao`, `uf`, `regiao-saude`, `municipio`) can only be rows. |
| `-p`, `--producao` | `atendimento-individual`, `atendimento-odontologico`, `procedimento` or `visita-domiciliar`. Required unless `tipo-producao` is the row or column. It is set for you when a dimension or code needs one (e.g. `--cid` → `atendimento-individual`). |
| `--states` / `-m` / `--regioes-saude` | Limit to some states (`SP,RJ` or a region like `Nordeste`), municipalities (IBGE codes) or health regions. |
| `-F name=v1,v2` | Filter on a dimension's values, e.g. `-F sexo=1 -F local-atendimento=1,4`. Repeatable. |
| `--cid` | CID-10 and CIAP-2 codes (`F32,ciap:P76`). |
| `--sigtap` | SIGTAP procedure codes (Procedimento only). |
| `--age 10-19` | Age range in years (`--age-days` for days). |
| `--whole` | One request for the whole period instead of one per month. |
| `-o FILE` | Save as `.csv` or `.parquet`. Without it, the first rows are printed. |
| `--refresh` | Ask the site again even for cached months. |
| `-w`, `--workers` | Requests sent at once, each in its own session (1–8, default 1). In a test, 8 workers fetched 8 months in 33 s, against about 26 s per month one at a time. A short burst of 16 also worked, but a long download at 16 made the site drop connections, and 32 at once got errors back. The site is public: keep it modest. |
| `--timeout` | Seconds to wait with no answer before retrying (default 180; each request is tried 4 times). Raise it for heavy queries. |

## Pitfalls

- **A CID code matches only itself.** `F32` counts records coded `F32`, not `F320`–`F329`.
  List subcodes too (`datasus sisab codes F32` shows them), or use the CIAP-2 chapter code.
- **Zero rows are left out.** A municipality with no matching records that month has no
  row. Fill zeros yourself when you need a complete panel.
- **Data change.** The site warns that data are subject to change (late submissions are
  accepted for months). Cached answers keep the values of the day they were fetched; use
  `--refresh` to update them.
- **Slow server.** One request takes seconds to minutes. Answers are cached under
  `<data-dir>/sisab/raw/`, so an interrupted run resumes where it stopped.
- **Choices that belong to one production type** (e.g. `motivo-visita` is Visita
  Domiciliar only, `conduta` is Atendimento Individual only) cannot be mixed in one query.

## Spotting irregular reports

`datasus sisab irregular` reads a file written by `fetch -o` and flags municipality-months
that look like reporting problems, each with its reason:

| Rule | Flags a month when |
|---|---|
| `missing` | the site returned no row for the municipality (nothing recorded at all) |
| `zero` | the count is 0 |
| `drop` | the count is 1/3 or less of the previous month's (`--ratio`) |
| `jump` | the count is 3 times or more the previous month's |

`drop` and `jump` need one of the two months to reach 100 (`--min-volume`), and skip
months next to a missing or zero month, which their own rules cover.

```bash
uv run datasus sisab fetch --from 2025 --row municipio --col tipo-producao -o producao_2025.csv
uv run datasus sisab irregular producao_2025.csv -o irregulares_2025.csv   # Atendimento Individual by default
uv run datasus sisab irregular producao_2025.csv -p "Visita Domiciliar"
```

```text
FEV/2025: 4,078, 68.0x of JAN/2025 (60; median month 4,217)
```

The reason gives the month's count, the change and the municipality's median month. A
`jump` often marks the recovery after a broken month: compare both months with the
median to see which one is off. The first month in the file has no previous month, so
fetch one extra month before the period you study.

## Checking answers

Every CSV the site sends starts with its own summary of the filters it applied
(months, production type, team, professional category, sex, place, age band, CID
codes, places). Before an answer is cached, `fetch` compares that summary, and the
table's rows and columns, with what the query asked for:

- **Refused** (asked again in a new session, then reported; nothing is cached): a
  different month, production type, age band, CID code or place; a filter value
  missing or added; a filter line the query did not ask for (a selection left over in
  the server's session); rows or columns that don't fit the query.
- **Accepted with a warning**: a filter whose values are all there but spelled
  differently from the form's labels, so a reworded label does not stop downloads.

`datasus sisab verify` runs the same check over everything already cached
(`--delete` removes the answers that fail, so the next fetch replaces them):

```bash
uv run datasus sisab verify
```

```text
421 cached answers: 421 OK, 0 wrong.
```

## How it works

The page is a JSF form. For each request the client opens a fresh session (the server
otherwise reuses selections from earlier queries), sends the same AJAX calls the page
sends when you pick a geography, then posts the form with the id of the "Csv" link. Form
element ids (`j_idt76`, ...) are read from the page, so a redeploy that renumbers them
does not break it. If the site changes in a bigger way, `datasus sisab` stops with
"the site may have changed" rather than returning wrong data.

From Python:

```python
from intrepid_datasus import sisab

q = sisab.Query(months=[202401, 202402], row="uf", col="sexo", producao="atendimento-individual")
df = sisab.fetch(q)                      # pandas DataFrame, long format
```
