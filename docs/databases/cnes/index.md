# CNES — health facilities, teams and professionals

**CNES** (*Cadastro Nacional de Estabelecimentos de Saúde*) is Brazil's register of every
health facility, public or private, SUS or not: hospitals, primary care units (UBS),
clinics, private offices, pharmacies, laboratories, ambulances. For each facility it
records where it is, what kind it is, who runs it, its beds, the health **teams** based
there, and every **professional** who works there, with occupation and weekly hours.
Every other DATASUS system names facilities by their 7-digit CNES code.

DATASUS publishes the register as a **monthly snapshot**: each month (*competência*) one
file per state holds the whole register as it stood that month. It is not a record of
events: a facility that exists for ten years appears in 120 monthly files.

**Not in these tables (yet):** equipment (`EQ`), beds by specialty (`LT`), specialised
services (`SR`), habilitations (`HB`), and the other CNES file types. Care delivered is in
SIA (outpatient) and SIH (admissions, planned). See [DATASUS databases](../index.md).

## Start here

1. Fetch one month of one small state: `uv run datasus fetch -D cnes -T all -s AC -f 202312`.
2. Read [Pitfalls](data-notes.md): **never add months together**, count teams that are
   still active, and count people, not links.
3. Open the table pages ([`cnes_st`](st.md), [`cnes_ep`](ep.md), [`cnes_pf`](pf.md)) and
   borrow a query from the [SQL cookbook](examples.md).

## How CNES records the health system

The municipal or state health office (or the facility itself, for private ones) keeps the
facility's register up to date in the CNES system. Every month DATASUS takes a copy of the
register and splits it into files by subject: facilities (`ST`), teams (`EP`), professionals
(`PF`), equipment (`EQ`), beds (`LT`), and others. Each file repeats the facility's main
columns (code, municipality, type, legal nature), so most questions need only one table.

| CNES file | One row is | Table here |
|---|---|---|
| `ST` — *Estabelecimentos* | a facility | [`cnes_st`](st.md) |
| `EP` — *Equipes* | a health team (family health, primary care, oral health, multiprofessional, ...) | [`cnes_ep`](ep.md) |
| `PF` — *Profissionais* | a link (*vínculo*) of one professional to one facility in one occupation | [`cnes_pf`](pf.md) |

## Which table do I need?

| I want to know... | Use | Coverage |
|---|---|---|
| How many facilities of each type (UBS, hospital, CAPS, ...) per municipality, and how it changed | [`cnes_st`](st.md) `TP_UNID` | 2005-08 → |
| Public or private, SUS or not | [`cnes_st`](st.md) `NAT_JUR`, `VINC_SUS` | `NAT_JUR` 2012-06 → |
| Hospital beds (surgical, clinical, complementary) | [`cnes_st`](st.md) `QTLEITP1`–`QTLEITP3` | 2005-08 → |
| How many family health (eSF) and primary care (eAP) teams per municipality | [`cnes_ep`](ep.md) `TIPO_EQP` | 2007-04 → |
| How many doctors, nurses, community health agents, and their weekly hours | [`cnes_pf`](pf.md) `CBO`, `HORA_AMB` | 2005-08 → |
| The type of facility behind SIA procedures | `pa.PA_CODUNI` = [`cnes_st`](st.md) `CNES` | see [Joins](joins.md) |
| Occupation **names** | [`ocupacoes`](../../lookups/index.md#ocupacoes) | |

## Tables at a glance

| Table | One row is | Fetch with | Coverage | Dec/2023, Brazil |
|---|---|---|---|---|
| [`cnes_st`](st.md) | a facility in a month | `-D cnes` (or `-D cnes -T st`) | 2005-08 → | 407,633 rows, 13.7 MB |
| [`cnes_ep`](ep.md) | a team in a month | `-D cnes -T ep` | 2007-04 → | 113,438 rows, 4.5 MB |
| [`cnes_pf`](pf.md) | a professional's link to a facility in a month | `-D cnes -T pf` | 2005-08 → | 5,690,091 rows, 183 MB |

One month of the three tables for the whole country is a 312 MB download and about 200 MB
as Parquet. The whole history is much larger (ST alone: 47 GB of `.dbc` for 255 months), so
fetch the months you need: December of each year is the usual choice for yearly series.
