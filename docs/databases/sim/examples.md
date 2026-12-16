# SQL cookbook

Queries that answer questions about mortality in Brazil. Every query runs as written on
**SIM 2019–2024, every state**, plus SIGTAP for cause names:

```bash
uv run datasus fetch -D sim -f 2019 -t 2024     # ~760 MB download, ~380 MB on disk
uv run datasus sigtap fetch
```

Numbers in the text are what they returned. Read the [Pitfalls](data-notes.md) first: the
file's state is the state of residence, ICD-10 ranges need `LEFT(CAUSABAS, 3)`, and
these are counts, not rates.

## Trends

### How many people died each year, and how many of COVID-19?

```sql
SELECT ano, COUNT(*) AS obitos,
       COUNT(*) FILTER (WHERE CAUSABAS IN ('B342', 'U071', 'U072')) AS covid19
FROM sim_do WHERE ano BETWEEN 2019 AND 2024
GROUP BY ano ORDER BY ano;
```

Deaths rose from 1.35 million in 2019 to **1.83 million in 2021** (+36%), when COVID-19
was the underlying cause of 424,461. In 2024 there were 1.53 million, still 13% above 2019.
Before 2021 some COVID-19 deaths were coded `B342` (coronavirus infection, unspecified);
include it.

### Who died of COVID-19 in each wave?

```sql
SELECT CASE WHEN idade_anos < 40 THEN '0-39' WHEN idade_anos < 60 THEN '40-59'
            WHEN idade_anos < 80 THEN '60-79' ELSE '80+' END AS faixa,
       COUNT(*) FILTER (WHERE ano = 2020) AS covid_2020, COUNT(*) FILTER (WHERE ano = 2021) AS covid_2021
FROM sim_do
WHERE ano IN (2020, 2021) AND CAUSABAS IN ('B342', 'U071', 'U072') AND idade_anos IS NOT NULL
GROUP BY 1 ORDER BY 1;
```

COVID-19 deaths under 40 more than tripled from 2020 to 2021 (8,806 to 28,101), and those
aged 40–59 tripled (40,142 to 122,806), while deaths at 80 and over rose by a third: the
2021 wave, before most younger adults were vaccinated, killed a much younger population.

## Causes of death

### What do people die of?

```sql
SELECT LEFT(d.CAUSABAS, 3) AS cid, c.nome, COUNT(*) AS obitos,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
FROM sim_do d LEFT JOIN cid10_sim c ON c.codigo = LEFT(d.CAUSABAS, 3)
WHERE d.ano = 2024
GROUP BY ALL ORDER BY obitos DESC LIMIT 10;
```

Heart attack (`I21`, 94,248 deaths, 6.2%) leads, followed by pneumonia (`J18`), COPD
(`J44`), diabetes (`E14`) and ill-defined causes (`R99`).

### ... by ICD-10 chapter?

```sql
SELECT CASE
         WHEN LEFT(CAUSABAS, 1) IN ('A', 'B') THEN 'A00-B99 Infectious and parasitic'
         WHEN LEFT(CAUSABAS, 1) = 'C' OR LEFT(CAUSABAS, 3) <= 'D48' AND LEFT(CAUSABAS, 1) = 'D' THEN 'C00-D48 Neoplasms'
         WHEN LEFT(CAUSABAS, 1) = 'E' THEN 'E00-E90 Endocrine and metabolic'
         WHEN LEFT(CAUSABAS, 1) = 'F' THEN 'F00-F99 Mental and behavioural'
         WHEN LEFT(CAUSABAS, 1) = 'G' THEN 'G00-G99 Nervous system'
         WHEN LEFT(CAUSABAS, 1) = 'I' THEN 'I00-I99 Circulatory'
         WHEN LEFT(CAUSABAS, 1) = 'J' THEN 'J00-J99 Respiratory'
         WHEN LEFT(CAUSABAS, 1) = 'K' THEN 'K00-K93 Digestive'
         WHEN LEFT(CAUSABAS, 1) = 'N' THEN 'N00-N99 Genitourinary'
         WHEN LEFT(CAUSABAS, 1) = 'R' THEN 'R00-R99 Ill-defined'
         WHEN LEFT(CAUSABAS, 1) IN ('V', 'W', 'X', 'Y') THEN 'V01-Y98 External causes'
         ELSE 'Other' END AS capitulo,
       COUNT(*) AS obitos, ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
FROM sim_do WHERE ano = 2024
GROUP BY 1 ORDER BY 2 DESC;
```

Circulatory diseases cause 26.0% of deaths, cancers 17.3%, respiratory diseases 12.7% and
external causes (violence and accidents) 10.4%.

### Which cancers kill most, by sex?

