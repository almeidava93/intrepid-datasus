"""Column descriptions for CNES (Cadastro Nacional de Estabelecimentos de Saúde), one dict per file type.

Official layout: ``IT_CNES_1706.pdf`` in ``/dissemin/publicos/CNES/200508_/doc`` on the DATASUS FTP
(Informe Técnico 2017-06). Code lists come from the TabWin tables in ``Auxiliar/TAB_CNES.zip``
(``TP_ESTAB.CNV``, ``tipoeqpC.cnv``, ...). Column sets were checked on the files: AC every month
(ST, EP) or every third month (PF) from the first file to Oct/2026, plus RR, DF and SE at seven
dates. Each type has three column sets, and later ones only add columns: ``NAT_JUR`` from mid-2012,
``AP01CV07``..``AP07CV07`` from 2020. See docs/databases/cnes/.

Every CNES file is a snapshot of the register in its month (*competência*): a facility, team or
professional link appears again every month it is registered. Count one month, never sum months.
"""

# Columns added by the local store, present in every CNES table.
PARTITION = {
    "competencia": "Partition: month of the snapshot (YYYYMM), from the file name. Equals COMPETEN.",
    "uf": "Partition: state of the file = state where the facility is.",
    "_ARQUIVO_ORIGEM": "Original DATASUS file this row came from (e.g. STSP2312.dbc).",
}

_YN = " (1 = yes, 0 = no)."
_YYYYMM = " Text AAAAMM (year and month)."

# Facility columns repeated at the start of every CNES file (ST, EP, PF, ...).
FACILITY = {
    "CNES": "National facility code (7 digits, text). Join key between CNES files and to SIA/SIH/SISAB "
            "(PA_CODUNI in SIA). Leading zeros matter.",
    "CODUFMUN": "Municipality of the facility: IBGE code without the check digit (6 digits).",
    "COD_CEP": "Postal code (CEP) of the facility.",
    "CPF_CNPJ": "Tax id of the facility: CPF if a natural person, CNPJ if a company.",
    "PF_PJ": "Person type: 1 = natural person (pessoa física), 3 = legal entity (pessoa jurídica).",
    "NIV_DEP": "Dependency: 1 = individual (stands alone), 3 = maintained (mantida) by another entity (CNPJ_MAN).",
    "CNPJ_MAN": "CNPJ of the maintaining entity (mantenedora), when NIV_DEP = 3.",
    "COD_IR": "Type of tax withholding of the maintaining entity.",
    "REGSAUDE": "Health region code (região de saúde, NOAS), local to the state.",
    "MICR_REG": "Health micro-region code (NOAS).",
    "DISTRSAN": "Sanitary district code (local).",
    "DISTRADM": "Administrative district, now the assistance module code (local table).",
    "VINC_SUS": "Serves the SUS: 1 = yes, 0 = no.",
    "TPGESTAO": "Management level: M = municipal, E = state, D = dual, S/Z = no management.",
    "ESFERA_A": "Administrative sphere in old files: 01 = federal, 02 = state, 03 = municipal, 04 = private. "
                "Blank in recent files (every facility of 2023-12): use NAT_JUR.",
    "ATIVIDAD": "Teaching/research activity code (Ativ_Ens.CNV).",
    "RETENCAO": "Tax withholding code.",
    "NATUREZA": "Nature of the organisation, old classification (NATUREZA.CNV); replaced by NAT_JUR.",
    "CLIENTEL": "Patient flow (clientela): spontaneous demand, referred, or both (Flux_Cli.CNV).",
    "TP_UNID": "Type of facility (2 digits; TP_ESTAB.CNV). Primary care: 01 = health post (posto de saúde), "
               "02 = health centre / basic unit (centro de saúde/UBS), 32 = river mobile unit, 40 = land mobile unit, "
               "71 = family health support centre, 72 = indigenous health unit, 74 = Academia da Saúde. Others: "
               "04 = polyclinic, 05 = general hospital, 07 = specialised hospital, 15 = mixed unit, 20/21 = emergency "
               "room, 22 = private office (consultório isolado), 36 = specialty clinic, 39 = diagnosis/therapy (SADT), "
               "42 = pre-hospital emergency mobile unit (SAMU), 43 = pharmacy, 50 = health surveillance, 62 = day hospital, "
               "68 = health management office, 69 = blood centre, 70 = CAPS (psychosocial care), 73 = urgent care (UPA), "
               "75 = telehealth, 76 = emergency regulation centre, 77 = home care, 79 = orthopaedic workshop, "
               "80 = public health laboratory, 81 = access regulation, 83 = health promotion centre, 84 = supply centre, "
               "85 = immunisation centre.",
    "TURNO_AT": "Opening shifts code (TurnosAt.CNV).",
    "NIV_HIER": "Hierarchy level, old classification (NIV_HIER.CNV): 01 = primary care (PAB), 02-08 = medium/high complexity.",
    "TERCEIRO": "The facility is a third party (terceiro): 1 = yes, 0 or 2 = no.",
    "TP_PREST": "Provider type: 20/22 = private for profit, 30/40/50 = public federal/state/municipal, "
                "60 = private non-profit, 61 = philanthropic, 80 = union, 99 = not filled (every row of AC 2023-12).",
    "NAT_JUR": "Legal nature (natureza jurídica, 4 digits, IBGE/Receita table). From mid-2012. "
               "1xxx = public administration (1244 = municipality, 1023/1120 = state, ...), 2xxx = companies, "
               "3xxx = non-profit entities, 4xxx = natural persons.",
    "COMPETEN": "Month of the snapshot (AAAAMM). Same as the partition competencia.",
}

