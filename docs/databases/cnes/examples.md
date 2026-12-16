# SQL cookbook

Queries that answer real questions with CNES. Every query runs as written on **December of
2018 to 2023, every state** (`uv run datasus fetch -D cnes -T all -f 202312`, and the same
for `201812` … `202212`); the trend queries need all six months, the others only 2023-12.
Numbers quoted are from those runs. Remember: each month is a whole snapshot, so a query
picks **one** month per year ([Pitfalls](data-notes.md#1-each-month-is-a-full-snapshot-never-add-months)).

## Primary care

### Did the number of primary care units and teams grow?

```sql
-- team codes changed in 2020: family health was 01-03, 12-15 and 24-39 (with variants),
-- primary care (EAB/EAP) 16-21 and 49. From 2020 they are 70 and 76
WITH equipes AS (
    SELECT competencia,
           COUNT(*) FILTER (TIPO_EQP = '70' OR TIPO_EQP IN ('01', '02', '03', '12', '13', '14', '15')
                            OR TIPO_EQP BETWEEN '24' AND '39') AS esf,
           COUNT(*) FILTER (TIPO_EQP = '76' OR TIPO_EQP BETWEEN '16' AND '21' OR TIPO_EQP = '49') AS eap
    FROM cnes_ep WHERE competencia % 100 = 12 AND TP_DESAT = '0'
    GROUP BY 1)
SELECT s.competencia // 100 AS ano, COUNT(*) AS ubs, e.esf, e.eap
FROM cnes_st s JOIN equipes e USING (competencia)
WHERE s.competencia % 100 = 12 AND s.TP_UNID IN ('01', '02')
GROUP BY ALL ORDER BY 1;
```

| Year | UBS | eSF | eAP |
|---|---|---|---|
| 2018 | 46,351 | 43,597 | 379 |
| 2019 | 46,488 | 44,421 | 253 |
| 2020 | 47,562 | 49,000 | 3,194 |
| 2021 | 48,360 | 50,145 | 4,651 |
| 2022 | 48,771 | 51,223 | 5,212 |
| 2023 | 49,192 | 53,511 | 6,171 |

UBS grew 6% from 2018 to 2023 and family health teams 23%; primary care teams (eAP), a
2019 policy, went from a few hundred to 6,171. The step in 2020 is partly the new codes.

### Which primary care units have no family health or primary care team?

```sql
SELECT s.uf, COUNT(*) AS ubs, COUNT(*) FILTER (e.CNES IS NULL) AS sem_equipe
FROM cnes_st s
LEFT JOIN (SELECT DISTINCT CNES FROM cnes_ep
           WHERE competencia = 202312 AND TP_DESAT = '0' AND TIPO_EQP IN ('70', '76')) e
       ON e.CNES = s.CNES
WHERE s.competencia = 202312 AND s.TP_UNID IN ('01', '02')
GROUP BY 1 ORDER BY 3 DESC;
```

In December 2023, 9,566 of the 49,192 UBS (19%) had no active eSF or eAP team.

### How many doctors work in primary care units, and how many are family doctors?

```sql
SELECT competencia // 100 AS ano,
       COUNT(DISTINCT CPF_PROF) AS medicos_ubs,
       COUNT(DISTINCT CPF_PROF) FILTER (CBO = '225142') AS medicos_esf
FROM cnes_pf
WHERE competencia % 100 = 12 AND TP_UNID IN ('01', '02')
  AND LEFT(CBO, 4) IN ('2251', '2252', '2253', '2231')
GROUP BY 1 ORDER BY 1;
```

| Year | Doctors in UBS | Family and community doctors (`225142`) |
|---|---|---|
| 2018 | 80,843 | 45,678 |
| 2019 | 82,858 | 47,286 |
| 2020 | 91,634 | 50,145 |
| 2021 | 93,478 | 51,610 |
| 2022 | 96,644 | 54,219 |
| 2023 | 106,426 | 61,666 |

Doctors working in UBS grew 32% from 2018 to 2023, about five times as fast as the units.

## Facilities

### How many facilities of each type, and how many serve the SUS?

```sql
SELECT TP_UNID, COUNT(*) AS estabelecimentos,
       COUNT(*) FILTER (VINC_SUS = '1') AS sus,
       COUNT(*) FILTER (LEFT(NAT_JUR, 1) = '1') AS publicos
FROM cnes_st WHERE competencia = 202312
GROUP BY 1 ORDER BY 2 DESC LIMIT 15;
```

46% of the 407,633 facilities are private offices (`22`); 29% serve the SUS. The type names
are in [`cnes_st`](st.md) (column `TP_UNID`).

### Hospital beds per state, SUS and non-SUS facilities

```sql
SELECT uf,
       SUM(QTLEITP1 + QTLEITP2 + QTLEITP3) FILTER (VINC_SUS = '1') AS leitos_sus,
       SUM(QTLEITP1 + QTLEITP2 + QTLEITP3) FILTER (VINC_SUS <> '1') AS leitos_nao_sus
FROM cnes_st WHERE competencia = 202312
GROUP BY 1 ORDER BY 2 DESC;
```

These are the facilities' beds, not the beds offered to the SUS (that split is in the `LT`
file, not read yet).

## Workforce

### Which occupations make up the health workforce?

```sql
SELECT p.CBO, o.nome, COUNT(DISTINCT p.CPF_PROF) AS pessoas
FROM cnes_pf p LEFT JOIN ocupacoes o ON o.codigo = p.CBO
WHERE p.competencia = 202312
GROUP BY ALL ORDER BY 3 DESC LIMIT 15;
```

Needs `datasus sigtap fetch` for the names. Nursing technicians lead (714,508), then nurses
(316,137) and community health agents (295,727).

### How many jobs does a doctor hold?

```sql
SELECT LEAST(n, 5) AS vinculos, COUNT(*) AS medicos
FROM (SELECT CPF_PROF, COUNT(*) AS n FROM cnes_pf
      WHERE competencia = 202312 AND LEFT(CBO, 4) IN ('2251', '2252', '2253', '2231')
      GROUP BY 1)
GROUP BY 1 ORDER BY 1;
```

In December 2023, 139,851 of the 497,602 doctors (28%) had one link; 101,559 (20%) had five
or more.

## On the table pages

| Page | Examples |
|---|---|
| [`cnes_st`](st.md#examples) | UBS per state; beds by legal nature |
| [`cnes_ep`](ep.md#examples) | eSF and eAP teams per state; reasons for deactivation |
| [`cnes_pf`](pf.md#examples) | doctors and their hours per state; doctors in UBS |
