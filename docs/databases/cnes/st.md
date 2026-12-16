# cnes_st — health facilities, monthly from 2005

**Source:** `ST<UF><YY><MM>.dbc` in `/dissemin/publicos/CNES/200508_/Dados/ST`.
**Coverage:** 2005-08 onward, every state every month (255 months to 2026-10).
**Fetch:** `uv run datasus fetch -D cnes -s AC -f 202312` (`st` is the CNES default table).

One row is **one facility as registered in one month**: its code, municipality, type,
legal nature, management, whether it serves the SUS, its beds and rooms, support services
and committees, and which kinds of care it offers to which payers.

!!! warning "How to count"
    `COUNT(*)` in **one** month counts facilities (each `CNES` appears once per month, in
    the file of its state). Never add months together. See [Pitfalls](data-notes.md).

## Rows and size

| Month | Facilities (Brazil) | Parquet |
|---|---|---|
| 2023-12 | 407,633 | 13.7 MB |

The whole history, 2005-08 to 2026-10, is 47 GB of `.dbc` files (about 23 GB as Parquet,
estimated): fetch the months you need.

## cnes_st vs cnes_st_raw

`cnes_st_raw` has every column as text, as DATASUS publishes it. `cnes_st` casts the bed and
room counts to `BIGINT` (malformed values become `NULL`): `QTLEITP1`–`QTLEITP3`,
`QTINST01`–`QTINST37` and the `QTLEITxx` columns. Codes (`CNES`, `CODUFMUN`, `TP_UNID`, ...)
stay text, so leading zeros are kept.

## Columns