# Management indicators (ST and EP).
GESTAO = {
    "GESPRG1E": "Primary care (atenção básica), outpatient, under STATE management" + _YN,
    "GESPRG1M": "Primary care (atenção básica), outpatient, under MUNICIPAL management" + _YN,
    "GESPRG2E": "Medium complexity, outpatient, under STATE management" + _YN,
    "GESPRG2M": "Medium complexity, outpatient, under MUNICIPAL management" + _YN,
    "GESPRG3E": "Programme code 03 under STATE management" + _YN,
    "GESPRG3M": "Programme code 03 under MUNICIPAL management" + _YN,
    "GESPRG4E": "High complexity, outpatient, under STATE management" + _YN,
    "GESPRG4M": "High complexity, outpatient, under MUNICIPAL management" + _YN,
    "GESPRG5E": "Medium complexity, hospital, under STATE management" + _YN,
    "GESPRG5M": "Medium complexity, hospital, under MUNICIPAL management" + _YN,
    "GESPRG6E": "High complexity, hospital, under STATE management" + _YN,
    "GESPRG6M": "High complexity, hospital, under MUNICIPAL management" + _YN,
    "NIVATE_A": "Has an outpatient care level under municipal/state management" + _YN,
    "NIVATE_H": "Has a hospital care level under municipal/state management" + _YN,
}

# Care provided by kind of care (AP01-AP07) and payer (CV01-CV07), ST and EP.
_CARE = {"01": "inpatient (internação)", "02": "outpatient (ambulatorial)", "03": "diagnosis and therapy (SADT)",
         "04": "urgent care", "05": "other", "06": "health surveillance", "07": "regulation"}
_PAYER = {"01": "SUS", "02": "private (particular)", "03": "own insurance plan", "04": "third-party insurance plan",
          "05": "public health plan", "06": "private health plan", "07": "other payer (from 2020)"}
ATENDIMENTO = {f"AP{a}CV{c}": f"Provides {care} care paid by {payer}" + _YN
               for a, care in _CARE.items() for c, payer in _PAYER.items()}
ATENDIMENTO["ATEND_PR"] = "Provides any of the kinds of care in AP01CV01-AP07CV07" + _YN

# ------------------------------------------------------------------- ST
_SERAP = {"01": "medical records service (SAME/SPP)", "02": "social work", "03": "pharmacy",
          "04": "sterilisation of materials", "05": "nutrition and dietetics", "06": "milk kitchen (lactário)",
          "07": "human milk bank", "08": "laundry", "09": "equipment maintenance", "10": "ambulance",
          "11": "morgue"}
_COMISS = {"01": "medical ethics", "02": "nursing ethics", "03": "pharmacy and therapeutics",
           "04": "hospital infection control", "05": "cost allocation", "06": "accident prevention (CIPA)",
           "07": "medical records review", "08": "medical documentation and statistics review",
           "09": "death and biopsy review", "10": "epidemiological investigation", "11": "disease notification",
           "12": "zoonosis and vector control"}

ST_QUANTITY_COLS = (
    ("QTLEITP1", "QTLEITP2", "QTLEITP3")
    + tuple(f"QTINST{i:02d}" for i in range(1, 38))
    + tuple(f"QTLEIT{i}" for i in ("05", "06", "07", "08", "09", "19", "20", "21", "22", "23", "32", "34", "38", "39", "40"))
)

