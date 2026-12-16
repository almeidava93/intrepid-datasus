# Pitfalls: things to know before you count

SIM is easier to count than SIA: **one row is one death**, so `COUNT(*)` is right. The
traps are in what the file's state and year mean, in a few coded columns, and in
comparing ICD-10 codes as text. Numbers on this page are from every state, 2019–2024,
unless a state or year is named.

## 1. The state of a file is where the person lived

DATASUS publishes one file per state of **residence**: `DOSP2024.dbc` holds the deaths of
São Paulo residents, wherever they died. So the partition `uf` is the state of residence,
and `mun_res` (derived, 6 digits) the municipality of residence. Where the death happened
is in `mun_ocor` and `CODESTAB` (the facility).

In 2024, 1.2% of deaths happened in another state (5.5% of Goiás residents: 72% of those
in the Federal District) and **25.6% in another municipality**. For "how many people
from X died" use residence; for "how many deaths did hospitals in X see" use occurrence,
and fetch **every** state, because the deaths that happened in X are spread over the files
of the states where the people lived.

```sql
-- deaths that occurred in the Federal District, whatever the state of residence
SELECT COUNT(*) FROM sim_do WHERE ano = 2024 AND LEFT(mun_ocor, 2) = '53';
```

## 2. The latest year is preliminary

The current year (2026 in December 2026) comes from `SIM/PRELIM`: it is incomplete (the
2026 files had 912,010 deaths in December, against 1.5 million in a full year) and its causes
are still being investigated. `datasus available -D sim` names the preliminary years, and
`fetch` rebuilds them when DATASUS closes the year. Don't compare a preliminary year with
closed ones.

Even closed years change a little: investigations of maternal, infant and ill-defined
deaths correct causes for months (8.5% of 2024 deaths have an underlying cause different
from the one first selected, `CAUSABAS <> CAUSABAS_O`). Re-run `datasus fetch -D sim` to
pick up revisions.

## 3. Compare ICD-10 ranges on the first three characters

`CAUSABAS` has 3 characters when the category has no subdivisions (`I10`, `R99`: 15% of
2024 deaths) and 4 otherwise (`I219`). Text comparison then drops 4-character codes at the
end of a range, **silently**: `'X849' > 'X84'`.

```sql
-- Wrong: misses X840-X849 (16,444 suicides in 2024)
SELECT COUNT(*) FROM sim_do WHERE ano = 2024 AND CAUSABAS BETWEEN 'X60' AND 'X84';
-- Right: 16,751
SELECT COUNT(*) FROM sim_do WHERE ano = 2024 AND LEFT(CAUSABAS, 3) BETWEEN 'X60' AND 'X84';
```

Use `LEFT(CAUSABAS, 3)` for ranges and categories, `LEFT(CAUSABAS, 1)` for chapters, and
`LIKE 'I21%'` for one category. Joining names works for both lengths (`cid10_sim` has `I10`
and `I219`): every underlying cause of 2024 and 2025 joins. SIGTAP's `cid10` lacks the
codes of the ICD-10 2019 update, used from 2025 (1.6% of 2025 deaths): see
[Joins](joins.md#causes-from-2025-cid10_sim-not-cid10).

## 4. Age, sex and municipality are coded

| Column | Coded as | Use instead |
|---|---|---|
| `IDADE` | unit digit + amount: `472` = 72 years, `203` = 3 days, `999` = ignored | `idade_anos` (0 under one year, `NULL` when ignored: 0.12% in 2024) |
| `SEXO` | `1` male, `2` female, `0` ignored (0.03%) | `sexo_mf` (`'M'`, `'F'`, `NULL`) |
| `CODMUNRES`, `CODMUNOCOR` | 7 digits (with check digit) until 2005, 6 digits from 2006 | `mun_res`, `mun_ocor` (always 6) |
| `DTOBITO`, `DTNASC` | text `ddmmaaaa` | `data_obito`, `data_nasc` (`DATE`) |

```sql
-- Wrong: IDADE is not an age
SELECT AVG(IDADE::INT) FROM sim_do WHERE ano = 2024;
-- Right
SELECT AVG(idade_anos) FROM sim_do WHERE ano = 2024;
```

A municipality code ending in `0000` (`350000`) means "municipality unknown" in that
state (about 2,300 deaths a year).

For ages under one year, `IDADE` keeps the detail: `0xx` minutes, `1xx` hours, `2xx` days,
`3xx` months, `400` under one year with the unit unknown. See the
[infant mortality](examples.md#how-many-infants-die-and-when) recipe.

## 5. Cause codes have 3 or 4 characters

See pitfall 3. The same holds for `CAUSABAS_O`, `CB_PRE` and `CAUSAMAT`. The multiple-cause
columns (`LINHAA` … `LINHAII`) hold several codes each, each preceded by `*`, sometimes
padded with `X` (`*R54X`); `ATESTADO` (from 2014) has all of them in one string. Search
them with `LIKE '%I10%'` or `regexp_matches`.

## 6. Ill-defined causes vary by state and year

4.5% of 2024 deaths have an ill-defined underlying cause (ICD-10 chapter R, `R00`–`R99`),
from 7.7% of Amazonas residents to 0.2% in Espírito Santo. Comparisons of specific causes
between states or over time are biased where this share differs, so report it next to
cause-specific counts.

```sql
SELECT uf, ROUND(100.0 * AVG((LEFT(CAUSABAS, 1) = 'R')::INT), 1) AS pct_mal_definidas
FROM sim_do WHERE ano = 2024 GROUP BY 1 ORDER BY 2 DESC;
```

## 7. This table has no fetal deaths

Every row of `sim_do` is a non-fetal death (`TIPOBITO = '2'`). Stillbirths are published
in a separate national file (`DOFET`), not supported yet. Infant deaths (under one year)
*are* here, with the mother's and the birth's details (`PESO`, `SEMAGESTAC`, `IDADEMAE`, ...),
filled only for deaths under one year (`PESO` on 90% of them in 2024).

## 8. Counts are not rates

SIM has numerators only. To compare places or years you need the population (IBGE
estimates) or, for infant and maternal mortality, live births (SINASC). Neither is included
yet. Age-standardise before comparing places with different age structures.

## 9. Columns come and go

The columns changed in 2001, 2002, 2006, 2009, 2011, 2012, 2013, 2014 and 2019: 13 column
sets over 31 years, 100 columns in all. A column a year doesn't have reads as `NULL`. Check a
column's years on the [`sim_do`](do.md#columns) page before a trend, e.g. `ESC2010`
(schooling by level) starts in 2011 and `ATESTADO` in 2014. Race/colour (`RACACOR`) is
blank on 42% of 1996–2005 deaths in Acre, 1.3% in 2024.
