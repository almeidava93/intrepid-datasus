# SIM — mortality

**SIM** (*Sistema de Informações sobre Mortalidade*) holds every death certificate
(*Declaração de Óbito*, DO) registered in Brazil: who died (age, sex, race/colour,
schooling, occupation, residence), when, where (hospital, home, public road; which
municipality and facility), and of what (the causes the doctor wrote, coded in ICD-10, and
the one **underlying cause** that official statistics count). Unlike SIA, it is not
billing data: it covers every death, in public or private care, paid by SUS or not.
DATASUS publishes one file per state of **residence** per **year**, from 1996.

**Not in this table (yet):** fetal deaths (stillbirths, published apart as `DOFET`),
deaths before 1996 (ICD-9 files, 1979–1995), and deaths of Brazilians living abroad
(`DOREXT`). Births are in SINASC, hospital admissions in SIH (both planned). See
[DATASUS databases](../index.md).

## Start here

1. Fetch one year of one small state: `uv run datasus fetch -D sim -s AC -f 2024`, then
   `uv run datasus sigtap fetch` for cause names.
2. Read [Pitfalls](data-notes.md): the file's state is where the person **lived**, the
   recent year is **preliminary**, and age, sex and municipality are coded.
3. Open the [`sim_do`](do.md) page for every column, and borrow a query from the
   [SQL cookbook](examples.md).

## How SIM records a death

A doctor fills in the death certificate: identification, residence, place of death, the
**causes of death** in two parts, and, for a child under one year or a woman of
childbearing age, details of the pregnancy and birth.

| Part of the certificate | What it says | Columns |
|---|---|---|
| Part I, lines a–d | the chain of events: line a is the immediate cause, each next line the cause of the line above | `LINHAA` … `LINHAD` |
| Part II | other conditions that contributed | `LINHAII` |
| **Underlying cause** | the disease or injury that started the chain, selected by coders and software (ICD rules) from all the lines | `CAUSABAS` |

Mortality statistics count each death once, by its underlying cause. Use `CAUSABAS` for
"deaths from X"; search all the lines (`ATESTADO`, from 2014, or `LINHAA`–`LINHAII`) for
"deaths **with** X mentioned".

Deaths that are maternal, infant, fetal or of ill-defined cause are **investigated** by
health surveillance teams, which may correct the cause months later (`TPPOS`,
`CAUSABAS_O` = the cause before investigation). That is one reason DATASUS publishes the
current year as preliminary.

## Which table do I need?

| I want to know... | Use | Coverage |
|---|---|---|
| How many people died, of what, by year, state, municipality, age, sex, race/colour | [`sim_do`](do.md) | 1996 → |
| Infant mortality (deaths under 1 year), with birth weight and gestation | [`sim_do`](do.md) `WHERE idade_anos = 0` | 1996 → |
| Maternal deaths | [`sim_do`](do.md) `WHERE CAUSABAS LIKE 'O%'` | 1996 → |
| Violent deaths: homicide, suicide, traffic | [`sim_do`](do.md) `WHERE CAUSABAS BETWEEN 'V01' AND 'Y99'` | 1996 → |
| Where people die (hospital, home) and in which facility | [`sim_do`](do.md) `LOCOCOR`, `CODESTAB` | 1996 → (`CODESTAB` 2001 →) |
| Cause **names** | [`cid10_sim`](../../lookups/index.md#cid10_sim) (built in; has the 2019 codes used from 2025) | 1996 → |
| Mortality **rates** | `sim_do` divided by population (not included yet: IBGE estimates) | — |

## Tables at a glance

| Table | One row is | Fetch with | Coverage |
|---|---|---|---|
| [`sim_do`](do.md) | one death (non-fetal), in the file of the state where the person lived | `-D sim` (or `-D sim -T do`) | 1996–2025 final; 2026 preliminary |

A full download, every state from 1996 to 2025, is about 2.5 GB of `.dbc` files and 1.3 GB
as Parquet; one year of the whole country is about 130 MB (1.5 million deaths in 2024).
Every year has every state, so a missing state-year in `datasus status -D sim` means a
failed download, not missing data.
