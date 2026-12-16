# cnes_pf — professionals, monthly from 2005

**Source:** `PF<UF><YY><MM>.dbc` in `/dissemin/publicos/CNES/200508_/Dados/PF`.
**Coverage:** 2005-08 onward, every state every month.
**Fetch:** `uv run datasus fetch -D cnes -T pf -s AC -f 202312`.

One row is **one link (*vínculo*) of a professional to a facility in one occupation, in one
month**: the occupation (CBO), the type of link (civil servant, contracted, self-employed,
...), whether the person serves SUS patients, and the weekly hours in outpatient,
hospital and other work.

!!! warning "How to count"
    People: `COUNT(DISTINCT CPF_PROF)` in **one** month. Workload: `SUM(HORA_AMB)` etc.
    `COUNT(*)` counts links, not people. See [Pitfalls](data-notes.md#5-one-row-of-pf-is-a-link-not-a-person).

## Rows and size

| Month | Links (Brazil) | People | Doctors (people) | Parquet |
|---|---|---|---|---|
| 2023-12 | 5,690,091 | 3,980,214 | 497,602 | 183 MB |

## Personal data

DATASUS publishes the professional's name (`NOMEPROF`) and national health card
(`CNS_PROF`). The CPF is scrambled (`CPF_PROF` holds characters like `{|}{|~}{`, not
digits), but it is the same for the same person in every facility and state, so it counts
people. Aggregate before you share results.

## Columns

40 columns: `NAT_JUR` added in 2012-07. In the first files (2005–2006) `CBO` is CBO 94
(5 digits), `VINCULAC` one digit and `CPFUNICO` an 11-character code. *Filled 2023-12* is
the share of links of December 2023, every state, where the column is not blank.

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
| `REGSAUDE` | `VARCHAR` | 63% | Health region code (região de saúde, NOAS), local to the state. |
| `MICR_REG` | `VARCHAR` | 0% | Health micro-region code (NOAS). |
| `DISTRSAN` | `VARCHAR` | 12% | Sanitary district code (local). |
| `DISTRADM` | `VARCHAR` | 0% | Administrative district, now the assistance module code (local table). |
| `TPGESTAO` | `VARCHAR` | 100% | Management level: M = municipal, E = state, D = dual, S/Z = no management. |
| `PF_PJ` | `VARCHAR` | 100% | Person type: 1 = natural person (pessoa física), 3 = legal entity (pessoa jurídica). |
| `CPF_CNPJ` | `VARCHAR` | 100% | Tax id of the facility: CPF if a natural person, CNPJ if a company. |
| `NIV_DEP` | `VARCHAR` | 100% | Dependency: 1 = individual (stands alone), 3 = maintained (mantida) by another entity (CNPJ_MAN). |
| `CNPJ_MAN` | `VARCHAR` | 100% | CNPJ of the maintaining entity (mantenedora), when NIV_DEP = 3. |
| `ESFERA_A` | `VARCHAR` | 0% | Administrative sphere in old files: 01 = federal, 02 = state, 03 = municipal, 04 = private. Blank in recent files (every facility of 2023-12): use NAT_JUR. |
| `ATIVIDAD` | `VARCHAR` | 100% | Teaching/research activity code (Ativ_Ens.CNV). |
| `RETENCAO` | `VARCHAR` | 0% | Tax withholding code. |
| `NATUREZA` | `VARCHAR` | 0% | Nature of the organisation, old classification (NATUREZA.CNV); replaced by NAT_JUR. |
| `CLIENTEL` | `VARCHAR` | 98% | Patient flow (clientela): spontaneous demand, referred, or both (Flux_Cli.CNV). |
| `TP_UNID` | `VARCHAR` | 100% | Type of facility (2 digits; TP_ESTAB.CNV). Primary care: 01 = health post (posto de saúde), 02 = health centre / basic unit (centro de saúde/UBS), 32 = river mobile unit, 40 = land mobile unit, 71 = family health support centre, 72 = indigenous health unit, 74 = Academia da Saúde. Others: 04 = polyclinic, 05 = general hospital, 07 = specialised hospital, 15 = mixed unit, 20/21 = emergency room, 22 = private office (consultório isolado), 36 = specialty clinic, 39 = diagnosis/therapy (SADT), 42 = pre-hospital emergency mobile unit (SAMU), 43 = pharmacy, 50 = health surveillance, 62 = day hospital, 68 = health management office, 69 = blood centre, 70 = CAPS (psychosocial care), 73 = urgent care (UPA), 75 = telehealth, 76 = emergency regulation centre, 77 = home care, 79 = orthopaedic workshop, 80 = public health laboratory, 81 = access regulation, 83 = health promotion centre, 84 = supply centre, 85 = immunisation centre. |
| `TURNO_AT` | `VARCHAR` | 99% | Opening shifts code (TurnosAt.CNV). |
| `NIV_HIER` | `VARCHAR` | 0% | Hierarchy level, old classification (NIV_HIER.CNV): 01 = primary care (PAB), 02-08 = medium/high complexity. |
| `TERCEIRO` | `VARCHAR` | 0% | The facility is a third party (terceiro): 1 = yes, 0 or 2 = no. |
| `NAT_JUR` | `VARCHAR` | 100% | Legal nature (natureza jurídica, 4 digits, IBGE/Receita table). From mid-2012. 1xxx = public administration (1244 = municipality, 1023/1120 = state, ...), 2xxx = companies, 3xxx = non-profit entities, 4xxx = natural persons. |
| `COMPETEN` | `VARCHAR` | 100% | Month of the snapshot (AAAAMM). Same as the partition competencia. |

### Professional

| Column | Type | Filled 2023-12 | Description |
|---|---|---|---|
| `CPF_PROF` | `VARCHAR` | 100% | Professional's CPF, scrambled by DATASUS (not the real number) but stable: the same person has the same value. Count DISTINCT CPF_PROF for people; one row is one link (vínculo) of a person to a facility with one occupation. |
| `CPFUNICO` | `VARCHAR` | 71% | Filled on the first row of each CPF_PROF in the file, blank on the others: COUNT(CPFUNICO) counts people. '1' in recent files; an 11-character code in the first files. |
| `CBO` | `VARCHAR` | 100% | Occupation. CBO 2002 (6 characters) in recent files; the first files use CBO 94 (5 digits, doctors 061xx). In CBO 2002 doctors are 2251xx, 2252xx and 2253xx (2231xx/2231Fx in older registers), e.g. 225142 = family and community doctor, 225125 = internal medicine, 225170 = general practitioner, 225124 = paediatrician. 223505 = nurse, 515105 = community health agent, 2232xx = dentist. |
| `CBOUNICO` | `VARCHAR` | 79% | The CBO code again on the first row of each CPF_PROF + CBO in the file, blank on the others. |
| `NOMEPROF` | `VARCHAR` | 100% | Professional's name, as published by DATASUS (personal data: do not republish). |
| `CNS_PROF` | `VARCHAR` | 100% | Professional's national health card number (CNS); 999999999999999 if not filled. |
| `CONSELHO` | `VARCHAR` | 73% | Professional council, numeric code (TabWin CNES table). |
| `REGISTRO` | `VARCHAR` | 73% | Registration number in the professional council. |
| `VINCULAC` | `VARCHAR` | 100% | Employment link (vínculo). Recent files: 6 digits, kind (2) + type (2) + subtype (2), from the CNES link table. First files (2005-2006): 1 digit, 1 = contracted, 2 = self-employed, 3 = not identified. |
| `VINCUL_C` | `VARCHAR` | 100% | Link: contracted by the SUS (1 = yes, 0 = no). |
| `VINCUL_A` | `VARCHAR` | 100% | Link: self-employed (autônomo) for the SUS (1 = yes, 0 = no). |
| `VINCUL_N` | `VARCHAR` | 100% | Link: not identified (professionals not serving the SUS, anomalies) (1 = yes, 0 = no). |
| `PROF_SUS` | `VARCHAR` | 100% | Professional serves SUS patients (1 = yes, 0 = no). |
| `PROFNSUS` | `VARCHAR` | 100% | Professional serves non-SUS patients (1 = yes, 0 = no). |
| `HORAOUTR` | `BIGINT` | 100% | Weekly hours, neither outpatient nor hospital (number). |
| `HORAHOSP` | `BIGINT` | 100% | Weekly hours in hospital care (number). |
| `HORA_AMB` | `BIGINT` | 100% | Weekly hours in outpatient care (number). |
| `UFMUNRES` | `VARCHAR` | 100% | Municipality of residence of the professional (IBGE, 6 digits). |

## Occupations

`CBO` joins [`ocupacoes`](../../lookups/index.md#ocupacoes) (SIGTAP; run
`datasus sigtap fetch`): 1,424 of the 1,427 codes of December 2023 have a name. The most
common occupations that month (people): nursing technician `322205` (714,508), nurse
`223505` (316,137), community health agent `515105` (295,727), general practitioner
`225125` (213,184). Doctors are the CBO families `2251`, `2252`, `2253` (and `2231` in old
registers).

## Joins

`CNES` joins [`cnes_st`](st.md) of the same month; `CBO` joins `ocupacoes`; `CODUFMUN` and
`UFMUNRES` (residence) are 6-digit IBGE codes. See [Joins](joins.md).

## Known quirks and layout changes

- `CPFUNICO` marks one row per person **per state file**, so `COUNT(CPFUNICO)` over several
  states counts people who work in two states twice (51,559 in December 2023).
- `HORA_AMB` reaches 168 (every hour of the week) on some links: cap or check before
  averaging.

## Examples

```sql
-- doctors (people) and their weekly outpatient hours, per state
SELECT uf, COUNT(DISTINCT CPF_PROF) AS medicos, SUM(HORA_AMB) AS horas_ambulatoriais
FROM cnes_pf
WHERE competencia = 202312 AND LEFT(CBO, 4) IN ('2251', '2252', '2253', '2231')
GROUP BY 1 ORDER BY 2 DESC;

-- doctors working in primary care units (UBS)
SELECT COUNT(DISTINCT CPF_PROF) AS medicos_ubs
FROM cnes_pf
WHERE competencia = 202312 AND TP_UNID IN ('01', '02')
  AND LEFT(CBO, 4) IN ('2251', '2252', '2253', '2231');
```