```sql
SELECT LEFT(d.CAUSABAS, 3) AS cid, c.nome,
       COUNT(*) FILTER (WHERE sexo_mf = 'M') AS homens, COUNT(*) FILTER (WHERE sexo_mf = 'F') AS mulheres
FROM sim_do d LEFT JOIN cid10_sim c ON c.codigo = LEFT(d.CAUSABAS, 3)
WHERE d.ano = 2024 AND LEFT(d.CAUSABAS, 1) = 'C'
GROUP BY ALL ORDER BY homens + mulheres DESC LIMIT 8;
```

Lung cancer (`C34`) leads for both sexes together (32,463); breast cancer (`C50`, 20,849
women) and prostate cancer (`C61`, 17,826 men) lead for each sex.

### How often is a disease mentioned, not just the underlying cause?

```sql
SELECT COUNT(*) FILTER (WHERE LEFT(CAUSABAS, 3) BETWEEN 'E10' AND 'E14') AS diabetes_causa_basica,
       COUNT(*) FILTER (WHERE regexp_matches(ATESTADO, 'E1[0-4]')) AS diabetes_mencionado
FROM sim_do WHERE ano = 2024;
```

Diabetes was the underlying cause of 71,995 deaths in 2024 but is written on **186,366**
certificates (2.6 times as many): counting only underlying causes understates conditions
that contribute to death through others, such as heart attacks and kidney failure.
`ATESTADO` exists from 2014; before that, search `LINHAA` to `LINHAII`.

## Violence

### Homicide, suicide and traffic: who dies?

```sql
SELECT CASE WHEN LEFT(CAUSABAS, 3) BETWEEN 'X85' AND 'Y09' OR LEFT(CAUSABAS, 3) = 'Y35' THEN 'homicide'
            WHEN LEFT(CAUSABAS, 3) BETWEEN 'X60' AND 'X84' THEN 'suicide'
            WHEN LEFT(CAUSABAS, 3) BETWEEN 'V01' AND 'V89' THEN 'transport'
            WHEN LEFT(CAUSABAS, 3) BETWEEN 'W00' AND 'W19' THEN 'falls'
            WHEN LEFT(CAUSABAS, 3) BETWEEN 'Y10' AND 'Y34' THEN 'undetermined intent'
            ELSE 'other external' END AS tipo,
       COUNT(*) AS obitos,
       ROUND(100.0 * COUNT(*) FILTER (WHERE sexo_mf = 'M') / COUNT(*), 1) AS pct_homens,
       MEDIAN(idade_anos) AS idade_mediana
FROM sim_do WHERE ano = 2024 AND LEFT(CAUSABAS, 1) IN ('V', 'W', 'X', 'Y')
GROUP BY 1 ORDER BY 2 DESC;
```

42,590 homicides in 2024 (including `Y35`, legal intervention): 91% men, median age 30.
Transport accidents killed 37,150 and suicide 16,751. Falls kill the old (median age 78).
17,207 violent deaths had **undetermined intent** (`Y10`–`Y34`): many are probably
homicides or suicides, so trends in either are sensitive to how well a state investigates.

### Homicide victims by race/colour

```sql
SELECT CASE RACACOR WHEN '1' THEN 'white' WHEN '2' THEN 'black' WHEN '3' THEN 'yellow'
                    WHEN '4' THEN 'brown' WHEN '5' THEN 'indigenous' ELSE 'not informed' END AS raca_cor,
       COUNT(*) AS homicidios, ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct,
       MEDIAN(idade_anos) AS idade_mediana
FROM sim_do
WHERE ano = 2024 AND (LEFT(CAUSABAS, 3) BETWEEN 'X85' AND 'Y09' OR LEFT(CAUSABAS, 3) = 'Y35')
GROUP BY 1 ORDER BY 2 DESC;
```

Black and brown Brazilians (*negros*, `2` + `4`) were 77.0% of homicide victims in 2024,
about 56% of the population at the 2022 census. Turning this into rates needs population
by race/colour, which is not included.

### Suicide over time

```sql
SELECT ano, COUNT(*) AS suicidios,
       COUNT(*) FILTER (WHERE idade_anos BETWEEN 10 AND 19) AS de_10_a_19_anos
FROM sim_do WHERE ano BETWEEN 2019 AND 2024 AND LEFT(CAUSABAS, 3) BETWEEN 'X60' AND 'X84'
GROUP BY 1 ORDER BY 1;
```

