# Joins

The three CNES tables describe the same register from different sides, and every DATASUS
system names facilities by their CNES code. This page shows how the tables join each other,
the lookups and SIA, and lists the official sources.

## Join map

| Column | Joins | Notes |
|---|---|---|
| `CNES` + `competencia` | between `cnes_st`, `cnes_ep`, `cnes_pf` | every team and every link of 2023-12 has its facility in `cnes_st` of the same month |
| `uf` | [`ufs.uf`](../../lookups/index.md#ufs) | state of the facility |
| `CODUFMUN` (6 digits) | first 2 digits = [`ufs.ibge`](../../lookups/index.md#ufs) | municipality of the facility |
| `cnes_pf.CBO` | [`ocupacoes.codigo`](../../lookups/index.md#ocupacoes) | 1,424 of 1,427 codes of 2023-12 match |
| `CNES` | `pa.PA_CODUNI` (SIA), `sim_do.CODESTAB` (SIM) | every outpatient procedure of 2023-12 (370.6 million) matches a facility of that month |

```sql
-- facilities with their state and region
SELECT u.regiao, COUNT(*) FILTER (s.TP_UNID IN ('01', '02')) AS ubs
FROM cnes_st s JOIN ufs u ON u.uf = s.uf
WHERE s.competencia = 202312
GROUP BY 1 ORDER BY 2 DESC;
```

Join on `CNES` **and** `competencia`: a facility's type, teams and staff change, so each
record should meet the register of its own month.

## CNES and SIA

`pa.PA_CODUNI` is the CNES code of the facility that produced the procedure. Joining the
register tells you what kind of facility it was:

```sql
-- outpatient procedures by type of facility
SELECT s.TP_UNID, SUM(pa.PA_QTDAPR) AS procedimentos
FROM pa JOIN cnes_st s ON s.CNES = pa.PA_CODUNI AND s.competencia = pa.competencia
WHERE pa.competencia = 202312
GROUP BY 1 ORDER BY 2 DESC LIMIT 10;
```

In December 2023 pharmacies (`43`, medicines dispensed) produced 71.5 million procedures,
general hospitals (`05`) 67.3 million and UBS (`02`) 43.8 million.

`pa.PA_CBOCOD` and `cnes_pf.CBO` share the CBO occupation code, so production per
professional category can be set against the professionals registered.

## What the files repeat

| File on the FTP | What it is | Read? |
|---|---|---|
| `ST<UF><YY><MM>.dbc` | facilities | yes: `cnes_st` |
| `EP<UF><YY><MM>.dbc` | teams, from 2007-04 | yes: `cnes_ep` |
| `PF<UF><YY><MM>.dbc` | professionals' links | yes: `cnes_pf` |
| `EQ`, `LT`, `SR`, `HB`, `EF`, `EE`, `IN`, `RC`, `GM`, `DC` | equipment, beds by specialty, specialised services, habilitations, teaching, other registers | not yet |

Each file repeats the facility's main columns (`CNES`, `CODUFMUN`, `TP_UNID`, `NAT_JUR`,
...), as they stand in `cnes_st` that month.

## Sources

- File layout: `IT_CNES_1706.pdf` (*Informe Técnico* 2017-06), in
  `/dissemin/publicos/CNES/200508_/doc` on the DATASUS FTP.
- Code tables: the TabWin files in `TAB_CNES.zip`, in `/dissemin/publicos/CNES/200508_/Auxiliar`
  (`TP_ESTAB.CNV` facility types, `tipoeqpC.cnv` team types, `motdesat.cnv`, `TP_DESAT.CNV`,
  `NATJUR.CNV`, ...).
- Column sets were checked on the files: Acre every month (ST, EP) or every third month (PF)
  from the first file to 2026-10, plus Roraima, Federal District and Sergipe at seven dates.
