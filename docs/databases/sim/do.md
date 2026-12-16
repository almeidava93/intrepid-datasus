# sim_do — death certificates, 1996 onward

**Source:** `DO<UF><YYYY>.dbc` in `/dissemin/publicos/SIM/CID10/DORES` (closed years) and
`/dissemin/publicos/SIM/PRELIM/DORES` (the current year, preliminary).
**Coverage:** 1996–2025 final and 2026 preliminary; all 27 states every year.
**Fetch:** `uv run datasus fetch -D sim -s AC -f 2024`.

One row is **one death** (non-fetal) of a resident of the file's state, in the year of the
file. It has who died (age, sex, race/colour, schooling, occupation, municipality of
residence), when and where (date, time, place, municipality, facility), the causes written
on the certificate and the underlying cause selected from them, and, for infants and women
of childbearing age, the pregnancy and birth.

!!! warning "How to count"
    `COUNT(*)` counts deaths. Group by `uf` / `mun_res` for residence, `mun_ocor` for
    occurrence; by `LEFT(CAUSABAS, 3)` for causes. See [Pitfalls](data-notes.md).

## Rows and size

| Year | Deaths | Download (all states) | Parquet |
|---|---|---|---|
| 1996 | 908,883 | | |
| 2019 | 1,349,801 | | 54.6 MB |
| 2021 | 1,832,649 | | 72.8 MB |
| 2024 | 1,532,015 | 130 MB | 65.6 MB |
| 2026 (preliminary, December) | 912,010 | | |

Row counts of every state-year match the national file `DOBR<YYYY>.dbc` exactly, which is
why that file is not read: it would count every death twice. A whole history, 1996–2025, is
about 2.5 GB of `.dbc` and 1.3 GB as Parquet.

## sim_do vs sim_do_raw

`sim_do_raw` has every column as text, exactly as DATASUS publishes it. `sim_do` has the
same columns, with these cast to `BIGINT` (malformed values become `NULL`): `IDADEMAE`,
`PESO`, `SEMAGESTAC`, `QTDFILVIVO`, `QTDFILMORT`, `DIFDATA`, `NUDIASOBCO`, `NUDIASOBIN`,
`NUDIASINF`. In several of them `9`/`99` means "ignored": filter it out before averaging.

`sim_do` also adds derived columns:

| Column | Type | Meaning |
|---|---|---|
| `idade_anos` | `INTEGER` | age in completed years from IDADE (0 under 1 year; NULL when ignored). |
| `sexo_mf` | `VARCHAR` | 'M' or 'F' from SEXO; NULL when ignored. |
| `data_obito` | `DATE` | DTOBITO as a DATE. |
| `data_nasc` | `DATE` | DTNASC as a DATE (NULL when blank or invalid). |
| `mun_res` | `VARCHAR` | municipality of residence, always 6 digits (IBGE without check digit). |
| `mun_ocor` | `VARCHAR` | municipality of occurrence, always 6 digits. |

## Columns