208 columns in three column sets, each adding to the one before: `NAT_JUR` from 2012-06
and the seventh payer, `AP01CV07`–`AP07CV07`, from 2020. A month without a column reads it
as `NULL`. *Filled 2023-12* is the share of facilities of December 2023, every state, where
the column is not blank. Descriptions follow the official layout `IT_CNES_1706.pdf` (see
[Joins](joins.md#sources)).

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
| `REGSAUDE` | `VARCHAR` | 46% | Health region code (região de saúde, NOAS), local to the state. |
| `MICR_REG` | `VARCHAR` | 0% | Health micro-region code (NOAS). |
| `DISTRSAN` | `VARCHAR` | 9% | Sanitary district code (local). |
| `DISTRADM` | `VARCHAR` | 0% | Administrative district, now the assistance module code (local table). |
| `VINC_SUS` | `VARCHAR` | 100% | Serves the SUS: 1 = yes, 0 = no. |
| `TPGESTAO` | `VARCHAR` | 100% | Management level: M = municipal, E = state, D = dual, S/Z = no management. |
| `ESFERA_A` | `VARCHAR` | 0% | Administrative sphere in old files: 01 = federal, 02 = state, 03 = municipal, 04 = private. Blank in recent files (every facility of 2023-12): use NAT_JUR. |
| `ATIVIDAD` | `VARCHAR` | 100% | Teaching/research activity code (Ativ_Ens.CNV). |
| `RETENCAO` | `VARCHAR` | 0% | Tax withholding code. |
| `NATUREZA` | `VARCHAR` | 0% | Nature of the organisation, old classification (NATUREZA.CNV); replaced by NAT_JUR. |
| `CLIENTEL` | `VARCHAR` | 99% | Patient flow (clientela): spontaneous demand, referred, or both (Flux_Cli.CNV). |
| `TP_UNID` | `VARCHAR` | 100% | Type of facility (2 digits; TP_ESTAB.CNV). Primary care: 01 = health post (posto de saúde), 02 = health centre / basic unit (centro de saúde/UBS), 32 = river mobile unit, 40 = land mobile unit, 71 = family health support centre, 72 = indigenous health unit, 74 = Academia da Saúde. Others: 04 = polyclinic, 05 = general hospital, 07 = specialised hospital, 15 = mixed unit, 20/21 = emergency room, 22 = private office (consultório isolado), 36 = specialty clinic, 39 = diagnosis/therapy (SADT), 42 = pre-hospital emergency mobile unit (SAMU), 43 = pharmacy, 50 = health surveillance, 62 = day hospital, 68 = health management office, 69 = blood centre, 70 = CAPS (psychosocial care), 73 = urgent care (UPA), 75 = telehealth, 76 = emergency regulation centre, 77 = home care, 79 = orthopaedic workshop, 80 = public health laboratory, 81 = access regulation, 83 = health promotion centre, 84 = supply centre, 85 = immunisation centre. |
| `TURNO_AT` | `VARCHAR` | 100% | Opening shifts code (TurnosAt.CNV). |
| `NIV_HIER` | `VARCHAR` | 0% | Hierarchy level, old classification (NIV_HIER.CNV): 01 = primary care (PAB), 02-08 = medium/high complexity. |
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

### Contracts, licences, beds, rooms, services

| Column | Type | Filled 2023-12 | Description |
|---|---|---|---|
| `CO_BANCO` | `VARCHAR` | 8% | Bank code of the facility's account. |
| `CO_AGENC` | `VARCHAR` | 8% | Bank branch of the facility's account. |
| `C_CORREN` | `VARCHAR` | 8% | Bank account of the facility. |
| `CONTRATM` | `VARCHAR` | 0% | Number of the MUNICIPAL contract/agreement with the SUS. |
| `DT_PUBLM` | `VARCHAR` | 0% | Publication month of the municipal contract. Text AAAAMM (year and month). |
| `CONTRATE` | `VARCHAR` | 0% | Number of the STATE contract/agreement with the SUS. |
| `DT_PUBLE` | `VARCHAR` | 0% | Publication month of the state contract. Text AAAAMM (year and month). |
| `ALVARA` | `VARCHAR` | 67% | Operating licence (alvará) number. |
| `DT_EXPED` | `VARCHAR` | 67% | Issue month of the licence. Text AAAAMM (year and month). |
| `ORGEXPED` | `VARCHAR` | 68% | Licence issuer: 1 = state health department (SES), 2 = municipal (SMS). |
| `AV_ACRED` | `VARCHAR` | 0% | Evaluated under the Ministry of Health hospital accreditation manual: 1 = yes, 2 = no. |
| `CLASAVAL` | `VARCHAR` | 0% | Accreditation classification (CLASAVAL.CNV). |
| `DT_ACRED` | `VARCHAR` | 0% | Accreditation month. Text AAAAMM (year and month). |
| `AV_PNASS` | `VARCHAR` | 0% | Evaluated by the national health services programme (PNASS): 1 = yes, 2 = no. |
| `DT_PNASS` | `VARCHAR` | 0% | PNASS evaluation month. Text AAAAMM (year and month). |
| `QTLEITP1` | `BIGINT` | 100% | Surgical beds (number). |
| `QTLEITP2` | `BIGINT` | 100% | Clinical beds (number). |
| `QTLEITP3` | `BIGINT` | 100% | Complementary beds, e.g. ICU (number). |
| `LEITHOSP` | `VARCHAR` | 100% | Has surgical, clinical or complementary hospital beds (1 = yes, 0 = no). |
| `QTINST01` | `BIGINT` | 100% | Number of rooms/offices of physical installation 01 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST02` | `BIGINT` | 100% | Number of rooms/offices of physical installation 02 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST03` | `BIGINT` | 100% | Number of rooms/offices of physical installation 03 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST04` | `BIGINT` | 100% | Number of rooms/offices of physical installation 04 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST05` | `BIGINT` | 100% | Number of rooms/offices of physical installation 05 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST06` | `BIGINT` | 100% | Number of rooms/offices of physical installation 06 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST07` | `BIGINT` | 100% | Number of rooms/offices of physical installation 07 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST08` | `BIGINT` | 100% | Number of rooms/offices of physical installation 08 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST09` | `BIGINT` | 100% | Number of rooms/offices of physical installation 09 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST10` | `BIGINT` | 100% | Number of rooms/offices of physical installation 10 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST11` | `BIGINT` | 100% | Number of rooms/offices of physical installation 11 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST12` | `BIGINT` | 100% | Number of rooms/offices of physical installation 12 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST13` | `BIGINT` | 100% | Number of rooms/offices of physical installation 13 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST14` | `BIGINT` | 100% | Number of rooms/offices of physical installation 14 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST15` | `BIGINT` | 100% | Number of rooms/offices of physical installation 15 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST16` | `BIGINT` | 100% | Number of rooms/offices of physical installation 16 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST17` | `BIGINT` | 100% | Number of rooms/offices of physical installation 17 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST18` | `BIGINT` | 100% | Number of rooms/offices of physical installation 18 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST19` | `BIGINT` | 100% | Number of rooms/offices of physical installation 19 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST20` | `BIGINT` | 100% | Number of rooms/offices of physical installation 20 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST21` | `BIGINT` | 100% | Number of rooms/offices of physical installation 21 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST22` | `BIGINT` | 100% | Number of rooms/offices of physical installation 22 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST23` | `BIGINT` | 100% | Number of rooms/offices of physical installation 23 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST24` | `BIGINT` | 100% | Number of rooms/offices of physical installation 24 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST25` | `BIGINT` | 100% | Number of rooms/offices of physical installation 25 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST26` | `BIGINT` | 100% | Number of rooms/offices of physical installation 26 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST27` | `BIGINT` | 100% | Number of rooms/offices of physical installation 27 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST28` | `BIGINT` | 100% | Number of rooms/offices of physical installation 28 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST29` | `BIGINT` | 100% | Number of rooms/offices of physical installation 29 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST30` | `BIGINT` | 100% | Number of rooms/offices of physical installation 30 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST31` | `BIGINT` | 100% | Number of rooms/offices of physical installation 31 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST32` | `BIGINT` | 100% | Number of rooms/offices of physical installation 32 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST33` | `BIGINT` | 100% | Number of rooms/offices of physical installation 33 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST34` | `BIGINT` | 100% | Number of rooms/offices of physical installation 34 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST35` | `BIGINT` | 100% | Number of rooms/offices of physical installation 35 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST36` | `BIGINT` | 100% | Number of rooms/offices of physical installation 36 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `QTINST37` | `BIGINT` | 100% | Number of rooms/offices of physical installation 37 (TabWin CNES installation table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; 31-33: surgical centre; 34-37: obstetric centre. |
| `URGEMERG` | `VARCHAR` | 100% | Has an urgency/emergency physical installation (1 = yes, 0 = no). |
| `ATENDAMB` | `VARCHAR` | 100% | Has an outpatient physical installation (1 = yes, 0 = no). |
| `CENTRCIR` | `VARCHAR` | 100% | Has a surgical centre (1 = yes, 0 = no). |
| `CENTROBS` | `VARCHAR` | 100% | Has an obstetric centre (1 = yes, 0 = no). |
| `QTLEIT05` | `BIGINT` | 100% | Number of beds/stations of type 05 in the hospital installations (neonatal unit and other beds; TabWin CNES table). |
| `QTLEIT06` | `BIGINT` | 100% | Number of beds/stations of type 06 in the hospital installations (neonatal unit and other beds; TabWin CNES table). |
| `QTLEIT07` | `BIGINT` | 100% | Number of beds/stations of type 07 in the hospital installations (neonatal unit and other beds; TabWin CNES table). |
| `QTLEIT08` | `BIGINT` | 100% | Number of beds/stations of type 08 in the hospital installations (neonatal unit and other beds; TabWin CNES table). |
| `QTLEIT09` | `BIGINT` | 100% | Number of beds/stations of type 09 in the hospital installations (neonatal unit and other beds; TabWin CNES table). |
| `QTLEIT19` | `BIGINT` | 100% | Number of beds/stations of type 19 in the hospital installations (neonatal unit and other beds; TabWin CNES table). |
| `QTLEIT20` | `BIGINT` | 100% | Number of beds/stations of type 20 in the hospital installations (neonatal unit and other beds; TabWin CNES table). |
| `QTLEIT21` | `BIGINT` | 100% | Number of beds/stations of type 21 in the hospital installations (neonatal unit and other beds; TabWin CNES table). |
| `QTLEIT22` | `BIGINT` | 100% | Number of beds/stations of type 22 in the hospital installations (neonatal unit and other beds; TabWin CNES table). |
| `QTLEIT23` | `BIGINT` | 100% | Number of beds/stations of type 23 in the hospital installations (neonatal unit and other beds; TabWin CNES table). |
| `QTLEIT32` | `BIGINT` | 100% | Number of beds/stations of type 32 in the hospital installations (neonatal unit and other beds; TabWin CNES table). |
| `QTLEIT34` | `BIGINT` | 100% | Number of beds/stations of type 34 in the hospital installations (neonatal unit and other beds; TabWin CNES table). |
| `QTLEIT38` | `BIGINT` | 100% | Number of beds/stations of type 38 in the hospital installations (neonatal unit and other beds; TabWin CNES table). |
| `QTLEIT39` | `BIGINT` | 100% | Number of beds/stations of type 39 in the hospital installations (neonatal unit and other beds; TabWin CNES table). |
| `QTLEIT40` | `BIGINT` | 100% | Number of beds/stations of type 40 in the hospital installations (neonatal unit and other beds; TabWin CNES table). |
| `CENTRNEO` | `VARCHAR` | 100% | Has a neonatal unit (1 = yes, 0 = no). |
| `ATENDHOS` | `VARCHAR` | 100% | Has a hospital physical installation (1 = yes, 0 = no). |
| `SERAP01P` | `VARCHAR` | 100% | Support service: medical records service (SAME/SPP), own staff (1 = yes, 0 = no). |
| `SERAP02P` | `VARCHAR` | 100% | Support service: social work, own staff (1 = yes, 0 = no). |
| `SERAP03P` | `VARCHAR` | 100% | Support service: pharmacy, own staff (1 = yes, 0 = no). |
| `SERAP04P` | `VARCHAR` | 100% | Support service: sterilisation of materials, own staff (1 = yes, 0 = no). |
| `SERAP05P` | `VARCHAR` | 100% | Support service: nutrition and dietetics, own staff (1 = yes, 0 = no). |
| `SERAP06P` | `VARCHAR` | 100% | Support service: milk kitchen (lactário), own staff (1 = yes, 0 = no). |
| `SERAP07P` | `VARCHAR` | 100% | Support service: human milk bank, own staff (1 = yes, 0 = no). |
| `SERAP08P` | `VARCHAR` | 100% | Support service: laundry, own staff (1 = yes, 0 = no). |
| `SERAP09P` | `VARCHAR` | 100% | Support service: equipment maintenance, own staff (1 = yes, 0 = no). |
| `SERAP10P` | `VARCHAR` | 100% | Support service: ambulance, own staff (1 = yes, 0 = no). |
| `SERAP11P` | `VARCHAR` | 100% | Support service: morgue, own staff (1 = yes, 0 = no). |
| `SERAP01T` | `VARCHAR` | 100% | Support service: medical records service (SAME/SPP), outsourced (1 = yes, 0 = no). |
| `SERAP02T` | `VARCHAR` | 100% | Support service: social work, outsourced (1 = yes, 0 = no). |
| `SERAP03T` | `VARCHAR` | 100% | Support service: pharmacy, outsourced (1 = yes, 0 = no). |
| `SERAP04T` | `VARCHAR` | 100% | Support service: sterilisation of materials, outsourced (1 = yes, 0 = no). |
| `SERAP05T` | `VARCHAR` | 100% | Support service: nutrition and dietetics, outsourced (1 = yes, 0 = no). |
| `SERAP06T` | `VARCHAR` | 100% | Support service: milk kitchen (lactário), outsourced (1 = yes, 0 = no). |
| `SERAP07T` | `VARCHAR` | 100% | Support service: human milk bank, outsourced (1 = yes, 0 = no). |
| `SERAP08T` | `VARCHAR` | 100% | Support service: laundry, outsourced (1 = yes, 0 = no). |
| `SERAP09T` | `VARCHAR` | 100% | Support service: equipment maintenance, outsourced (1 = yes, 0 = no). |
| `SERAP10T` | `VARCHAR` | 100% | Support service: ambulance, outsourced (1 = yes, 0 = no). |
| `SERAP11T` | `VARCHAR` | 100% | Support service: morgue, outsourced (1 = yes, 0 = no). |
| `SERAPOIO` | `VARCHAR` | 100% | Has any support service (1 = yes, 0 = no). |
| `RES_BIOL` | `VARCHAR` | 100% | Collects biological waste (1 = yes, 0 = no). |
| `RES_QUIM` | `VARCHAR` | 100% | Collects chemical waste (1 = yes, 0 = no). |
| `RES_RADI` | `VARCHAR` | 100% | Collects radioactive waste (1 = yes, 0 = no). |
| `RES_COMU` | `VARCHAR` | 100% | Collects common waste (1 = yes, 0 = no). |
| `COLETRES` | `VARCHAR` | 100% | Has any waste collection (1 = yes, 0 = no). |
| `COMISS01` | `VARCHAR` | 100% | Has a committee for medical ethics (1 = yes, 0 = no). |
| `COMISS02` | `VARCHAR` | 100% | Has a committee for nursing ethics (1 = yes, 0 = no). |
| `COMISS03` | `VARCHAR` | 100% | Has a committee for pharmacy and therapeutics (1 = yes, 0 = no). |
| `COMISS04` | `VARCHAR` | 100% | Has a committee for hospital infection control (1 = yes, 0 = no). |
| `COMISS05` | `VARCHAR` | 100% | Has a committee for cost allocation (1 = yes, 0 = no). |
| `COMISS06` | `VARCHAR` | 100% | Has a committee for accident prevention (CIPA) (1 = yes, 0 = no). |
| `COMISS07` | `VARCHAR` | 100% | Has a committee for medical records review (1 = yes, 0 = no). |
| `COMISS08` | `VARCHAR` | 100% | Has a committee for medical documentation and statistics review (1 = yes, 0 = no). |
| `COMISS09` | `VARCHAR` | 100% | Has a committee for death and biopsy review (1 = yes, 0 = no). |
| `COMISS10` | `VARCHAR` | 100% | Has a committee for epidemiological investigation (1 = yes, 0 = no). |
| `COMISS11` | `VARCHAR` | 100% | Has a committee for disease notification (1 = yes, 0 = no). |
| `COMISS12` | `VARCHAR` | 100% | Has a committee for zoonosis and vector control (1 = yes, 0 = no). |
| `COMISSAO` | `VARCHAR` | 100% | Has any committee (1 = yes, 0 = no). |
| `DT_ATUAL` | `VARCHAR` | 100% | Month the facility last updated its register. Text AAAAMM (year and month). |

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

`CNES` is the facility code in every DATASUS system: `pa.PA_CODUNI` (SIA), `sim_do.CODESTAB`
(SIM), and `cnes_ep.CNES` / `cnes_pf.CNES`. Join on `CNES` **and** `competencia` so each
row meets the register of its own month. See [Joins](joins.md).

## Known quirks and layout changes

- `ESFERA_A`, `NIV_HIER`, `NATUREZA` and `RETENCAO` are blank in every facility of 2023-12,
  and `TP_PREST` is `99` (not filled). Use `NAT_JUR`.
- The `QTINSTxx` and `QTLEITxx` codes are not named in the layout; their groups (urgency,
  outpatient, surgical and obstetric centres, neonatal unit) are.
- `QTLEITP1`–`QTLEITP3` are 3 characters wide in the first files and 4 in recent ones.

## Examples

```sql
-- primary care units (UBS: health posts and health centres) per state
SELECT uf, COUNT(*) AS ubs
FROM cnes_st WHERE competencia = 202312 AND TP_UNID IN ('01', '02')
GROUP BY 1 ORDER BY 2 DESC;

-- hospital beds by legal nature (public, private, non-profit)
SELECT CASE LEFT(NAT_JUR, 1) WHEN '1' THEN 'public' WHEN '2' THEN 'company'
            WHEN '3' THEN 'non-profit' ELSE 'other' END AS natureza,
       SUM(QTLEITP1 + QTLEITP2 + QTLEITP3) AS leitos
FROM cnes_st WHERE competencia = 202312
GROUP BY 1 ORDER BY 2 DESC;
```
