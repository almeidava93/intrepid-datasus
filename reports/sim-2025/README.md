# SIM 2025: what the mortality data can answer, and how far to trust it

A first look at the 2025 mortality files (SIM, *Declarações de Óbito*), fetched with this
project on 2026-12-16, with 2024 alongside for comparison. It has two parts: **data quality**,
which you should read before counting anything, and **example questions** the data answers.

Every number below comes from [`analysis.py`](analysis.py), which writes the figures in
[`figures/`](figures) and the result of every query in [`tables/`](tables). To reproduce:

```powershell
uv run datasus fetch -D sim -s all -f 2024 -t 2025
uv run --with matplotlib python reports/sim-2025/analysis.py
```

The data is the 27 state files of residence (`DO<UF>2025.dbc`, `sim_do` view): non-fetal deaths
of people living in Brazil, by state of residence. See [the SIM pitfalls](../../docs/databases/sim/data-notes.md)
for the general traps; this report covers what is specific to 2025.

## Summary

| | 2024 | 2025 |
|---|---:|---:|
| Deaths | 1,532,015 | 1,537,397 |
| Underlying cause ill-defined (R00-R99) | 4.5% | 4.3% |
| Other unspecific underlying causes (selection, see §3) | 6.2% | 6.2% |
| External-cause deaths of undetermined intent | 10.8% | 12.2% |
| Underlying cause coded with a code new in the 2019 ICD-10 update | 0.0% (28) | **1.6% (25,294)** |
| Cause codes not in the `cid10` lookup (SIGTAP) / `cid10_sim` | 35 / 0 | **23,861** / 0 |
| Median days from death to entry in SIM | 13 | 14 |

- **2025 is a complete, closed year.** All 27 states, deaths from 1 Jan to 31 Dec, no preliminary
  flag, and a monthly profile in line with 2024 (§1).
- **2025 uses a newer ICD-10.** Several causes now carry 4th characters that did not exist in 2024,
  and dengue moved from A90/A91 to A97. Code-level comparisons with earlier years break. Name causes
  with `cid10_sim`, not `cid10`, and compare on the first three characters (§2).
- **The hard checks pass; the soft fields are where data is missing.** No pregnancy causes in men, no
  birth after death, no sex-specific cancer in the wrong sex. But a third of records don't say
  whether the person received care or had an autopsy, and 37% of deaths of women aged 10-49 don't say
  whether they were pregnant (§4).
- **Cause quality varies 9-fold between states**, from 1.8% (ES) to 16.8% (RJ) of deaths with an
  ill-defined or unspecific underlying cause (§3).
- **Homicides fell 11% while deaths of undetermined intent rose 11%** (35,634 vs 39,946;
  19,174 vs 17,207). Part of the fall may be classification, not fewer killings. In RJ, CE, MG and
  SP, a fifth to a quarter of violent deaths have no known intent (§5).
- **Ages and times show human rounding:** 425 deaths recorded at 110 or older, and 13% of
  recorded times of death fall exactly on the hour (§6).

## Part 1: data quality

### 1. Is 2025 complete?

Yes, as far as the files can show. DATASUS lists 2025 as final (`datasus available -D sim` shows
only 2026 as preliminary). The 27 files hold 1,537,397 deaths, 0.4% more than 2024, all dated
2025-01-01 to 2025-12-31. No month has fewer than 111,000 deaths, and the last months are in line
with 2024; a year still being filled in would show them falling short.

![Deaths by month, 2024 and 2025](figures/01_deaths_by_month.png)

The two years differ in shape, not total. March-April 2024 had 20,000 more deaths than March-April
2025. Infectious diseases (chapter A, which includes dengue: 4,745 dengue deaths in March-May 2024)
account for 3,400 of them, and circulatory and respiratory causes for most of the rest. In May-July 2025,
respiratory deaths rose by 8,700, with 3,321 influenza deaths (J09-J11) against 1,057 in the same
months of 2024.

### 2. The ICD-10 changed in 2025

2025 deaths are coded with the 2019 WHO update of ICD-10. Some codes that had only 3 characters
in 2024 are split into new subcategories, and some diseases got new codes:

