"""Column descriptions for SIM (Sistema de Informações sobre Mortalidade), one dict per layout.

Official layouts, in ``/dissemin/publicos/SIM/CID10/DOCS`` on the DATASUS FTP:
``Estrutura_do_SIM_2025.pdf`` (current) and ``Estrutura_SIM_para_CD.pdf`` (inside
``Docs_Tabs_CID10.zip``: the 2006 layout and the one used until 2005). Codes noted "seen"
were checked on the files (AC 1996-2026, SP and RR 2022); see docs/databases/sim/.
"""

# Columns added by the local store, present in every SIM table.
PARTITION = {
    "ano": "Partition: year of the file (YYYY) = year of death (DTOBITO).",
    "uf": "Partition: state of the file = state of RESIDENCE of the deceased (not where the death occurred).",
    "_ARQUIVO_ORIGEM": "Original DATASUS file this row came from (e.g. DOSP2022.dbc).",
}

# ------------------------------------------------------------------- DO
# Numbers in the typed view (sim_do). Codes 9/99 mean "ignorado" in several of them: filter them out.
DO_QUANTITY_COLS = (
    "IDADEMAE", "PESO", "SEMAGESTAC", "QTDFILVIVO", "QTDFILMORT",
    "DIFDATA", "NUDIASOBCO", "NUDIASOBIN", "NUDIASINF",
)

_DATE = " Text ddmmaaaa (e.g. '05032022'); use strptime(col, '%d%m%Y')."
_YN9 = " (1 = yes, 2 = no, 9 = ignored; blank = not filled)."
_ESC_YEARS = ("years of schooling completed: 1 = none, 2 = 1-3 years, 3 = 4-7, 4 = 8-11, 5 = 12 or more, "
              "9 = ignored. The form's question until 2010; still filled (derived) later.")
_ESC_2010 = ("level of the last school grade completed (2010 form): 0 = no schooling, 1 = primary I (1st-4th "
             "grade), 2 = primary II (5th-8th), 3 = secondary, 4 = incomplete higher, 5 = complete higher, 9 = ignored.")
_ESC_AGR = ("aggregated schooling (2010 form): 00 = none, 01 = primary I incomplete, 02 = primary I complete, "
            "03 = primary II incomplete, 04 = primary II complete, 05 = secondary incomplete, 06 = secondary "
            "complete, 07 = higher incomplete, 08 = higher complete, 09 = ignored, 10-12 = incomplete or unspecified "
            "primary I, primary II, secondary.")