Suicides rose from 13,520 in 2019 to 17,002 in 2023 (+26%), then fell slightly to 16,751.
`CAUSABAS BETWEEN 'X60' AND 'X84'`, without `LEFT`, would miss 307 of them in 2024 (see
[Pitfalls](data-notes.md#3-compare-icd-10-ranges-on-the-first-three-characters)).

## Children and mothers

### How many infants die, and when?

```sql
SELECT ano,
       COUNT(*) AS menores_1_ano,
       COUNT(*) FILTER (WHERE LEFT(IDADE, 1) IN ('0', '1') OR IDADE BETWEEN '201' AND '206') AS neonatal_precoce,
       COUNT(*) FILTER (WHERE IDADE BETWEEN '207' AND '227') AS neonatal_tardio,
       COUNT(*) FILTER (WHERE IDADE >= '228' AND IDADE < '4') AS pos_neonatal,
       ROUND(100.0 * AVG((PESO < 2500)::INT), 1) AS pct_baixo_peso
FROM sim_do WHERE ano BETWEEN 2019 AND 2024 AND idade_anos = 0
GROUP BY 1 ORDER BY 1;
```

Infant deaths fell from 35,293 in 2019 to 30,020 in 2024. Half die in the first week
(early neonatal: 14,685 in 2024), a sixth between 7 and 27 days, a third after 28 days;
the rest (`IDADE = '400'`) have no unit. Among those with a birth weight, 68% weighed under
2,500 g. The infant mortality **rate** needs live births from SINASC (not included yet).

### What do infants die of?

```sql
SELECT LEFT(d.CAUSABAS, 3) AS cid, c.nome, COUNT(*) AS obitos
FROM sim_do d LEFT JOIN cid10_sim c ON c.codigo = LEFT(d.CAUSABAS, 3)
WHERE d.ano = 2024 AND d.idade_anos = 0
GROUP BY ALL ORDER BY obitos DESC LIMIT 8;
```

Neonatal sepsis (`P36`, 2,160) heads the list, followed by maternal conditions affecting the
newborn (`P00`, `P01`, `P02`), respiratory distress (`P22`) and congenital heart
malformations (`Q24`): mostly conditions of the perinatal period, many preventable with
better prenatal and delivery care.

### Maternal deaths

```sql
SELECT ano,
       COUNT(*) FILTER (WHERE LEFT(CAUSABAS, 1) = 'O' AND LEFT(CAUSABAS, 3) NOT IN ('O96', 'O97')) AS maternas,
       COUNT(*) FILTER (WHERE LEFT(CAUSABAS, 3) IN ('O96', 'O97')) AS tardias_ou_sequelas
FROM sim_do WHERE ano BETWEEN 2019 AND 2024 AND sexo_mf = 'F'
GROUP BY 1 ORDER BY 1;
```

Maternal deaths nearly doubled in 2021 (1,561 in 2019, **3,029** in 2021, mostly COVID-19
in pregnant women, coded in chapter O) and fell back to 1,326 in 2024. `O96`/`O97` (late
maternal deaths and sequelae) are left out of the maternal mortality ratio. The official
definition also counts a few causes outside chapter O (obstetric tetanus `A34`, puerperal
mental disorders `F53`, ...); this query is a close approximation.

## Where people die

### Hospital or home?

```sql
SELECT ano,
       ROUND(100.0 * AVG((LOCOCOR = '1')::INT), 1) AS hospital,
       ROUND(100.0 * AVG((LOCOCOR = '2')::INT), 1) AS outro_estab,
       ROUND(100.0 * AVG((LOCOCOR = '3')::INT), 1) AS domicilio,
       ROUND(100.0 * AVG((LOCOCOR = '4')::INT), 1) AS via_publica
FROM sim_do WHERE ano BETWEEN 2019 AND 2024
GROUP BY 1 ORDER BY 1;
```

Two thirds of deaths happen in hospital (66.1% in 2024) and one in five at home (19.9%).
The hospital share peaked in 2021 (69.1%), the year of COVID-19 hospital deaths.

### How far do people travel to die in hospital?

```sql
SELECT u.nome AS estado, COUNT(*) AS obitos_hospital,
       ROUND(100.0 * AVG((d.mun_ocor <> d.mun_res)::INT), 1) AS pct_fora_do_municipio
FROM sim_do d JOIN ufs u ON u.uf = d.uf
WHERE d.ano = 2024 AND d.LOCOCOR = '1'
GROUP BY 1 ORDER BY 3 DESC;
```

In Espírito Santo and Pernambuco more than half of hospital deaths (57.3%, 55.5%) are
outside the municipality of residence: hospitals are concentrated in a few cities. In the
Federal District (one municipality) it is 2.0%, in Amazonas 16.3%: distances there are
too large to travel.

## Data quality

### Where are causes of death ill-defined?

```sql
SELECT uf, ROUND(100.0 * AVG((LEFT(CAUSABAS, 1) = 'R')::INT), 1) AS pct_mal_definidas
FROM sim_do WHERE ano = 2024 GROUP BY 1 ORDER BY 2 DESC;
```

From 7.7% of deaths in Amazonas and 7.4% in Rio de Janeiro to 0.2% in Espírito Santo.
Report this next to any comparison of specific causes between states.

## More recipes

| Recipe | Page |
|---|---|
| Deaths by facility of occurrence (CNES) | [Joins](joins.md#sim-and-sia) |
| Deaths by region of residence | [Joins](joins.md#join-map) |
| Investigated deaths and changed causes | [`sim_do`](do.md#examples) |
| Age at death, residents of one municipality | [`sim_do`](do.md#examples) |