![ICD-10 update](figures/02_icd_update.png)

| Disease | 2024 code (deaths) | 2025 codes (deaths) |
|---|---|---|
| Atrial fibrillation | I48 (6,634) | I48.0-I48.4, I48.9 (5,835) |
| Cancer, unknown primary site | C80 (6,017) | C80 (1,371), C80.0 (1,109), C80.9 (3,597) |
| Infectious diarrhoea | A09 (5,432) | A09.0 (1,656), A09.9 (3,425) |
| Pressure ulcer | L89 (3,659) | L89.0-L89.3, L89.9 (3,101) + L89 (55) |
| Dengue | A90 (5,237), A91 (1,504) | A97.0-A97.9 (2,037) |
| Shock, hypovolaemic etc. | R57.0-R57.9 | + R57.2 septic shock (764), new |

What this means for analysis:

- **Never compare full codes across 2024/2025.** `CAUSABAS = 'I48'` finds 6,634 deaths in 2024 and
  none in 2025. `LEFT(CAUSABAS, 3) = 'I48'` works in both years.
- **Dengue is A97 from 2025.** A query on A90/A91 finds zero dengue deaths in 2025.
- **Name causes with `cid10_sim`, not `cid10`.** The SIGTAP `cid10` lookup predates the update:
  23,861 deaths (1.6%) in 2025 have an underlying cause that is not in it, against 35 in 2024, and a
  join on the full code silently drops their names. The `cid10_sim` lookup, built from DATASUS's own
  SIM tables, names every underlying cause of 2024 and 2025 (0 unmatched). It keeps discontinued
  codes, so one join covers both years, and its `atualizacao` column marks codes that are new
  (`nova`), renamed (`alterada`) or discontinued (`descontinuada`, with `substituida_por` naming the
  replacement, e.g. A90 → A97). The codes that `cid10` misses are in
  [`tables/cid10_unmatched_top.csv`](tables/cid10_unmatched_top.csv).