ST = {
    **PARTITION,
    **FACILITY,
    **GESTAO,
    **ATENDIMENTO,
    # --- contracts and licences
    "CO_BANCO": "Bank code of the facility's account.",
    "CO_AGENC": "Bank branch of the facility's account.",
    "C_CORREN": "Bank account of the facility.",
    "CONTRATM": "Number of the MUNICIPAL contract/agreement with the SUS.",
    "DT_PUBLM": "Publication month of the municipal contract." + _YYYYMM,
    "CONTRATE": "Number of the STATE contract/agreement with the SUS.",
    "DT_PUBLE": "Publication month of the state contract." + _YYYYMM,
    "ALVARA": "Operating licence (alvará) number.",
    "DT_EXPED": "Issue month of the licence." + _YYYYMM,
    "ORGEXPED": "Licence issuer: 1 = state health department (SES), 2 = municipal (SMS).",
    "AV_ACRED": "Evaluated under the Ministry of Health hospital accreditation manual: 1 = yes, 2 = no.",
    "CLASAVAL": "Accreditation classification (CLASAVAL.CNV).",
    "DT_ACRED": "Accreditation month." + _YYYYMM,
    "AV_PNASS": "Evaluated by the national health services programme (PNASS): 1 = yes, 2 = no.",
    "DT_PNASS": "PNASS evaluation month." + _YYYYMM,
    # --- beds and rooms (counts; the typed view casts them to BIGINT)
    "QTLEITP1": "Surgical beds (number).",
    "QTLEITP2": "Clinical beds (number).",
    "QTLEITP3": "Complementary beds, e.g. ICU (number).",
    "LEITHOSP": "Has surgical, clinical or complementary hospital beds" + _YN,
    **{f"QTINST{i:02d}": f"Number of rooms/offices of physical installation {i:02d} (TabWin CNES installation "
                         "table; the layout does not name them). 01-14: urgency/emergency; 15-30: outpatient; "
                         "31-33: surgical centre; 34-37: obstetric centre."
       for i in range(1, 38)},
    "URGEMERG": "Has an urgency/emergency physical installation" + _YN,
    "ATENDAMB": "Has an outpatient physical installation" + _YN,
    "CENTRCIR": "Has a surgical centre" + _YN,
    "CENTROBS": "Has an obstetric centre" + _YN,
    **{f"QTLEIT{i}": f"Number of beds/stations of type {i} in the hospital installations (neonatal unit and other "
                     "beds; TabWin CNES table)."
       for i in ("05", "06", "07", "08", "09", "19", "20", "21", "22", "23", "32", "34", "38", "39", "40")},
    "CENTRNEO": "Has a neonatal unit" + _YN,
    "ATENDHOS": "Has a hospital physical installation" + _YN,
    # --- support services, waste, committees
    **{f"SERAP{k}P": f"Support service: {v}, own staff" + _YN for k, v in _SERAP.items()},
    **{f"SERAP{k}T": f"Support service: {v}, outsourced" + _YN for k, v in _SERAP.items()},
    "SERAPOIO": "Has any support service" + _YN,
    "RES_BIOL": "Collects biological waste" + _YN,
    "RES_QUIM": "Collects chemical waste" + _YN,
    "RES_RADI": "Collects radioactive waste" + _YN,
    "RES_COMU": "Collects common waste" + _YN,
    "COLETRES": "Has any waste collection" + _YN,
    **{f"COMISS{k}": f"Has a committee for {v}" + _YN for k, v in _COMISS.items()},
    "COMISSAO": "Has any committee" + _YN,
    "DT_ATUAL": "Month the facility last updated its register." + _YYYYMM,
}

