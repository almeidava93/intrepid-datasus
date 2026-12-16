# Pitfalls: things to know before you count

CNES is a register, not a record of events. Most wrong answers come from treating it like
SIA. Numbers on this page are from every state, December 2023.

## 1. Each month is a full snapshot: never add months

A facility, team or professional appears in **every** month it is registered. Summing
twelve months counts each facility twelve times. Pick one month (December, for a yearly
series) or average over the months.

```sql
-- facilities per year, on the December snapshot
SELECT competencia // 100 AS ano, COUNT(*) AS estabelecimentos
FROM cnes_st WHERE competencia % 100 = 12
GROUP BY 1 ORDER BY 1;
```

The register also changes with paperwork: a facility updated late, or a municipality
cleaning its register, shows as a jump. Look at several months before reading a trend.

## 2. Most facilities are private offices

Of the 407,633 facilities of December 2023, 189,062 (46%) are private offices
(*consultório isolado*, `TP_UNID = '22'`) and only 116,554 (29%) serve the SUS
(`VINC_SUS = '1'`). Filter by type before counting "health facilities".

| `TP_UNID` | Type | Facilities | SUS |
|---|---|---|---|
| 22 | private office | 189,062 | 2,685 |
| 36 | specialty clinic | 69,459 | 13,569 |
| 02 | health centre / basic unit (UBS) | 41,554 | 41,181 |
| 39 | diagnosis and therapy (SADT) | 29,654 | 9,656 |
| 43 | pharmacy | 15,289 | 3,396 |
| 01 | health post | 7,638 | 7,554 |
| 05 / 07 | general / specialised hospital | 5,381 / 1,017 | 4,315 / 572 |

Primary care units (UBS) are types `01` and `02`: 49,192 in December 2023, in 5,569 of the
5,570 municipalities.

## 3. Count teams that are still active

Deactivated teams stay in the file, some for years: 3,088 of the 113,438 teams of December
2023 (2.7%) were deactivated, 78 of them in August 2020. Count `TP_DESAT = '0'` (active;
`DT_DESAT` is then `900001`).

```sql
SELECT TIPO_EQP, COUNT(*) AS equipes_ativas
FROM cnes_ep WHERE competencia = 202312 AND TP_DESAT = '0'
GROUP BY 1 ORDER BY 2 DESC;
```

## 4. Team type codes changed

Team types were renumbered in 2020: December 2019 still has the old codes, December 2020
the new ones. A family health team was `01`–`03` (with or without oral health), `12`–`15`
(riverine, fluvial) or `24`–`39` (modalities) before and is `70` after; a primary care team
was `16`–`21` (EAB) or `49` before and is `76` after; oral health became its own team, `71`.
A series across years must map the old codes to the new (the [cookbook](examples.md) does).
In December 2023 every active team used the new codes (`70` = 53,511 eSF, `76` =
6,171 eAP, `71` = 38,832 oral health). See [`cnes_ep`](ep.md#team-types).

## 5. One row of PF is a link, not a person

A professional working in two facilities, or in two occupations, has a row for each:
5,690,091 rows were 3,980,214 people. Count `DISTINCT CPF_PROF` (scrambled by DATASUS but
the same for the same person, also across states).

`CPFUNICO` marks one row per person **within a state file**: summing it over the country
counts 4,034,253, because 51,559 people work in more than one state.

```sql
-- doctors (people) and their links
SELECT COUNT(DISTINCT CPF_PROF) AS medicos, COUNT(*) AS vinculos
FROM cnes_pf
WHERE competencia = 202312 AND LEFT(CBO, 4) IN ('2251', '2252', '2253', '2231');
-- 497,602 doctors, 1,553,128 links
```

## 6. Some columns are empty in recent years

`ESFERA_A` (administrative sphere), `NIV_HIER` and `NATUREZA` are blank in every facility
of December 2023, and `TP_PREST` (provider type) is `99`, not filled. Use `NAT_JUR` (legal nature, from June 2012):
`1xxx` is public administration (`1244` = municipality), `2xxx` companies, `3xxx` non-profit
entities, `4xxx` natural persons.

## 7. The state is where the facility is

The partition `uf` is the state of the facility, and `CODUFMUN` (6 digits, IBGE without the
check digit) its municipality; they agree on every row. A professional's residence is in
`cnes_pf.UFMUNRES`.

## 8. Personal data

`cnes_pf` has professionals' names (`NOMEPROF`) and health card numbers (`CNS_PROF`),
published by DATASUS. Aggregate before you share results.
