# Joins

SIM has one table, `sim_do`, so there is no double counting between its tables. This page
shows how it joins the lookup tables and what it shares with SIA, and lists the official
sources.

## Join map

| `sim_do` column | Joins | Notes |
|---|---|---|
| `uf` | [`ufs.uf`](../../lookups/index.md#ufs) | state of **residence** |
| `mun_res`, `mun_ocor` (derived, 6 digits) | first 2 digits = [`ufs.ibge`](../../lookups/index.md#ufs) | use these, not `CODMUNRES`/`CODMUNOCOR`, which have 7 digits until 2005 |
| `CAUSABAS`, `CAUSABAS_O`, `CB_PRE`, `CAUSAMAT` | [`cid10.codigo`](../../lookups/index.md#cid10) | 3 or 4 characters, both join; 99.97% of `CAUSABAS` matched (AC 1996–2026, SP and RR 2022) |
| `OCUP`, `OCUPMAE` | [`ocupacoes.codigo`](../../lookups/index.md#ocupacoes) | CBO-2002, from 2006 only |
| `CODESTAB` | CNES code, e.g. `pa.PA_CODUNI` | the facility where the death occurred |

```sql
-- deaths by underlying cause, with names
SELECT d.CAUSABAS, c.nome, COUNT(*) AS obitos
FROM sim_do d LEFT JOIN cid10 c ON c.codigo = d.CAUSABAS
WHERE d.ano = 2024
GROUP BY ALL ORDER BY obitos DESC LIMIT 20;

-- by region of residence
SELECT u.regiao, COUNT(*) AS obitos
FROM sim_do d JOIN ufs u ON u.uf = d.uf
WHERE d.ano = 2024 GROUP BY 1 ORDER BY 2 DESC;
```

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
  `/dissemin/publicos/SIM/CID10/TABELAS`.
- Ministério da Saúde, *Manual de instruções para o preenchimento da Declaração de Óbito*.