100 columns over 31 years, in 13 column sets (the form changed in 2001, 2002, 2006, 2009,
2011, 2012, 2013, 2014 and 2019). A year without a column reads it as `NULL`. *Filled 2024*
is the share of 2024 rows, every state, where the column is not blank. Descriptions follow
the official layouts (see [Joins](joins.md#sources)); codes were checked on the files.

### Partition

| Column | Filled 2024 | Description |
|---|---|---|
| `ano` | 100% | Year of the file (`INTEGER`) = year of death. |
| `uf` | 100% | State of the file = state of **residence** of the deceased. |
| `_ARQUIVO_ORIGEM` | 100% | Original DATASUS file (`DOSP2024.dbc`). |

### Record

| Column | Filled 2024 | Description |
|---|---|---|
| `CONTADOR` | 100% | Row counter within the file. Named 'contador' in 1996-2010 files; the view shows whichever case it read first (DuckDB names are case-insensitive, so both spellings work in SQL). |
| `ORIGEM` | 100% | Origin of the record: 1 = Oracle (federal database), 2 = state database via FTP, 3 = SEADE (São Paulo), 9 = ignored. From 2009. |
| `TIPOBITO` | 100% | Type of death: 1 = fetal, 2 = non-fetal. Always 2 in these files: fetal deaths are published apart (DOFET), not in this table. |
| `NUMERODN` | 0% | Number of the birth certificate (Declaração de Nascido Vivo) of a dead child, to link with SINASC. Only in some states, 2006-2010. |

### When

| Column | Filled 2024 | Description |
|---|---|---|
| `DTOBITO` | 100% | Date of death. Text ddmmaaaa (e.g. '05032022'); use strptime(col, '%d%m%Y'). Its year is always the file's year (ano). |
| `HORAOBITO` | 96.5% | Time of death, HHMM (24 h). From 2006. |
| `DTNASC` | 99.8% | Date of birth of the deceased. Text ddmmaaaa (e.g. '05032022'); use strptime(col, '%d%m%Y'). Often blank or invalid for adults (~0.3%). |
| `IDADE` | 100% | Age, 3 characters: unit digit + quantity. Unit 0 = minutes (000 = ignored in old files), 1 = hours (01-23), 2 = days (01-29), 3 = months (01-11), 4 = years (00-99; 400 = under 1 year, unit unknown), 5 = 100 + years (500-5xx), 9 = ignored (999). Use the derived column idade_anos. |

### Who

| Column | Filled 2024 | Description |
|---|---|---|
| `SEXO` | 100% | Sex: 1 = male, 2 = female, 0 = ignored (seen; the 2025 layout also lists M/F/I, never seen). Use the derived column sexo_mf. |
| `RACACOR` | 98.7% | Race/colour: 1 = white, 2 = black, 3 = yellow (Asian), 4 = brown (parda), 5 = indigenous; blank = not informed. |
| `ESTCIV` | 95.8% | Marital status: 1 = single, 2 = married, 3 = widowed, 4 = legally separated/divorced, 5 = stable union (consensual union in old forms), 9 = ignored. |
| `ESC` | 94.4% | Schooling of the deceased, years of schooling completed: 1 = none, 2 = 1-3 years, 3 = 4-7, 4 = 8-11, 5 = 12 or more, 9 = ignored. The form's question until 2010; still filled (derived) later. |
| `ESC2010` | 93.6% | Schooling of the deceased, level of the last school grade completed (2010 form): 0 = no schooling, 1 = primary I (1st-4th grade), 2 = primary II (5th-8th), 3 = secondary, 4 = incomplete higher, 5 = complete higher, 9 = ignored. From 2011. |
| `SERIESCFAL` | 29.1% | Last school grade (1-8) completed by the deceased, when ESC2010 is 1, 2 or 3. From 2012. |
| `ESCFALAGR1` | 93.6% | Schooling of the deceased, aggregated schooling (2010 form): 00 = none, 01 = primary I incomplete, 02 = primary I complete, 03 = primary II incomplete, 04 = primary II complete, 05 = secondary incomplete, 06 = secondary complete, 07 = higher incomplete, 08 = higher complete, 09 = ignored, 10-12 = incomplete or unspecified primary I, primary II, secondary. From 2012 (missing in 2013). |
| `OCUP` | 86.8% | Usual occupation of the deceased: CBO-2002 code (6 digits) from 2006; CBO-94 (5 digits) before. Joins ocupacoes.codigo from 2006. Filled for ages 5 and over. |
| `NATURAL` | 95.9% | Place of birth: country code, or 8 + the IBGE state code for Brazilians (e.g. '835' = born in SP). |
| `CODMUNNATU` | 94.7% | Municipality of birth of the deceased (IBGE, 6 digits). From 2014. |

### Where they lived

| Column | Filled 2024 | Description |
|---|---|---|
| `CODMUNRES` | 100% | Municipality of RESIDENCE (IBGE): 7 digits, with check digit, until 2005; 6 digits from 2006. Use the derived column mun_res (always 6). First 2 digits = the file's state. |
| `CODBAIRES` | 0% | Neighbourhood (bairro) of residence, local code. Until 2010. |

### Where they died

| Column | Filled 2024 | Description |
|---|---|---|
| `LOCOCOR` | 100% | Place of death: 1 = hospital, 2 = other health facility, 3 = home, 4 = public road, 5 = other, 6 = indigenous village (from 2021), 9 = ignored. |
| `CODESTAB` | 73.4% | Health facility where the death occurred (CNES, 7 digits), when LOCOCOR is 1 or 2. From 2001. |
| `ESTABDESCR` | 0% | Description of the facility, free text. From 2014; mostly blank. |
| `CODMUNOCOR` | 100% | Municipality where the death OCCURRED (IBGE): 7 digits until 2005, 6 from 2006 (derived: mun_ocor). Can be in another state than the file's. |
| `CODBAIOCOR` | 0% | Neighbourhood (bairro) of occurrence, local code. 2006-2010. |

### Mother (deaths under 1 year, and fetal deaths)

| Column | Filled 2024 | Description |
|---|---|---|
| `IDADEMAE` | 1.8% | Age of the mother in years (number in sim_do). Filled for deaths under 1 year. |
| `ESCMAE` | 1.8% | Schooling of the mother, years of schooling completed: 1 = none, 2 = 1-3 years, 3 = 4-7, 4 = 8-11, 5 = 12 or more, 9 = ignored. The form's question until 2010; still filled (derived) later. |
| `ESCMAE2010` | 1.8% | Schooling of the mother, level of the last school grade completed (2010 form): 0 = no schooling, 1 = primary I (1st-4th grade), 2 = primary II (5th-8th), 3 = secondary, 4 = incomplete higher, 5 = complete higher, 9 = ignored. From 2011. |
| `SERIESCMAE` | 0.8% | Last school grade (1-8) completed by the mother, when ESCMAE2010 is 1, 2 or 3. From 2012. |
| `ESCMAEAGR1` | 1.8% | Schooling of the mother, aggregated schooling (2010 form): 00 = none, 01 = primary I incomplete, 02 = primary I complete, 03 = primary II incomplete, 04 = primary II complete, 05 = secondary incomplete, 06 = secondary complete, 07 = higher incomplete, 08 = higher complete, 09 = ignored, 10-12 = incomplete or unspecified primary I, primary II, secondary. From 2012 (missing in 2013). |
| `OCUPMAE` | 1.6% | Usual occupation of the mother (CBO-2002 from 2006, CBO-94 before). |
| `QTDFILVIVO` | 1.8% | Number of live-born children the mother had (number in sim_do; 99 = ignored). |
| `QTDFILMORT` | 1.7% | Number of fetal losses/abortions the mother had, not counting this one (number; 99 = ignored). |

### Pregnancy and birth (deaths under 1 year)

| Column | Filled 2024 | Description |
|---|---|---|
| `GRAVIDEZ` | 1.8% | Type of pregnancy: 1 = single, 2 = twin, 3 = triplet or more, 9 = ignored. |
| `SEMAGESTAC` | 1.8% | Weeks of gestation, 2 digits (number in sim_do; 99 = ignored). From 2012. |
| `GESTACAO` | 1.8% | Weeks of gestation in bands (old form, still filled): 1 = under 22, 2 = 22-27, 3 = 28-31, 4 = 32-36, 5 = 37-41, 6 = 42 or more, 9 = ignored. |
| `PARTO` | 1.8% | Type of delivery: 1 = vaginal, 2 = caesarean, 9 = ignored. |
| `OBITOPARTO` | 1.8% | Death in relation to delivery: 1 = before, 2 = during, 3 = after, 9 = ignored. |
| `MORTEPARTO` | 1.9% | Death in relation to delivery, after investigation: 1 = before, 2 = during, 3 = after, 9 = ignored. From 2009. |
| `PESO` | 1.8% | Birth weight in grams (number in sim_do). Only for deaths under 1 year (filled on 90% of them in 2024). |

### Women of childbearing age (maternal deaths)

| Column | Filled 2024 | Description |
|---|---|---|
| `TPMORTEOCO` | 5.9% | When the death of a woman of childbearing age occurred: 1 = in pregnancy, 2 = in childbirth, 3 = in abortion, 4 = up to 42 days after the end of pregnancy, 5 = 43 days to 1 year after, 8 = not in these periods, 9 = ignored. From 2012. |
| `OBITOGRAV` | 6% | Death during pregnancy (1 = yes, 2 = no, 9 = ignored; blank = not filled). Old form; see TPMORTEOCO. |
| `OBITOPUERP` | 6% | Death in the puerperium: 1 = yes, up to 42 days after delivery; 2 = yes, 43 days to 1 year; 3 = no; 9 = ignored. |
| `TPOBITOCOR` | 4.2% | Moment of a woman's death, after investigation: 1 = in pregnancy, 2 = in abortion, 3 = after abortion, 4 = in childbirth or up to 1 hour after, 5 = puerperium up to 42 days, 6 = 43 days to 1 year after delivery, 7 = not identified, 8 = more than 1 year after, 9 = none of these; blank = not investigated. From 2009. |

### Care

| Column | Filled 2024 | Description |
|---|---|---|
| `ASSISTMED` | 69.6% | Received medical care during the illness that caused death (1 = yes, 2 = no, 9 = ignored; blank = not filled). |
| `EXAME` | 0.4% | Complementary exams were done (1 = yes, 2 = no, 9 = ignored; blank = not filled). Old form. |
| `CIRURGIA` | 0.4% | Surgery was done (1 = yes, 2 = no, 9 = ignored; blank = not filled). Old form. |
| `NECROPSIA` | 71.5% | Autopsy was done (1 = yes, 2 = no, 9 = ignored; blank = not filled). |

### Causes of death

| Column | Filled 2024 | Description |
|---|---|---|
| `LINHAA` | 96.9% | Part I, line a of the certificate: the immediate cause, as ICD-10 codes each preceded by '*' (e.g. '*I219'; codes may be padded with X: '*R54X'). |
| `LINHAB` | 76.8% | Part I, line b: cause leading to line a ('*'-separated ICD-10 codes). |
| `LINHAC` | 47.7% | Part I, line c: cause leading to line b ('*'-separated ICD-10 codes). |
| `LINHAD` | 20.2% | Part I, line d: cause leading to line c ('*'-separated ICD-10 codes). |
| `LINHAII` | 43.4% | Part II: other significant conditions contributing to death ('*'-separated ICD-10 codes, e.g. '*K573*I709'). |
| `CAUSABAS` | 100% | UNDERLYING CAUSE of death (ICD-10, no dot): the cause official statistics count. 3 characters when the category has no subcategory used ('I10', 'R99': ~14% of rows), else 4 ('I219'). Joins cid10_sim.codigo (every row of 2024 and 2025); SIGTAP's cid10 misses 1.6% of 2025 rows, coded with the ICD-10 2019 update (I489, A979). |
| `CAUSABAS_O` | 99.9% | Underlying cause originally selected, before investigation or re-selection. From 2006. |
| `CB_PRE` | 0% | Underlying cause selected by the automatic selector before re-selection. From 2006 (not 2011-2013); empty in recent years (2024: 0%). |
| `ATESTADO` | 100% | Every cause on the certificate as typed by the coder: lines separated by '/', Part II after '*' (e.g. 'I219/I709 I251/I10/I119*R54'). From 2014. |
| `CAUSAMAT` | 0% | ICD-10 of the external cause associated with a maternal cause. From 2011; empty in 2024. |
| `ALTCAUSA` | 1.8% | The underlying cause was changed after investigation: 1 = yes, 2 = no. From 2014. |
| `CIRCOBITO` | 10.4% | Kind of violent death: 1 = accident, 2 = suicide, 3 = homicide, 4 = other, 9 = ignored; blank for natural deaths. Prefer CAUSABAS (V01-Y98) to classify external causes. |
| `ACIDTRAB` | 3.7% | The event was a work accident (1 = yes, 2 = no, 9 = ignored; blank = not filled). |
| `FONTE` | 8.4% | Source of the information on a violent death: 1 = police report, 2 = hospital, 3 = family, 4 = other, 9 = ignored. |

### Certificate and certifier

| Column | Filled 2024 | Description |
|---|---|---|
| `ATESTANTE` | 93.4% | Certifying doctor: 1 = attending doctor, 2 = substitute, 3 = IML (forensic institute), 4 = SVO (death verification service), 5 = other. From 2001. |
| `COMUNSVOIM` | 17.9% | Municipality of the SVO or IML that certified the death (IBGE). From 2011. |
| `DTATESTADO` | 99.7% | Date the certificate was signed. Text ddmmaaaa (e.g. '05032022'); use strptime(col, '%d%m%Y'). |
| `TPASSINA` | 0% | Type of signature (undocumented). 2006-2008. |
| `CRM` | 0% | Certifying doctor's council registration. 2014-2018. |

### Registry office

| Column | Filled 2024 | Description |
|---|---|---|
| `CODMUNCART` | 0% | Municipality of the registry office (cartório). 2012-2013. |
| `CODCART` | 0% | Registry office code. 2012-2013. |
| `NUMREGCART` | 0% | Registration number at the registry office. 2012-2013. |
| `DTREGCART` | 0% | Registration date at the registry office. Text ddmmaaaa (e.g. '05032022'); use strptime(col, '%d%m%Y'). 2012-2013. |

### Investigation (mainly maternal, infant and ill-defined deaths)

| Column | Filled 2024 | Description |
|---|---|---|
| `TPPOS` | 65.6% | The death was investigated: S = yes, N = no (seen; old layout: 1/2). Blank in many rows. |
| `DTINVESTIG` | 16.7% | Date of the investigation. Text ddmmaaaa (e.g. '05032022'); use strptime(col, '%d%m%Y'). |
| `FONTEINV` | 16.9% | Source of the investigation: 1 = maternal/infant death committee, 2 = home visit / family interview, 3 = health facility / medical record, 4 = linkage with other databases, 5 = SVO, 6 = IML, 7 = other, 8 = multiple sources, 9 = ignored. |
| `FONTES` | 1.8% | Sources used in the investigation, one character each (interview, outpatient record, hospital record, SVO, IML, professional): S = used, X = not used. From 2014. |
| `FONTESINF` | 0% | Sources of the investigation summary, same coding as FONTES. From 2014. |
| `TPRESGINFO` | 0.2% | The investigation: 01 = added or corrected nothing, 02 = recovered new information, 03 = corrected a cause originally informed. From 2014. |
| `TPNIVELINV` | 4.2% | Level that investigated: E = state, R = regional, M = municipal. From 2014. |
| `DTCADINV` | 4.2% | Date the investigation was entered. Text ddmmaaaa (e.g. '05032022'); use strptime(col, '%d%m%Y'). From 2009. |
| `DTCONINV` | 4.1% | Date the investigation was concluded. Text ddmmaaaa (e.g. '05032022'); use strptime(col, '%d%m%Y'). From 2012. |
| `DTCADINF` | 1.9% | Date the investigation summary was entered. Text ddmmaaaa (e.g. '05032022'); use strptime(col, '%d%m%Y'). From 2009. |
| `DTCONCASO` | 1.7% | Date the case was concluded. Text ddmmaaaa (e.g. '05032022'); use strptime(col, '%d%m%Y'). From 2012. |
| `NUDIASOBIN` | 0% | Days between death and the conclusion of the investigation (number). From 2012. |
| `NUDIASOBCO` | 4.1% | Days between death and the conclusion of the case (number). From 2014. |
| `NUDIASINF` | 0% | Days between death and the entry of the investigation summary (number). From 2014. |
| `STDOEPIDEM` | 100% | Epidemiological certificate (DO epidemiológica, filled by the health service when no regular one exists): 1 = yes, 0 = no. From 2011. |
| `STDONOVA` | 100% | Certificate on the new form: 1 = yes, 0 = no. From 2011. |

### Processing

| Column | Filled 2024 | Description |
|---|---|---|
| `DTCADASTRO` | 100% | Date the record was entered in SIM. Text ddmmaaaa (e.g. '05032022'); use strptime(col, '%d%m%Y'). From 2006. |
| `DTRECEBIM` | 96% | Date received at the central level (date of the last update of the record). Text ddmmaaaa (e.g. '05032022'); use strptime(col, '%d%m%Y'). |
| `DTRECORIG` | 0% | Date first received (original). 2011-2013. |
| `DTRECORIGA` | 100% | Date first received, as computed by DATASUS. Text ddmmaaaa (e.g. '05032022'); use strptime(col, '%d%m%Y'). |
| `DIFDATA` | 100% | Days between the death and the first receipt of the record (DTOBITO - DTRECORIG; number). Measures timeliness. From 2012. |
| `EXPDIFDATA` | 0% | Expression of DIFDATA (undocumented). 2012 only. |
| `UFINFORM` | 0% | IBGE code of the state that sent the record. 2001-2010. |
| `NUMEROLOTE` | 100% | Batch number of the record. From 2014. |
| `STCODIFICA` | 100% | Installation codes causes (coding unit): S = yes, N = no. From 2014. |
| `CODIFICADO` | 100% | The form was coded: S = yes, N = no. From 2014. |
| `VERSAOSIST` | 100% | SIM software version. From 2014. |
| `VERSAOSCB` | 96.7% | Version of the underlying-cause selector (SCB). From 2014. |

## Joins

| Column | Joins | |
|---|---|---|
| `CAUSABAS` (and `CAUSABAS_O`, `CB_PRE`, `CAUSAMAT`) | [`cid10_sim.codigo`](../../lookups/index.md#cid10_sim) | 3 or 4 characters; every `CAUSABAS` of 2024–2025 joins (SIGTAP's `cid10`: 98.4% in 2025) |
| `uf` | [`ufs.uf`](../../lookups/index.md#ufs) | residence |
| `mun_res`, `mun_ocor` | first 2 digits = [`ufs.ibge`](../../lookups/index.md#ufs) | |
| `OCUP`, `OCUPMAE` | [`ocupacoes.codigo`](../../lookups/index.md#ocupacoes) | 2006 onward |
| `CODESTAB` | a CNES code, as `pa.PA_CODUNI` | |

More in [Joins](joins.md).

## Known quirks and layout changes

- **Municipality codes** have 7 digits (with the IBGE check digit) until 2005, 6 from 2006:
  use `mun_res` and `mun_ocor`.
- **`contador` / `CONTADOR`**: the same column, lower-case in 1996–2010 files. DuckDB
  merges them; whichever spelling you write works.
- **Occupation** codes are CBO-94 (5 digits) until 2005 and CBO-2002 (6 digits) from 2006.
- **Schooling** has two codings: years of study (`ESC`, `ESCMAE`, all years) and level of the
  2010 form (`ESC2010`, `ESCMAE2010`, from 2011; aggregated in `ESCFALAGR1`, `ESCMAEAGR1`).
  Use `ESC` for a series across 2010, `ESC2010` from 2011.
- **Sex** is `1`/`2`/`0` in every year checked, although the 2025 layout also lists `M`/`F`/`I`;
  `sexo_mf` handles both.
- **Age**: units `0` = minutes and `1` = hours in the files, although the 2025 layout says
  `1` = minutes and `2` = hours; the older layouts and the values (`1xx` never exceeds 23,
  `2xx` never exceeds 29) agree with the files.
- **Race/colour** was blank on 42% of 1996–2005 deaths in Acre; 1.3% nationally in 2024.
- **2026 is preliminary**: in December 2026 it had 912,010 deaths (Acre's file: deaths up to 30 August).
- Columns empty in 2024 although present: `CB_PRE`, `CAUSAMAT`, `ESTABDESCR`, `NUDIASOBIN`,
  `NUDIASINF`, `FONTESINF`.

## Examples

```sql
-- How much does investigation change the underlying cause? (2024)
SELECT LEFT(CAUSABAS_O, 3) AS antes, LEFT(CAUSABAS, 3) AS depois, COUNT(*) AS obitos
FROM sim_do
WHERE ano = 2024 AND LEFT(CAUSABAS_O, 3) <> LEFT(CAUSABAS, 3)
GROUP BY ALL ORDER BY obitos DESC LIMIT 8;
```

The most frequent correction turns an ill-defined death (`R99`) into hypertension (`I10`,
3,526) or heart attack (`I21`, 1,773); `Y24` (firearm discharge, undetermined intent)
becomes `X95` (assault by firearm) 1,016 times.

```sql
-- Age at death of residents of one municipality, by sex
SELECT sexo_mf, COUNT(*) AS obitos, MEDIAN(idade_anos) AS idade_mediana,
       ROUND(100.0 * AVG((idade_anos < 60)::INT), 1) AS pct_antes_dos_60
FROM sim_do
WHERE ano = 2024 AND mun_res = '355030'   -- São Paulo (city)
GROUP BY 1 ORDER BY 1;
```

Men resident in the city of São Paulo died at a median age of 69 in 2024, women at 78;
31.5% of men and 18.1% of women died before 60.

```sql
-- Deaths of adults (25+) by schooling (2010 form)
SELECT CASE ESC2010 WHEN '0' THEN '0 none' WHEN '1' THEN '1 primary I' WHEN '2' THEN '2 primary II'
         WHEN '3' THEN '3 secondary' WHEN '4' THEN '4 higher incomplete' WHEN '5' THEN '5 higher complete'
         ELSE '9 ignored' END AS escolaridade,
       COUNT(*) AS obitos, MEDIAN(idade_anos) AS idade_mediana
FROM sim_do WHERE ano = 2024 AND idade_anos >= 25
GROUP BY 1 ORDER BY 1;
```

Schooling is ignored or blank for 13% of adult deaths (192,934). Older generations had less
schooling, so a lower median age among the more educated (65 for secondary) reflects who
dies young, not a risk: compare age groups, not medians.