DO = {
    **PARTITION,
    # --- record
    "CONTADOR": "Row counter within the file. Named 'contador' in 1996-2010 files; the view shows whichever "
                "case it read first (DuckDB names are case-insensitive, so both spellings work in SQL).",
    "ORIGEM": "Origin of the record: 1 = Oracle (federal database), 2 = state database via FTP, 3 = SEADE "
              "(São Paulo), 9 = ignored. From 2009.",
    "TIPOBITO": "Type of death: 1 = fetal, 2 = non-fetal. Always 2 in these files: fetal deaths are published "
                "apart (DOFET), not in this table.",
    "NUMERODN": "Number of the birth certificate (Declaração de Nascido Vivo) of a dead child, to link with "
                "SINASC. Only in some states, 2006-2010.",
    # --- when
    "DTOBITO": "Date of death." + _DATE + " Its year is always the file's year (ano).",
    "HORAOBITO": "Time of death, HHMM (24 h). From 2006.",
    "DTNASC": "Date of birth of the deceased." + _DATE + " Often blank or invalid for adults (~0.3%).",
    "IDADE": "Age, 3 characters: unit digit + quantity. Unit 0 = minutes (000 = ignored in old files), "
             "1 = hours (01-23), 2 = days (01-29), 3 = months (01-11), 4 = years (00-99; 400 = under 1 year, "
             "unit unknown), 5 = 100 + years (500-5xx), 9 = ignored (999). Use the derived column idade_anos.",
    # --- who
    "SEXO": "Sex: 1 = male, 2 = female, 0 = ignored (seen; the 2025 layout also lists M/F/I, never seen). "
            "Use the derived column sexo_mf.",
    "RACACOR": "Race/colour: 1 = white, 2 = black, 3 = yellow (Asian), 4 = brown (parda), 5 = indigenous; "
               "blank = not informed.",
    "ESTCIV": "Marital status: 1 = single, 2 = married, 3 = widowed, 4 = legally separated/divorced, "
              "5 = stable union (consensual union in old forms), 9 = ignored.",
    "ESC": "Schooling of the deceased, " + _ESC_YEARS,
    "ESC2010": "Schooling of the deceased, " + _ESC_2010 + " From 2011.",
    "SERIESCFAL": "Last school grade (1-8) completed by the deceased, when ESC2010 is 1, 2 or 3. From 2012.",
    "ESCFALAGR1": "Schooling of the deceased, " + _ESC_AGR + " From 2012 (missing in 2013).",
    "OCUP": "Usual occupation of the deceased: CBO-2002 code (6 digits) from 2006; CBO-94 (5 digits) before. "
            "Joins ocupacoes.codigo from 2006. Filled for ages 5 and over.",
    "NATURAL": "Place of birth: country code, or 8 + the IBGE state code for Brazilians (e.g. '835' = born in SP).",
    "CODMUNNATU": "Municipality of birth of the deceased (IBGE, 6 digits). From 2014.",
    # --- where they lived
    "CODMUNRES": "Municipality of RESIDENCE (IBGE): 7 digits, with check digit, until 2005; 6 digits from 2006. "
                 "Use the derived column mun_res (always 6). First 2 digits = the file's state.",
    "CODBAIRES": "Neighbourhood (bairro) of residence, local code. Until 2010.",
    # --- where they died
    "LOCOCOR": "Place of death: 1 = hospital, 2 = other health facility, 3 = home, 4 = public road, 5 = other, "
               "6 = indigenous village (from 2021), 9 = ignored.",
    "CODESTAB": "Health facility where the death occurred (CNES, 7 digits), when LOCOCOR is 1 or 2. From 2001.",
    "ESTABDESCR": "Description of the facility, free text. From 2014; mostly blank.",
    "CODMUNOCOR": "Municipality where the death OCCURRED (IBGE): 7 digits until 2005, 6 from 2006 (derived: "
                  "mun_ocor). Can be in another state than the file's.",
    "CODBAIOCOR": "Neighbourhood (bairro) of occurrence, local code. 2006-2010.",
    # --- mother (deaths under 1 year, and fetal deaths)
    "IDADEMAE": "Age of the mother in years (number in sim_do). Filled for deaths under 1 year.",
    "ESCMAE": "Schooling of the mother, " + _ESC_YEARS,
    "ESCMAE2010": "Schooling of the mother, " + _ESC_2010 + " From 2011.",
    "SERIESCMAE": "Last school grade (1-8) completed by the mother, when ESCMAE2010 is 1, 2 or 3. From 2012.",
    "ESCMAEAGR1": "Schooling of the mother, " + _ESC_AGR + " From 2012 (missing in 2013).",
    "OCUPMAE": "Usual occupation of the mother (CBO-2002 from 2006, CBO-94 before).",
    "QTDFILVIVO": "Number of live-born children the mother had (number in sim_do; 99 = ignored).",
    "QTDFILMORT": "Number of fetal losses/abortions the mother had, not counting this one (number; 99 = ignored).",
    # --- pregnancy and birth (deaths under 1 year)
    "GRAVIDEZ": "Type of pregnancy: 1 = single, 2 = twin, 3 = triplet or more, 9 = ignored.",
    "SEMAGESTAC": "Weeks of gestation, 2 digits (number in sim_do; 99 = ignored). From 2012.",
    "GESTACAO": "Weeks of gestation in bands (old form, still filled): 1 = under 22, 2 = 22-27, 3 = 28-31, "
                "4 = 32-36, 5 = 37-41, 6 = 42 or more, 9 = ignored.",
    "PARTO": "Type of delivery: 1 = vaginal, 2 = caesarean, 9 = ignored.",
    "OBITOPARTO": "Death in relation to delivery: 1 = before, 2 = during, 3 = after, 9 = ignored.",
    "MORTEPARTO": "Death in relation to delivery, after investigation: 1 = before, 2 = during, 3 = after, "
                  "9 = ignored. From 2009.",
    "PESO": "Birth weight in grams (number in sim_do). Only for deaths under 1 year (filled on 90% of them in 2024).",
    # --- women of childbearing age (maternal deaths)
    "TPMORTEOCO": "When the death of a woman of childbearing age occurred: 1 = in pregnancy, 2 = in childbirth, "
                  "3 = in abortion, 4 = up to 42 days after the end of pregnancy, 5 = 43 days to 1 year after, "
                  "8 = not in these periods, 9 = ignored. From 2012.",
    "OBITOGRAV": "Death during pregnancy" + _YN9 + " Old form; see TPMORTEOCO.",
    "OBITOPUERP": "Death in the puerperium: 1 = yes, up to 42 days after delivery; 2 = yes, 43 days to 1 year; "
                  "3 = no; 9 = ignored.",
    "TPOBITOCOR": "Moment of a woman's death, after investigation: 1 = in pregnancy, 2 = in abortion, 3 = after "
                  "abortion, 4 = in childbirth or up to 1 hour after, 5 = puerperium up to 42 days, 6 = 43 days "
                  "to 1 year after delivery, 7 = not identified, 8 = more than 1 year after, 9 = none of these; "
                  "blank = not investigated. From 2009.",
    # --- care
    "ASSISTMED": "Received medical care during the illness that caused death" + _YN9,
    "EXAME": "Complementary exams were done" + _YN9 + " Old form.",
    "CIRURGIA": "Surgery was done" + _YN9 + " Old form.",
    "NECROPSIA": "Autopsy was done" + _YN9,
    # --- causes of death
    "LINHAA": "Part I, line a of the certificate: the immediate cause, as ICD-10 codes each preceded by '*' "
              "(e.g. '*I219'; codes may be padded with X: '*R54X').",
    "LINHAB": "Part I, line b: cause leading to line a ('*'-separated ICD-10 codes).",
    "LINHAC": "Part I, line c: cause leading to line b ('*'-separated ICD-10 codes).",
    "LINHAD": "Part I, line d: cause leading to line c ('*'-separated ICD-10 codes).",
    "LINHAII": "Part II: other significant conditions contributing to death ('*'-separated ICD-10 codes, "
               "e.g. '*K573*I709').",
    "CAUSABAS": "UNDERLYING CAUSE of death (ICD-10, no dot): the cause official statistics count. 3 characters "
                "when the category has no subcategory used ('I10', 'R99': ~14% of rows), else 4 ('I219'). "
                "Joins cid10.codigo (99.97% of rows; the rest are retired codes such as K85, A090).",
    "CAUSABAS_O": "Underlying cause originally selected, before investigation or re-selection. From 2006.",
    "CB_PRE": "Underlying cause selected by the automatic selector before re-selection. From 2006 (not 2011-2013); "
              "empty in recent years (2024: 0%).",
    "ATESTADO": "Every cause on the certificate as typed by the coder: lines separated by '/', Part II after "
                "'*' (e.g. 'I219/I709 I251/I10/I119*R54'). From 2014.",
    "CAUSAMAT": "ICD-10 of the external cause associated with a maternal cause. From 2011; empty in 2024.",
    "ALTCAUSA": "The underlying cause was changed after investigation: 1 = yes, 2 = no. From 2014.",
    "CIRCOBITO": "Kind of violent death: 1 = accident, 2 = suicide, 3 = homicide, 4 = other, 9 = ignored; "
                 "blank for natural deaths. Prefer CAUSABAS (V01-Y98) to classify external causes.",
    "ACIDTRAB": "The event was a work accident" + _YN9,
    "FONTE": "Source of the information on a violent death: 1 = police report, 2 = hospital, 3 = family, "
             "4 = other, 9 = ignored.",
    # --- certificate and certifier
    "ATESTANTE": "Certifying doctor: 1 = attending doctor, 2 = substitute, 3 = IML (forensic institute), "
                 "4 = SVO (death verification service), 5 = other. From 2001.",
    "COMUNSVOIM": "Municipality of the SVO or IML that certified the death (IBGE). From 2011.",
    "DTATESTADO": "Date the certificate was signed." + _DATE,
    "TPASSINA": "Type of signature (undocumented). 2006-2008.",
    "CRM": "Certifying doctor's council registration. 2014-2018.",
    # --- registry office
    "CODMUNCART": "Municipality of the registry office (cartório). 2012-2013.",
    "CODCART": "Registry office code. 2012-2013.",
    "NUMREGCART": "Registration number at the registry office. 2012-2013.",
    "DTREGCART": "Registration date at the registry office." + _DATE + " 2012-2013.",
    # --- investigation (mainly maternal, infant and ill-defined deaths)
    "TPPOS": "The death was investigated: S = yes, N = no (seen; old layout: 1/2). Blank in many rows.",
    "DTINVESTIG": "Date of the investigation." + _DATE,
    "FONTEINV": "Source of the investigation: 1 = maternal/infant death committee, 2 = home visit / family "
                "interview, 3 = health facility / medical record, 4 = linkage with other databases, 5 = SVO, "
                "6 = IML, 7 = other, 8 = multiple sources, 9 = ignored.",
    "FONTES": "Sources used in the investigation, one character each (interview, outpatient record, hospital "
              "record, SVO, IML, professional): S = used, X = not used. From 2014.",
    "FONTESINF": "Sources of the investigation summary, same coding as FONTES. From 2014.",
    "TPRESGINFO": "The investigation: 01 = added or corrected nothing, 02 = recovered new information, "
                  "03 = corrected a cause originally informed. From 2014.",
    "TPNIVELINV": "Level that investigated: E = state, R = regional, M = municipal. From 2014.",
    "DTCADINV": "Date the investigation was entered." + _DATE + " From 2009.",
    "DTCONINV": "Date the investigation was concluded." + _DATE + " From 2012.",
    "DTCADINF": "Date the investigation summary was entered." + _DATE + " From 2009.",
    "DTCONCASO": "Date the case was concluded." + _DATE + " From 2012.",
    "NUDIASOBIN": "Days between death and the conclusion of the investigation (number). From 2012.",
    "NUDIASOBCO": "Days between death and the conclusion of the case (number). From 2014.",
    "NUDIASINF": "Days between death and the entry of the investigation summary (number). From 2014.",
    "STDOEPIDEM": "Epidemiological certificate (DO epidemiológica, filled by the health service when no regular "
                  "one exists): 1 = yes, 0 = no. From 2011.",
    "STDONOVA": "Certificate on the new form: 1 = yes, 0 = no. From 2011.",
    # --- processing
    "DTCADASTRO": "Date the record was entered in SIM." + _DATE + " From 2006.",
    "DTRECEBIM": "Date received at the central level (date of the last update of the record)." + _DATE,
    "DTRECORIG": "Date first received (original). 2011-2013.",
    "DTRECORIGA": "Date first received, as computed by DATASUS." + _DATE,
    "DIFDATA": "Days between the death and the first receipt of the record (DTOBITO - DTRECORIG; number). "
               "Measures timeliness. From 2012.",
    "EXPDIFDATA": "Expression of DIFDATA (undocumented). 2012 only.",
    "UFINFORM": "IBGE code of the state that sent the record. 2001-2010.",
    "NUMEROLOTE": "Batch number of the record. From 2014.",
    "STCODIFICA": "Installation codes causes (coding unit): S = yes, N = no. From 2014.",
    "CODIFICADO": "The form was coded: S = yes, N = no. From 2014.",
    "VERSAOSIST": "SIM software version. From 2014.",
    "VERSAOSCB": "Version of the underlying-cause selector (SCB). From 2014.",
}