# ------------------------------------------------------------------- EP
EP = {
    **PARTITION,
    **FACILITY,
    **GESTAO,
    **ATENDIMENTO,
    "IDEQUIPE": "Team id (18 digits): municipality + area + sequence. A team keeps its id from month to month; "
                "count DISTINCT IDEQUIPE per month. Called ID_EQUIPE in the official layout.",
    "TIPO_EQP": "Type of team (tipoeqpC.CNV). Current codes: 70 = eSF (family health team), 71 = eSB (oral health), "
                "72 = eMulti/NASF-AP (multiprofessional), 73 = eCR (street clinic), 74 = eAPP (prison primary care), "
                "75 = eMAESM (specialised mental health), 76 = eAP (primary care team). Older codes, replaced by these "
                "in 2020: 01 = ESF, 02/03 = ESF with oral health, 04 = EACS (community health agents), 06/07/45 = NASF, "
                "16-21 = EAB (basic care team), 24-38 = ESF modalities 1-4 and transitional ESF, with oral health variants, "
                "40-42 = eCR, 43/44 = ESB, 49 = EAP, 50-54 = prison teams. 22/23/46 = home care (EMAD/EMAP), "
                "08/09 = indigenous health (EMSI).",
    "NOME_EQP": "Team name (free text from the municipality).",
    "ID_AREA": "Area code of the team (official layout: AREA_EQP).",
    "NOMEAREA": "Area name.",
    "ID_SEGM": "Territorial segment code.",
    "DESCSEGM": "Territorial segment description.",
    "TIPOSEGM": "Segment type: 1 = urban, 2 = rural.",
    "DT_ATIVA": "Month the team was activated." + _YYYYMM,
    "DT_DESAT": "Month the team was deactivated." + _YYYYMM + " 900001 = still active. Deactivated teams stay in "
                "the file for a while (AC 2023-12: 17 of 548 rows): to count active teams use TP_DESAT = '0'.",
    "QUILOMBO": "Serves quilombola communities" + _YN,
    "ASSENTAD": "Serves land-reform settlements (assentados)" + _YN,
    "POPGERAL": "Serves the general population" + _YN,
    "ESCOLA": "Serves school students" + _YN,
    "INDIGENA": "Serves indigenous people" + _YN,
    "PRONASCI": "Serves the PRONASCI public-security programme population" + _YN,
    "MOTDESAT": "Reason for deactivation: 00 = still active, 01/02 = reorganisation of family health / primary care, "
                "03-06 = could not hire a doctor / nurse / dentist / mid-level staff, 07 = building problems, "
                "08 = supervision/audit, 09 = no minimum team.",
    "TP_DESAT": "Type of deactivation: 0 = still active, 1 = temporary, 2 = permanent.",
}

# ------------------------------------------------------------------- PF
PF_QUANTITY_COLS = ("HORAOUTR", "HORAHOSP", "HORA_AMB")

PF = {
    **PARTITION,
    **{k: FACILITY[k] for k in (
        "CNES", "CODUFMUN", "REGSAUDE", "MICR_REG", "DISTRSAN", "DISTRADM", "TPGESTAO", "PF_PJ", "CPF_CNPJ",
        "NIV_DEP", "CNPJ_MAN", "ESFERA_A", "ATIVIDAD", "RETENCAO", "NATUREZA", "CLIENTEL", "TP_UNID",
        "TURNO_AT", "NIV_HIER", "TERCEIRO", "NAT_JUR", "COMPETEN")},
    "CPF_PROF": "Professional's CPF, scrambled by DATASUS (not the real number) but stable: the same person has "
                "the same value. Count DISTINCT CPF_PROF for people; one row is one link (vínculo) of a person to "
                "a facility with one occupation.",
    "CPFUNICO": "Filled on the first row of each CPF_PROF in the file, blank on the others: COUNT(CPFUNICO) counts "
                "people. '1' in recent files; an 11-character code in the first files.",
    "CBO": "Occupation. CBO 2002 (6 characters) in recent files; the first files use CBO 94 (5 digits, doctors 061xx). "
           "In CBO 2002 doctors are 2251xx, 2252xx and 2253xx (2231xx/2231Fx in older registers), e.g. 225142 = family and community doctor, 225125 = internal medicine, 225170 = general "
           "practitioner, 225124 = paediatrician. 223505 = nurse, 515105 = community health agent, 2232xx = dentist.",
    "CBOUNICO": "The CBO code again on the first row of each CPF_PROF + CBO in the file, blank on the others.",
    "NOMEPROF": "Professional's name, as published by DATASUS (personal data: do not republish).",
    "CNS_PROF": "Professional's national health card number (CNS); 999999999999999 if not filled.",
    "CONSELHO": "Professional council, numeric code (TabWin CNES table).",
    "REGISTRO": "Registration number in the professional council.",
    "VINCULAC": "Employment link (vínculo). Recent files: 6 digits, kind (2) + type (2) + subtype (2), from the CNES "
                "link table. First files (2005-2006): 1 digit, 1 = contracted, 2 = self-employed, 3 = not identified.",
    "VINCUL_C": "Link: contracted by the SUS" + _YN,
    "VINCUL_A": "Link: self-employed (autônomo) for the SUS" + _YN,
    "VINCUL_N": "Link: not identified (professionals not serving the SUS, anomalies)" + _YN,
    "PROF_SUS": "Professional serves SUS patients" + _YN,
    "PROFNSUS": "Professional serves non-SUS patients" + _YN,
    "HORAOUTR": "Weekly hours, neither outpatient nor hospital (number).",
    "HORAHOSP": "Weekly hours in hospital care (number).",
    "HORA_AMB": "Weekly hours in outpatient care (number).",
    "UFMUNRES": "Municipality of residence of the professional (IBGE, 6 digits).",
}
