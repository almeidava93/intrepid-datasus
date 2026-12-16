# cnes_ep — health teams, monthly from 2007

**Source:** `EP<UF><YY><MM>.dbc` in `/dissemin/publicos/CNES/200508_/Dados/EP`.
**Coverage:** 2007-04 onward, every state every month.
**Fetch:** `uv run datasus fetch -D cnes -T ep -s AC -f 202312`.

One row is **one health team as registered in one month**: its id, type (family health,
primary care, oral health, multiprofessional, street clinic, home care, ...), the facility
it is based in, its area and segment, the populations it serves, and whether and why it
was deactivated. The facility's main columns are repeated on each row.

!!! warning "How to count"
    In **one** month, `COUNT(*) ... WHERE TP_DESAT = '0'` counts active teams (each
    `IDEQUIPE` appears once per month). Deactivated teams stay in the file. See
    [Pitfalls](data-notes.md#3-count-teams-that-are-still-active).

## Rows and size

| Month | Teams (Brazil) | Active | Parquet |
|---|---|---|---|
| 2023-12 | 113,438 | 110,350 | 4.5 MB |

## Team types

`TIPO_EQP`, from the TabWin table `tipoeqpC.cnv`. December 2023, every state:

| Code | Team | Active | Code before 2020 |
|---|---|---|---|
| 70 | eSF — family health team | 53,511 | 01–03 (ESF, with or without oral health), 12–15 (riverine), 24–39 (modalities) |
| 71 | eSB — oral health team | 38,832 | 43, 44 (ESB); part of 02, 03 (ESF with oral health) |
| 72 | eMulti / NASF-AP — multiprofessional | 7,340 | 06, 07, 45 (NASF) |
| 76 | eAP — primary care team | 6,171 | 16–21 (EAB), 49 (EAP) |
| 74 | eAPP — prison primary care | 1,045 | 50–54 |
| 22 / 46 | EMAD — home care, multiprofessional | 995 / 370 | |
| 23 | EMAP — home care, support | 834 | |
| 75 | eMAESM — specialised mental health | 634 | 58–60 |
| 73 | eCR — street clinic (*consultório na rua*) | 289 | 40–42 |
| 08 | EMSI — indigenous health | 247 | |
| 47 | ECD | 82 | |

The codes changed in 2020: December 2019 has only old codes, December 2020 only new ones
(active family health teams: 44,421 in December 2019 under the old codes, 48,979 in December 2020 as `70`).
The old codes still appear on teams deactivated before the change (196 rows with `01` and
289 with `04`, community health agents, in December 2023, none active). An old team with
oral health (`02`, `03`) became two teams, `70` and `71`, so oral health counts do not map
one to one.

## Columns

108 columns in three column sets: `NAT_JUR` from 2012-06 and `AP01CV07`–`AP07CV07` from
2020. *Filled 2023-12* is the share of teams of December 2023, every state, where the column
is not blank.

### Partition

| Column | Type | Filled 2023-12 | Description |
|---|---|---|---|
| `competencia` | `INTEGER` | 100% | Partition: month of the snapshot (YYYYMM), from the file name. Equals COMPETEN. |
| `uf` | `VARCHAR` | 100% | Partition: state of the file = state where the facility is. |
| `_ARQUIVO_ORIGEM` | `VARCHAR` | 100% | Original DATASUS file this row came from (e.g. STSP2312.dbc). |

### Facility

| Column | Type | Filled 2023-12 | Description |
|---|---|---|---|
| `CNES` | `VARCHAR` | 100% | National facility code (7 digits, text). Join key between CNES files and to SIA/SIH/SISAB (PA_CODUNI in SIA). Leading zeros matter. |
| `CODUFMUN` | `VARCHAR` | 100% | Municipality of the facility: IBGE code without the check digit (6 digits). |
| `COD_CEP` | `VARCHAR` | 100% | Postal code (CEP) of the facility. |
| `CPF_CNPJ` | `VARCHAR` | 100% | Tax id of the facility: CPF if a natural person, CNPJ if a company. |
| `PF_PJ` | `VARCHAR` | 100% | Person type: 1 = natural person (pessoa física), 3 = legal entity (pessoa jurídica). |
| `NIV_DEP` | `VARCHAR` | 100% | Dependency: 1 = individual (stands alone), 3 = maintained (mantida) by another entity (CNPJ_MAN). |
| `CNPJ_MAN` | `VARCHAR` | 100% | CNPJ of the maintaining entity (mantenedora), when NIV_DEP = 3. |
| `COD_IR` | `VARCHAR` | 0% | Type of tax withholding of the maintaining entity. |
| `REGSAUDE` | `VARCHAR` | 75% | Health region code (região de saúde, NOAS), local to the state. |
| `MICR_REG` | `VARCHAR` | 0% | Health micro-region code (NOAS). |
| `DISTRSAN` | `VARCHAR` | 10% | Sanitary district code (local). |
| `DISTRADM` | `VARCHAR` | 0% | Administrative district, now the assistance module code (local table). |
| `VINC_SUS` | `VARCHAR` | 100% | Serves the SUS: 1 = yes, 0 = no. |
| `TPGESTAO` | `VARCHAR` | 100% | Management level: M = municipal, E = state, D = dual, S/Z = no management. |
| `ESFERA_A` | `VARCHAR` | 0% | Administrative sphere in old files: 01 = federal, 02 = state, 03 = municipal, 04 = private. Blank in recent files (every facility of 2023-12): use NAT_JUR. |
| `ATIVIDAD` | `VARCHAR` | 100% | Teaching/research activity code (Ativ_Ens.CNV). |
| `RETENCAO` | `VARCHAR` | 0% | Tax withholding code. |
| `NATUREZA` | `VARCHAR` | 0% | Nature of the organisation, old classification (NATUREZA.CNV); replaced by NAT_JUR. |
| `CLIENTEL` | `VARCHAR` | 100% | Patient flow (clientela): spontaneous demand, referred, or both (Flux_Cli.CNV). |
| `TP_UNID` | `VARCHAR` | 100% | Type of facility (2 digits; TP_ESTAB.CNV). Primary care: 01 = health post (posto de saúde), 02 = health centre / basic unit (centro de saúde/UBS), 32 = river mobile unit, 40 = land mobile unit, 71 = family health support centre, 72 = indigenous health unit, 74 = Academia da Saúde. Others: 04 = polyclinic, 05 = general hospital, 07 = specialised hospital, 15 = mixed unit, 20/21 = emergency room, 22 = private office (consultório isolado), 36 = specialty clinic, 39 = diagnosis/therapy (SADT), 42 = pre-hospital emergency mobile unit (SAMU), 43 = pharmacy, 50 = health surveillance, 62 = day hospital, 68 = health management office, 69 = blood centre, 70 = CAPS (psychosocial care), 73 = urgent care (UPA), 75 = telehealth, 76 = emergency regulation centre, 77 = home care, 79 = orthopaedic workshop, 80 = public health laboratory, 81 = access regulation, 83 = health promotion centre, 84 = supply centre, 85 = immunisation centre. |
| `TURNO_AT` | `VARCHAR` | 100% | Opening shifts code (TurnosAt.CNV). |
| `NIV_HIER` | `VARCHAR` | 0% | Hierarchy level, old classification (NIV_HIER.CNV): 01 = primary care (PAB), 02-08 = medium/high complexity. |
| `TERCEIRO` | `VARCHAR` | 0% | The facility is a third party (terceiro): 1 = yes, 0 or 2 = no. |
| `TP_PREST` | `VARCHAR` | 100% | Provider type: 20/22 = private for profit, 30/40/50 = public federal/state/municipal, 60 = private non-profit, 61 = philanthropic, 80 = union, 99 = not filled (every row of AC 2023-12). |
| `NAT_JUR` | `VARCHAR` | 100% | Legal nature (natureza jurídica, 4 digits, IBGE/Receita table). From mid-2012. 1xxx = public administration (1244 = municipality, 1023/1120 = state, ...), 2xxx = companies, 3xxx = non-profit entities, 4xxx = natural persons. |
| `COMPETEN` | `VARCHAR` | 100% | Month of the snapshot (AAAAMM). Same as the partition competencia. |

### Management

| Column | Type | Filled 2023-12 | Description |
|---|---|---|---|
| `GESPRG1E` | `VARCHAR` | 100% | Primary care (atenção básica), outpatient, under STATE management (1 = yes, 0 = no). |
| `GESPRG1M` | `VARCHAR` | 100% | Primary care (atenção básica), outpatient, under MUNICIPAL management (1 = yes, 0 = no). |
| `GESPRG2E` | `VARCHAR` | 100% | Medium complexity, outpatient, under STATE management (1 = yes, 0 = no). |
| `GESPRG2M` | `VARCHAR` | 100% | Medium complexity, outpatient, under MUNICIPAL management (1 = yes, 0 = no). |
| `GESPRG3E` | `VARCHAR` | 100% | Programme code 03 under STATE management (1 = yes, 0 = no). |
| `GESPRG3M` | `VARCHAR` | 100% | Programme code 03 under MUNICIPAL management (1 = yes, 0 = no). |
| `GESPRG4E` | `VARCHAR` | 100% | High complexity, outpatient, under STATE management (1 = yes, 0 = no). |
| `GESPRG4M` | `VARCHAR` | 100% | High complexity, outpatient, under MUNICIPAL management (1 = yes, 0 = no). |
| `GESPRG5E` | `VARCHAR` | 100% | Medium complexity, hospital, under STATE management (1 = yes, 0 = no). |
| `GESPRG5M` | `VARCHAR` | 100% | Medium complexity, hospital, under MUNICIPAL management (1 = yes, 0 = no). |
| `GESPRG6E` | `VARCHAR` | 100% | High complexity, hospital, under STATE management (1 = yes, 0 = no). |
| `GESPRG6M` | `VARCHAR` | 100% | High complexity, hospital, under MUNICIPAL management (1 = yes, 0 = no). |
| `NIVATE_A` | `VARCHAR` | 100% | Has an outpatient care level under municipal/state management (1 = yes, 0 = no). |
| `NIVATE_H` | `VARCHAR` | 100% | Has a hospital care level under municipal/state management (1 = yes, 0 = no). |

### Team

| Column | Type | Filled 2023-12 | Description |
|---|---|---|---|
| `IDEQUIPE` | `VARCHAR` | 100% | Team id (18 digits): municipality + area + sequence. A team keeps its id from month to month; count DISTINCT IDEQUIPE per month. Called ID_EQUIPE in the official layout. |
| `TIPO_EQP` | `VARCHAR` | 100% | Type of team (tipoeqpC.CNV). Current codes: 70 = eSF (family health team), 71 = eSB (oral health), 72 = eMulti/NASF-AP (multiprofessional), 73 = eCR (street clinic), 74 = eAPP (prison primary care), 75 = eMAESM (specialised mental health), 76 = eAP (primary care team). Older codes, replaced by these in recent years: 01 = ESF, 02/03 = ESF with oral health, 04 = EACS (community health agents), 06/07/45 = NASF, 16-21 = EAB (basic care team), 24-38 = ESF modalities 1-4 and transitional ESF, with oral health variants, 40-42 = eCR, 43/44 = ESB, 49 = EAP, 50-54 = prison teams. 22/23/46 = home care (EMAD/EMAP), 08/09 = indigenous health (EMSI). |
| `NOME_EQP` | `VARCHAR` | 100% | Team name (free text from the municipality). |
| `ID_AREA` | `VARCHAR` | 100% | Area code of the team (official layout: AREA_EQP). |
| `NOMEAREA` | `VARCHAR` | 98% | Area name. |
| `ID_SEGM` | `VARCHAR` | 100% | Territorial segment code. |
| `DESCSEGM` | `VARCHAR` | 98% | Territorial segment description. |
| `TIPOSEGM` | `VARCHAR` | 100% | Segment type: 1 = urban, 2 = rural. |
| `DT_ATIVA` | `VARCHAR` | 100% | Month the team was activated. Text AAAAMM (year and month). |
| `DT_DESAT` | `VARCHAR` | 100% | Month the team was deactivated. Text AAAAMM (year and month). 900001 = still active. Deactivated teams stay in the file for a while (AC 2023-12: 17 of 548 rows): to count active teams use TP_DESAT = '0'. |
| `QUILOMBO` | `VARCHAR` | 100% | Serves quilombola communities (1 = yes, 0 = no). |
| `ASSENTAD` | `VARCHAR` | 100% | Serves land-reform settlements (assentados) (1 = yes, 0 = no). |
| `POPGERAL` | `VARCHAR` | 100% | Serves the general population (1 = yes, 0 = no). |
| `ESCOLA` | `VARCHAR` | 100% | Serves school students (1 = yes, 0 = no). |
| `INDIGENA` | `VARCHAR` | 100% | Serves indigenous people (1 = yes, 0 = no). |
| `PRONASCI` | `VARCHAR` | 100% | Serves the PRONASCI public-security programme population (1 = yes, 0 = no). |
| `MOTDESAT` | `VARCHAR` | 100% | Reason for deactivation: 00 = still active, 01/02 = reorganisation of family health / primary care, 03-06 = could not hire a doctor / nurse / dentist / mid-level staff, 07 = building problems, 08 = supervision/audit, 09 = no minimum team. |
| `TP_DESAT` | `VARCHAR` | 100% | Type of deactivation: 0 = still active, 1 = temporary, 2 = permanent. |

### Care provided and payer

| Column | Type | Filled 2023-12 | Description |
|---|---|---|---|
| `AP01CV01` | `VARCHAR` | 100% | Provides inpatient (internação) care paid by SUS (1 = yes, 0 = no). |
| `AP01CV02` | `VARCHAR` | 100% | Provides inpatient (internação) care paid by private (particular) (1 = yes, 0 = no). |
| `AP01CV03` | `VARCHAR` | 100% | Provides inpatient (internação) care paid by own insurance plan (1 = yes, 0 = no). |
| `AP01CV04` | `VARCHAR` | 100% | Provides inpatient (internação) care paid by third-party insurance plan (1 = yes, 0 = no). |
| `AP01CV05` | `VARCHAR` | 100% | Provides inpatient (internação) care paid by public health plan (1 = yes, 0 = no). |
| `AP01CV06` | `VARCHAR` | 100% | Provides inpatient (internação) care paid by private health plan (1 = yes, 0 = no). |
| `AP01CV07` | `VARCHAR` | 100% | Provides inpatient (internação) care paid by other payer (from 2020) (1 = yes, 0 = no). |
| `AP02CV01` | `VARCHAR` | 100% | Provides outpatient (ambulatorial) care paid by SUS (1 = yes, 0 = no). |
| `AP02CV02` | `VARCHAR` | 100% | Provides outpatient (ambulatorial) care paid by private (particular) (1 = yes, 0 = no). |
| `AP02CV03` | `VARCHAR` | 100% | Provides outpatient (ambulatorial) care paid by own insurance plan (1 = yes, 0 = no). |
| `AP02CV04` | `VARCHAR` | 100% | Provides outpatient (ambulatorial) care paid by third-party insurance plan (1 = yes, 0 = no). |
| `AP02CV05` | `VARCHAR` | 100% | Provides outpatient (ambulatorial) care paid by public health plan (1 = yes, 0 = no). |
| `AP02CV06` | `VARCHAR` | 100% | Provides outpatient (ambulatorial) care paid by private health plan (1 = yes, 0 = no). |
| `AP02CV07` | `VARCHAR` | 100% | Provides outpatient (ambulatorial) care paid by other payer (from 2020) (1 = yes, 0 = no). |
| `AP03CV01` | `VARCHAR` | 100% | Provides diagnosis and therapy (SADT) care paid by SUS (1 = yes, 0 = no). |
| `AP03CV02` | `VARCHAR` | 100% | Provides diagnosis and therapy (SADT) care paid by private (particular) (1 = yes, 0 = no). |
| `AP03CV03` | `VARCHAR` | 100% | Provides diagnosis and therapy (SADT) care paid by own insurance plan (1 = yes, 0 = no). |
| `AP03CV04` | `VARCHAR` | 100% | Provides diagnosis and therapy (SADT) care paid by third-party insurance plan (1 = yes, 0 = no). |
| `AP03CV05` | `VARCHAR` | 100% | Provides diagnosis and therapy (SADT) care paid by public health plan (1 = yes, 0 = no). |
| `AP03CV06` | `VARCHAR` | 100% | Provides diagnosis and therapy (SADT) care paid by private health plan (1 = yes, 0 = no). |
| `AP03CV07` | `VARCHAR` | 100% | Provides diagnosis and therapy (SADT) care paid by other payer (from 2020) (1 = yes, 0 = no). |
| `AP04CV01` | `VARCHAR` | 100% | Provides urgent care care paid by SUS (1 = yes, 0 = no). |
| `AP04CV02` | `VARCHAR` | 100% | Provides urgent care care paid by private (particular) (1 = yes, 0 = no). |
| `AP04CV03` | `VARCHAR` | 100% | Provides urgent care care paid by own insurance plan (1 = yes, 0 = no). |
| `AP04CV04` | `VARCHAR` | 100% | Provides urgent care care paid by third-party insurance plan (1 = yes, 0 = no). |
| `AP04CV05` | `VARCHAR` | 100% | Provides urgent care care paid by public health plan (1 = yes, 0 = no). |
| `AP04CV06` | `VARCHAR` | 100% | Provides urgent care care paid by private health plan (1 = yes, 0 = no). |
| `AP04CV07` | `VARCHAR` | 100% | Provides urgent care care paid by other payer (from 2020) (1 = yes, 0 = no). |
| `AP05CV01` | `VARCHAR` | 100% | Provides other care paid by SUS (1 = yes, 0 = no). |
| `AP05CV02` | `VARCHAR` | 100% | Provides other care paid by private (particular) (1 = yes, 0 = no). |
| `AP05CV03` | `VARCHAR` | 100% | Provides other care paid by own insurance plan (1 = yes, 0 = no). |
| `AP05CV04` | `VARCHAR` | 100% | Provides other care paid by third-party insurance plan (1 = yes, 0 = no). |
| `AP05CV05` | `VARCHAR` | 100% | Provides other care paid by public health plan (1 = yes, 0 = no). |
| `AP05CV06` | `VARCHAR` | 100% | Provides other care paid by private health plan (1 = yes, 0 = no). |
| `AP05CV07` | `VARCHAR` | 100% | Provides other care paid by other payer (from 2020) (1 = yes, 0 = no). |
| `AP06CV01` | `VARCHAR` | 100% | Provides health surveillance care paid by SUS (1 = yes, 0 = no). |
| `AP06CV02` | `VARCHAR` | 100% | Provides health surveillance care paid by private (particular) (1 = yes, 0 = no). |
| `AP06CV03` | `VARCHAR` | 100% | Provides health surveillance care paid by own insurance plan (1 = yes, 0 = no). |
| `AP06CV04` | `VARCHAR` | 100% | Provides health surveillance care paid by third-party insurance plan (1 = yes, 0 = no). |
| `AP06CV05` | `VARCHAR` | 100% | Provides health surveillance care paid by public health plan (1 = yes, 0 = no). |
| `AP06CV06` | `VARCHAR` | 100% | Provides health surveillance care paid by private health plan (1 = yes, 0 = no). |
| `AP06CV07` | `VARCHAR` | 100% | Provides health surveillance care paid by other payer (from 2020) (1 = yes, 0 = no). |
| `AP07CV01` | `VARCHAR` | 100% | Provides regulation care paid by SUS (1 = yes, 0 = no). |
| `AP07CV02` | `VARCHAR` | 100% | Provides regulation care paid by private (particular) (1 = yes, 0 = no). |
| `AP07CV03` | `VARCHAR` | 100% | Provides regulation care paid by own insurance plan (1 = yes, 0 = no). |
| `AP07CV04` | `VARCHAR` | 100% | Provides regulation care paid by third-party insurance plan (1 = yes, 0 = no). |
| `AP07CV05` | `VARCHAR` | 100% | Provides regulation care paid by public health plan (1 = yes, 0 = no). |
| `AP07CV06` | `VARCHAR` | 100% | Provides regulation care paid by private health plan (1 = yes, 0 = no). |
| `AP07CV07` | `VARCHAR` | 100% | Provides regulation care paid by other payer (from 2020) (1 = yes, 0 = no). |
| `ATEND_PR` | `VARCHAR` | 100% | Provides any of the kinds of care in AP01CV01-AP07CV07 (1 = yes, 0 = no). |

## Joins

`CNES` joins [`cnes_st`](st.md) (every team's facility is in `cnes_st` of the same month) and
the facility columns of SIA. Team members are not in this file: CNES publishes them
apart, and `cnes_pf` has no team id. See [Joins](joins.md).

## Known quirks and layout changes

- `IDEQUIPE` is 18 digits in the files (the official layout calls it `ID_EQUIPE`).
- `DT_ATIVA` holds a few impossible months (the minimum in 2023-12 is `000512`).
- `TIPOSEGM` has `9` on 2,588 active teams, a value the layout does not define.

## Examples

```sql
-- active family health (eSF) and primary care (eAP) teams per state
SELECT uf, COUNT(*) FILTER (TIPO_EQP = '70') AS esf, COUNT(*) FILTER (TIPO_EQP = '76') AS eap
FROM cnes_ep WHERE competencia = 202312 AND TP_DESAT = '0'
GROUP BY 1 ORDER BY 2 DESC;

-- why teams were deactivated
SELECT MOTDESAT, TP_DESAT, COUNT(*) AS equipes
FROM cnes_ep WHERE competencia = 202312 AND TP_DESAT <> '0'
GROUP BY ALL ORDER BY 3 DESC;
```
