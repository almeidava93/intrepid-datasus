# Joins

SIM has one table, `sim_do`, so there is no double counting between its tables. This page
shows how it joins the lookup tables and what it shares with SIA, and lists the official
sources.

## Join map

| `sim_do` column | Joins | Notes |
|---|---|---|
| `uf` | [`ufs.uf`](../../lookups/index.md#ufs) | state of **residence** |
| `mun_res`, `mun_ocor` (derived, 6 digits) | first 2 digits = [`ufs.ibge`](../../lookups/index.md#ufs) | use these, not `CODMUNRES`/`CODMUNOCOR`, which have 7 digits until 2005 |
| `CAUSABAS`, `CAUSABAS_O`, `CB_PRE`, `CAUSAMAT` | [`cid10_sim.codigo`](../../lookups/index.md#cid10_sim) | 3 or 4 characters, both join; every `CAUSABAS` of 2024 and 2025 matches (all states) |
| the same | [`cid10.codigo`](../../lookups/index.md#cid10) (SIGTAP) | until 2024: 99.97% of `CAUSABAS` matched (AC 1996–2026, SP and RR 2022); **2025: 98.4%**, see below |
| `OCUP`, `OCUPMAE` | [`ocupacoes.codigo`](../../lookups/index.md#ocupacoes) | CBO-2002, from 2006 only |
| `CODESTAB` | CNES code, e.g. `pa.PA_CODUNI` | the facility where the death occurred |

```sql
-- deaths by underlying cause, with names
SELECT d.CAUSABAS, c.nome, COUNT(*) AS obitos
FROM sim_do d LEFT JOIN cid10_sim c ON c.codigo = d.CAUSABAS
WHERE d.ano = 2025
GROUP BY ALL ORDER BY obitos DESC LIMIT 20;

-- by region of residence
SELECT u.regiao, COUNT(*) AS obitos
FROM sim_do d JOIN ufs u ON u.uf = d.uf
WHERE d.ano = 2024 GROUP BY 1 ORDER BY 2 DESC;
```

### Causes from 2025: `cid10_sim`, not `cid10`

SIM codes deaths from 2025 with the WHO ICD-10 2019 update: new subcategories (`I480`–`I489`
atrial fibrillation, `C800`/`C809`, `A090`/`A099`, `K352`/`K358`, `R572`, `L89x`), new
categories (`R65`, `K64`, `C86`, `G14`) and dengue moved from `A90`/`A91` to `A97`. SIGTAP's
`cid10` has none of them, so 23,861 underlying causes of 2025 (1.6%) find no name there,
against 35 in 2024. The most common: `I489`, `C809`, `A099`, `L899`, `A090`, `C800`, `A979`,
`A972`, `R572`, `K358`. [`cid10_sim`](../../lookups/index.md#cid10_sim), built from
DATASUS's own SIM tables, names every cause of both years, keeps the codes the update
discontinued (still used in 2024) and says which code replaced them.

Joining on the 3-character category (`LEFT(CAUSABAS, 3)`) with `cid10` is no way around
it: 132 deaths of 2025 are in categories SIGTAP lacks (`R65`, `K64`, `C86`, `G14`). And a
series that crosses 2025 must group dengue as `A90`, `A91` and `A97`:

```sql
SELECT ano, COUNT(*) AS obitos_dengue
FROM sim_do
WHERE LEFT(CAUSABAS, 3) IN ('A90', 'A91', 'A97')
GROUP BY 1 ORDER BY 1;
```

To compare a SIA diagnosis (`pa.PA_CIDPRI`, SIGTAP codes) with a SIM cause, both tables
join: every code of `cid10` is also in `cid10_sim`.

## SIM and SIA

There is no patient identifier shared between SIM and SIA (SIM has no CNS), so deaths
cannot be linked to the care a person received. What they share are codes, which allow
comparisons at the level of a facility, a municipality or a cause:

```sql
-- deaths by facility of occurrence: CODESTAB is the same CNES code as pa.PA_CODUNI
SELECT d.CODESTAB AS cnes, COUNT(*) AS obitos
FROM sim_do d
WHERE d.ano = 2024 AND d.uf = 'AC' AND d.CODESTAB IS NOT NULL
GROUP BY 1 ORDER BY 2 DESC LIMIT 10;
```

`pa.PA_OBITO = '1'` marks an outpatient record closed by death: it is not a count of
deaths.

## What the files repeat

| File on the FTP | What it is | Read? |
|---|---|---|
| `DO<UF><YYYY>.dbc` in `SIM/CID10/DORES` | deaths of residents of the state, final | yes: `sim_do` |
| `DO<UF><YYYY>.dbc` in `SIM/PRELIM/DORES` | the same, for the year not yet closed | yes: `sim_do`, marked preliminary |
| `DOBR<YYYY>.dbc` | the whole country: exactly the rows of the 27 state files (row counts checked for 1996 and 2021) | no: it would count every death twice |
| `DOEXT`, `DOINF`, `DOMAT` `<YY>.dbc` in `SIM/CID10/DOFET` | national extracts of external-cause, infant and maternal deaths: subsets of the state files | no |
| `DOFET<YY>.dbc` | fetal deaths (stillbirths), not in the state files | not yet |
| `DOREXT<YY>.dbc` | deaths of Brazilians living abroad (from 2013) | not yet |
| `DOR<UF><YY>.DBC` in `SIM/CID9/DORES` | 1979–1995, ICD-9, another layout | not yet |

## Sources

- File layout: `Estrutura_do_SIM_2025.pdf`, in `/dissemin/publicos/SIM/CID10/DOCS` on the
  DATASUS FTP; the 2006 and pre-2006 layouts are in `Docs_Tabs_CID10.zip` in the same folder.
- DATASUS's own code tables (municipalities, ICD-10 chapters, countries, occupations) are in
  `/dissemin/publicos/SIM/CID10/TABELAS`; its `CID10.DBF` (2020) predates the 2019 update.
- ICD-10 with the 2019 update, as SIM uses it: the TabWin files `CID10_01.CNV` …
  `CID10_22.CNV` in `OBITOS_CID10_TAB.zip`, in `/dissemin/publicos/SIM/CID10/TAB`; the
  source of [`cid10_sim`](../../lookups/index.md#cid10_sim).
- Ministério da Saúde, *Manual de instruções para o preenchimento da Declaração de Óbito*.