- **How much of 2025 the update touches:** 25,294 deaths (1.6%) have an underlying cause that is
  new in the update, and 49,414 (3.2%) one whose name changed (mostly A41.9, now "Sepse,
  Septicemia não especificada", with 20,882 deaths). In 2024, 9,686 deaths used codes the update discontinues; in 2025, 114 still do
  ([`tables/deaths_by_code_status.csv`](tables/deaths_by_code_status.csv)).

### 3. How specific is the underlying cause?

A death is only useful for cause analysis if its underlying cause says what killed the person.
Two groups say little:

- **ill-defined causes**, ICD-10 chapter R (R00-R99): 4.3% of deaths in 2025, 39,045 of them
  R99, "other ill-defined and unspecified causes";
- **unspecific or intermediate causes**: a short selection of codes that are often a step in the
  chain, not its start (cardiac arrest I46, heart failure I50, respiratory failure J96,
  unspecified sepsis A41.9, cancer of unknown site C76/C80/C97, unspecified accident X59,
  undetermined intent Y10-Y34): 6.2% more. This is a selection, not the full GBD list
  of "garbage codes", so treat it as a lower bound.

![Ill-defined and unspecific causes by state](figures/04_cause_quality_by_state.png)

Questions this raises:

- **Where you live changes what your death certificate says.** RJ (16.8%) and MG (14.4%) have
  8-9 times the share of ES (1.8%). Cause-specific comparisons between states are biased by this;
  redistributing ill-defined deaths (as GBD and the Ministry of Health's own analyses do) helps.
- **CE has few ill-defined deaths (2.2%) but many unspecific ones**: most of its excess is
  undetermined-intent violence (§5).
- **ES's 0.4% ill-defined is far below every other state.** That may be good investigation, or a
  coding practice that pushes deaths into other unspecific codes; worth checking before using ES as a
  benchmark.
- **Ill-defined causes are mostly a home-death problem:** 11.1% of deaths at home, 1.8% in hospital
  ([`tables/ill_defined_by_place_2025.csv`](tables/ill_defined_by_place_2025.csv)).

### 4. Which fields are filled?

Most fields only apply to some deaths: the kind of violence only to external causes, birth weight
only to infants. The chart counts each field on the deaths it applies to, as blank or coded
"ignored" (9).

![Unknown values by field](figures/03_unknown_values.png)

- **Core identity fields are nearly complete**: race/colour is missing on 1.3%, age on 0.1%
  (1,514), sex on 0.03% (494).
- **Schooling and occupation** are unknown for 10-13% of adults, and far more in some states:
  in ES, schooling is unknown for 41% of adults, and in PB occupation is blank for 39%
  ([`tables/state_profile_2025.csv`](tables/state_profile_2025.csv)). Socio-economic gradients
  computed from these fields need a sensitivity analysis.
- **Care and autopsy** (ASSISTMED, NECROPSIA) are unknown for a third of deaths.
- **Pregnancy status** of women aged 10-49 is unknown for 37%. That field is how maternal deaths with
  non-obstetric codes are found; maternal mortality from SIM alone is an undercount, which is why the
  Ministry investigates these deaths (53% of them carry an investigation date, `DTINVESTIG`).
- **Work accident** is unknown for 74% of external-cause deaths: SIM can't measure work-related deaths.
- **Infant fields** (birth weight, gestational age, mother's age) are unknown for 8-11% of infant
  deaths. Linking with SINASC (live births) fills them.

What the system's own checks already enforce (counts for 2025, see
[`tables/plausibility_checks.csv`](tables/plausibility_checks.csv)):

| Check | Deaths |
|---|---:|
| Pregnancy cause (chapter O) in a man | 0 |
| Pregnancy cause in a woman under 10 or over 59 | 0 |
| Cervix/uterus/ovary cancer in a man; prostate/testis cancer in a woman | 0 |
| Born after death | 0 |
| Certified before death | 92 |
| Perinatal cause (chapter P) at age 1 or older | 109 |
| Municipality of residence unknown (`XX0000`) | 1,975 |
| Possible duplicates (same 14 fields, incl. dates, place, causes) | 105 |

The hard rules hold. The problems are with fields left blank or vague, not with impossible values.

### 5. Violent deaths: whose intent is undetermined?

When the investigation can't say whether a violent death was an accident, suicide or homicide, it is
coded Y10-Y34 ("event of undetermined intent"). In 2025, 19,174 deaths (12.2% of external
causes) were coded this way, up from 17,207 (10.8%) in 2024, while homicides (X85-Y09) fell from
39,946 to 35,634.

![Undetermined intent by state](figures/05_undetermined_intent_by_state.png)

- In **RJ, CE, MG and SP**, 21-27% of violent deaths have no known intent; in PA and RS, about 1%.
  State homicide rankings from SIM mix real differences with differences in classification.
- **The homicide fall from 2024 to 2025 needs checking against this.** About half of it
  (4,312 fewer homicides) is matched by 1,967 more undetermined deaths. Studies of violence in
  Brazil often redistribute part of Y10-Y34 to homicide for this reason.
- The `CIRCOBITO` field (kind of violence), which some analyses use instead of the cause code, is
  unknown for 18% of external-cause deaths. Classify violence by `CAUSABAS`.

### 6. Human rounding: ages and times

![Deaths at 100 or older](figures/06_age_100_plus.png)

425 deaths in 2025 are recorded at 110 or older, up to 124: one for every 31 deaths at 100-109.
Reaching 110 is extremely rare even in countries with long-reliable birth records, so most of these
are likely age exaggeration, common in generations born before birth registration was reliable. The recorded birth date matches
the age in all but one of them, so the error is in the birth date itself, not a typo in `IDADE`.
Mortality rates at very old ages (95+) from SIM should be read with care.

![Minute of the recorded time of death](figures/07_minute_of_death.png)

13.5% of recorded times of death are on the hour and 9.7% on the half hour, against 1.7% each if
times were exact. Anything that uses the time of death (deaths by hour of day, time from injury to
death) inherits this rounding.

### 7. How quickly does a death reach the system?

`DTCADASTRO` is when the death certificate was entered; `DTRECEBIM` when the federal level received it.

![Registration delay by state](figures/08_registration_delay.png)

Nationally, half of 2025 deaths were entered within 14 days and 90% within 46 days; 4.8% took
more than 60 days. Reaching the federal database takes longer (median 30 days, 90th percentile
203 days). DF and PE take 2-3 times the national median to enter deaths. This matters for
preliminary data: a state with slow entry is undercounted in the `PRELIM` files for longer.

## Part 2: questions the data answers

These use only the cause, age, sex, race and place fields, which are the most complete (§4).
SIM gives counts; for rates, divide by population (IBGE) or live births (SINASC).

### What did people die of?

![Leading causes, 2025](figures/09_leading_causes.png)

Heart attack (I21, 92,261 deaths, 6.0%) leads, followed by pneumonia of unspecified organism (J18,
5.1%) and COPD (J44, 3.2%). R99, "other ill-defined causes", is the 5th "cause" of death in Brazil, with
39,045 deaths: a measure of data quality more than of disease. Several others in the top 15 are vague
too (E14 diabetes unspecified, I64 stroke not specified as haemorrhage or infarction), which is why
grouped causes (ICD chapters, GBD causes) are more robust than single codes.

### Who died?

![Deaths by age and sex](figures/10_age_sex.png)

Men die younger: men's deaths outnumber women's in every age group up to 75-79, by 3-4 times at
15-29, where violence and traffic dominate. From 80, women's deaths outnumber men's because more
women live that long.

### Who dies of violence?

![Race/colour by kind of death](figures/11_violence_by_race.png)

Brown (*parda*) and Black people are 47% of all deaths but 77% of homicide victims
(23,902 + 3,467 of 35,634). Race/colour is blank on only 1.3% of deaths, so this gap is not a
data artefact. Turning it into rates needs population by race (IBGE census/PNAD), and the share of
homicides with undetermined intent (§5) should be checked by race too.

### Where do people die?

![Place of death by age](figures/12_place_of_death.png)

66% of deaths happen in hospital and 20% at home; home deaths rise with age (24% at 80+). Among
15-39-year-olds, 21% die on a public road, the signature of violence and traffic. Because ill-defined
causes are concentrated in home deaths (§3), any trend in where people die also moves cause
statistics.

### More questions the 2025 data can answer

- **Infant deaths**: 29,950 in 2025 (15,018 in the first week, 5,395 at 7-27 days, 9,537 at
  28 days-1 year), against 30,020 in 2024. With SINASC live births this gives the infant mortality rate.
- **Maternal deaths**: 1,267 deaths of women with an obstetric underlying cause (O00-O95, O98-O99)
  in 2025 (1,326 in 2024), plus 252 late maternal deaths (O96-O97). Official figures add the deaths
  found by investigation, so these counts are a floor.
- **Influenza in 2025**: 3,321 deaths in May-July (J09-J11), three times 2024 (§1).
- **Dengue**: 2,037 deaths in 2025 (A97) against 6,741 in 2024 (A90/A91).
- **Who certifies deaths**: 34% of 2025 certificates are signed by the attending doctor, 11% by an
  IML (forensic institute) and 7% by an SVO (death verification service)
  ([`tables/certifier_and_place_2025.csv`](tables/certifier_and_place_2025.csv)). Comparing cause
  quality by certifier says where training would pay off.

## Method notes

- Counts are by **state of residence** and **year of death**, from the final 2024 and 2025 files.
  2026 (preliminary) is not used.
- ICD-10 ranges are compared on the first three characters of the code (`LEFT(CAUSABAS, 3)`), so
  3- and 4-character codes, and old and new codes of the same category, are counted together.
- Ages come from the `idade_anos` column, which decodes `IDADE` (unit + quantity).
- Cause names come from the `cid10_sim` lookup (ICD-10 with the 2019 update, from DATASUS's SIM tables).
- "Unknown" in §4 means blank or coded 9 ("ignored").
- "Possible duplicates" are records identical on state, dates and time of death and of birth, sex,
  race, municipalities, place, facility, underlying cause and lines a-b of the certificate. They may
  still be different people; the public files have no certificate number to check.
- Figures follow the colour order of the project's charting palette; orange marks the point of
  each chart (e.g. the ill-defined causes, the round minutes).