# Columns computed in the typed view (sim_do). Names differ from every raw column on purpose
# (DuckDB names are case-insensitive: 'sexo' would clash with SEXO).
DO_DERIVED: tuple[tuple[str, str], ...] = (
    ("idade_anos", """CASE LEFT(IDADE, 1)
        WHEN '4' THEN TRY_CAST(SUBSTR(IDADE, 2) AS INTEGER)
        WHEN '5' THEN 100 + TRY_CAST(SUBSTR(IDADE, 2) AS INTEGER)
        WHEN '1' THEN 0 WHEN '2' THEN 0 WHEN '3' THEN 0
        WHEN '0' THEN CASE WHEN IDADE = '000' THEN NULL ELSE 0 END END"""),
    ("sexo_mf", "CASE SEXO WHEN '1' THEN 'M' WHEN 'M' THEN 'M' WHEN '2' THEN 'F' WHEN 'F' THEN 'F' END"),
    ("data_obito", "CAST(TRY_STRPTIME(DTOBITO, '%d%m%Y') AS DATE)"),
    ("data_nasc", "CAST(TRY_STRPTIME(DTNASC, '%d%m%Y') AS DATE)"),
    ("mun_res", "LEFT(CODMUNRES, 6)"),
    ("mun_ocor", "LEFT(CODMUNOCOR, 6)"),
)

DO_DERIVED_DOC = {
    "idade_anos": "Derived: age in completed years from IDADE (0 under 1 year; NULL when ignored).",
    "sexo_mf": "Derived: 'M' or 'F' from SEXO; NULL when ignored.",
    "data_obito": "Derived: DTOBITO as a DATE.",
    "data_nasc": "Derived: DTNASC as a DATE (NULL when blank or invalid).",
    "mun_res": "Derived: municipality of residence, always 6 digits (IBGE without check digit).",
    "mun_ocor": "Derived: municipality of occurrence, always 6 digits.",
}
