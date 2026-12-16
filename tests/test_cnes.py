"""CNES (facility register): the third database. Registry, names, eras, column dictionary,
conversion from the real layouts, typed views and CLI, and that SIA and SIM stay as they were."""
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from typer.testing import CliRunner

from intrepid_datasus import catalog as c, convert, dictionary_cnes, query
from intrepid_datasus.cli import app
from intrepid_datasus.store import Store


def layout(text: str) -> list[tuple[str, int]]:
    return [(n, int(w)) for n, w in (f.split(":") for f in text.split())]


# Real columns and DBF widths, read from the files of AC: ST and EP of Dec/2023, PF of Oct/2026,
# and the first files (Aug/2005) of ST and PF.
ST_2023 = layout("""
CNES:7 CODUFMUN:6 COD_CEP:8 CPF_CNPJ:14 PF_PJ:1 NIV_DEP:1 CNPJ_MAN:14 COD_IR:2 REGSAUDE:4 MICR_REG:6
DISTRSAN:4 DISTRADM:4 VINC_SUS:1 TPGESTAO:1 ESFERA_A:2 RETENCAO:2 ATIVIDAD:2 NATUREZA:2 CLIENTEL:2 TP_UNID:2
TURNO_AT:2 NIV_HIER:2 TP_PREST:2 CO_BANCO:4 CO_AGENC:5 C_CORREN:14 CONTRATM:11 DT_PUBLM:8 CONTRATE:11
DT_PUBLE:8 ALVARA:25 DT_EXPED:8 ORGEXPED:2 AV_ACRED:1 CLASAVAL:1 DT_ACRED:6 AV_PNASS:1 DT_PNASS:6 GESPRG1E:1
GESPRG1M:1 GESPRG2E:1 GESPRG2M:1 GESPRG4E:1 GESPRG4M:1 NIVATE_A:1 GESPRG3E:1 GESPRG3M:1 GESPRG5E:1 GESPRG5M:1
GESPRG6E:1 GESPRG6M:1 NIVATE_H:1 QTLEITP1:4 QTLEITP2:4 QTLEITP3:4 LEITHOSP:1 QTINST01:3 QTINST02:3 QTINST03:3
QTINST04:3 QTINST05:3 QTINST06:3 QTINST07:3 QTINST08:3 QTINST09:3 QTINST10:3 QTINST11:3 QTINST12:3 QTINST13:3
QTINST14:3 URGEMERG:1 QTINST15:3 QTINST16:3 QTINST17:3 QTINST18:3 QTINST19:3 QTINST20:3 QTINST21:3 QTINST22:3
QTINST23:3 QTINST24:3 QTINST25:3 QTINST26:3 QTINST27:3 QTINST28:3 QTINST29:3 QTINST30:3 ATENDAMB:1 QTINST31:3
QTINST32:3 QTINST33:3 CENTRCIR:1 QTINST34:3 QTINST35:3 QTINST36:3 QTINST37:3 CENTROBS:1 QTLEIT05:3 QTLEIT06:3
QTLEIT07:3 QTLEIT08:3 QTLEIT09:3 QTLEIT19:3 QTLEIT20:3 QTLEIT21:3 QTLEIT22:3 QTLEIT23:3 QTLEIT32:3 QTLEIT34:3
QTLEIT38:3 QTLEIT39:3 QTLEIT40:3 CENTRNEO:1 ATENDHOS:1 SERAP01P:1 SERAP01T:1 SERAP02P:1 SERAP02T:1 SERAP03P:1
SERAP03T:1 SERAP04P:1 SERAP04T:1 SERAP05P:1 SERAP05T:1 SERAP06P:1 SERAP06T:1 SERAP07P:1 SERAP07T:1 SERAP08P:1
SERAP08T:1 SERAP09P:1 SERAP09T:1 SERAP10P:1 SERAP10T:1 SERAP11P:1 SERAP11T:1 SERAPOIO:1 RES_BIOL:1 RES_QUIM:1
RES_RADI:1 RES_COMU:1 COLETRES:1 COMISS01:1 COMISS02:1 COMISS03:1 COMISS04:1 COMISS05:1 COMISS06:1 COMISS07:1
COMISS08:1 COMISS09:1 COMISS10:1 COMISS11:1 COMISS12:1 COMISSAO:1 AP01CV01:1 AP01CV02:1 AP01CV03:1 AP01CV04:1
AP01CV05:1 AP01CV06:1 AP01CV07:1 AP02CV01:1 AP02CV02:1 AP02CV03:1 AP02CV04:1 AP02CV05:1 AP02CV06:1 AP02CV07:1
AP03CV01:1 AP03CV02:1 AP03CV03:1 AP03CV04:1 AP03CV05:1 AP03CV06:1 AP03CV07:1 AP04CV01:1 AP04CV02:1 AP04CV03:1
AP04CV04:1 AP04CV05:1 AP04CV06:1 AP04CV07:1 AP05CV01:1 AP05CV02:1 AP05CV03:1 AP05CV04:1 AP05CV05:1 AP05CV06:1
AP05CV07:1 AP06CV01:1 AP06CV02:1 AP06CV03:1 AP06CV04:1 AP06CV05:1 AP06CV06:1 AP06CV07:1 AP07CV01:1 AP07CV02:1
AP07CV03:1 AP07CV04:1 AP07CV05:1 AP07CV06:1 AP07CV07:1 ATEND_PR:1 DT_ATUAL:6 COMPETEN:6 NAT_JUR:4
""")
ST_2005 = layout("""
CNES:7 CODUFMUN:6 COD_CEP:8 CPF_CNPJ:14 PF_PJ:1 NIV_DEP:1 CNPJ_MAN:14 COD_IR:2 REGSAUDE:4 MICR_REG:6
DISTRSAN:4 DISTRADM:4 VINC_SUS:1 TPGESTAO:1 ESFERA_A:2 RETENCAO:2 ATIVIDAD:2 NATUREZA:2 CLIENTEL:2 TP_UNID:2
TURNO_AT:2 NIV_HIER:2 TP_PREST:2 CO_BANCO:4 CO_AGENC:5 C_CORREN:14 CONTRATM:11 DT_PUBLM:8 CONTRATE:11
DT_PUBLE:8 ALVARA:25 DT_EXPED:8 ORGEXPED:2 AV_ACRED:1 CLASAVAL:1 DT_ACRED:6 AV_PNASS:1 DT_PNASS:6 GESPRG1E:1
GESPRG1M:1 GESPRG2E:1 GESPRG2M:1 GESPRG4E:1 GESPRG4M:1 NIVATE_A:1 GESPRG3E:1 GESPRG3M:1 GESPRG5E:1 GESPRG5M:1
GESPRG6E:1 GESPRG6M:1 NIVATE_H:1 QTLEITP1:3 QTLEITP2:3 QTLEITP3:3 LEITHOSP:1 QTINST01:3 QTINST02:3 QTINST03:3
QTINST04:3 QTINST05:3 QTINST06:3 QTINST07:3 QTINST08:3 QTINST09:3 QTINST10:3 QTINST11:3 QTINST12:3 QTINST13:3
QTINST14:3 URGEMERG:1 QTINST15:3 QTINST16:3 QTINST17:3 QTINST18:3 QTINST19:3 QTINST20:3 QTINST21:3 QTINST22:3
QTINST23:3 QTINST24:3 QTINST25:3 QTINST26:3 QTINST27:3 QTINST28:3 QTINST29:3 QTINST30:3 ATENDAMB:1 QTINST31:3
QTINST32:3 QTINST33:3 CENTRCIR:1 QTINST34:3 QTINST35:3 QTINST36:3 QTINST37:3 CENTROBS:1 QTLEIT05:3 QTLEIT06:3
QTLEIT07:3 QTLEIT08:3 QTLEIT09:3 QTLEIT19:3 QTLEIT20:3 QTLEIT21:3 QTLEIT22:3 QTLEIT23:3 QTLEIT32:3 QTLEIT34:3
QTLEIT38:3 QTLEIT39:3 QTLEIT40:3 CENTRNEO:1 ATENDHOS:1 SERAP01P:1 SERAP01T:1 SERAP02P:1 SERAP02T:1 SERAP03P:1
SERAP03T:1 SERAP04P:1 SERAP04T:1 SERAP05P:1 SERAP05T:1 SERAP06P:1 SERAP06T:1 SERAP07P:1 SERAP07T:1 SERAP08P:1
SERAP08T:1 SERAP09P:1 SERAP09T:1 SERAP10P:1 SERAP10T:1 SERAP11P:1 SERAP11T:1 SERAPOIO:1 RES_BIOL:1 RES_QUIM:1
RES_RADI:1 RES_COMU:1 COLETRES:1 COMISS01:1 COMISS02:1 COMISS03:1 COMISS04:1 COMISS05:1 COMISS06:1 COMISS07:1
COMISS08:1 COMISS09:1 COMISS10:1 COMISS11:1 COMISS12:1 COMISSAO:1 AP01CV01:1 AP01CV02:1 AP01CV05:1 AP01CV06:1
AP01CV03:1 AP01CV04:1 AP02CV01:1 AP02CV02:1 AP02CV05:1 AP02CV06:1 AP02CV03:1 AP02CV04:1 AP03CV01:1 AP03CV02:1
AP03CV05:1 AP03CV06:1 AP03CV03:1 AP03CV04:1 AP04CV01:1 AP04CV02:1 AP04CV05:1 AP04CV06:1 AP04CV03:1 AP04CV04:1
AP05CV01:1 AP05CV02:1 AP05CV05:1 AP05CV06:1 AP05CV03:1 AP05CV04:1 AP06CV01:1 AP06CV02:1 AP06CV05:1 AP06CV06:1
AP06CV03:1 AP06CV04:1 AP07CV01:1 AP07CV02:1 AP07CV05:1 AP07CV06:1 AP07CV03:1 AP07CV04:1 ATEND_PR:1 DT_ATUAL:6
COMPETEN:6
""")
EP_2023 = layout("""
CNES:7 CODUFMUN:6 COD_CEP:8 CPF_CNPJ:14 PF_PJ:1 NIV_DEP:1 CNPJ_MAN:14 COD_IR:2 REGSAUDE:4 MICR_REG:6
DISTRSAN:4 DISTRADM:4 VINC_SUS:1 TPGESTAO:1 ESFERA_A:2 RETENCAO:2 ATIVIDAD:2 NATUREZA:2 CLIENTEL:2 TP_UNID:2
TURNO_AT:2 NIV_HIER:2 TERCEIRO:1 TP_PREST:2 GESPRG1E:1 GESPRG1M:1 GESPRG2E:1 GESPRG2M:1 GESPRG4E:1 GESPRG4M:1
NIVATE_A:1 GESPRG3E:1 GESPRG3M:1 GESPRG5E:1 GESPRG5M:1 GESPRG6E:1 GESPRG6M:1 NIVATE_H:1 AP01CV01:1 AP01CV02:1
AP01CV05:1 AP01CV06:1 AP01CV03:1 AP01CV04:1 AP01CV07:1 AP02CV01:1 AP02CV02:1 AP02CV05:1 AP02CV06:1 AP02CV03:1
AP02CV04:1 AP02CV07:1 AP03CV01:1 AP03CV02:1 AP03CV05:1 AP03CV06:1 AP03CV03:1 AP03CV04:1 AP03CV07:1 AP04CV01:1
AP04CV02:1 AP04CV05:1 AP04CV06:1 AP04CV03:1 AP04CV04:1 AP04CV07:1 AP05CV01:1 AP05CV02:1 AP05CV05:1 AP05CV06:1
AP05CV03:1 AP05CV04:1 AP05CV07:1 AP06CV01:1 AP06CV02:1 AP06CV05:1 AP06CV06:1 AP06CV03:1 AP06CV04:1 AP06CV07:1
AP07CV01:1 AP07CV02:1 AP07CV05:1 AP07CV06:1 AP07CV03:1 AP07CV04:1 AP07CV07:1 ATEND_PR:1 IDEQUIPE:18 TIPO_EQP:2
NOME_EQP:60 ID_AREA:10 NOMEAREA:60 ID_SEGM:8 DESCSEGM:60 TIPOSEGM:1 DT_ATIVA:6 DT_DESAT:6 QUILOMBO:1
ASSENTAD:1 POPGERAL:1 ESCOLA:1 INDIGENA:1 PRONASCI:1 MOTDESAT:2 TP_DESAT:1 COMPETEN:6 NAT_JUR:4
""")
PF_2026 = layout("""
CNES:7 CODUFMUN:6 REGSAUDE:4 MICR_REG:6 DISTRSAN:4 DISTRADM:4 TPGESTAO:1 PF_PJ:1 CPF_CNPJ:14 NIV_DEP:1
CNPJ_MAN:14 ESFERA_A:2 ATIVIDAD:2 RETENCAO:2 NATUREZA:2 CLIENTEL:2 TP_UNID:2 TURNO_AT:2 NIV_HIER:2 TERCEIRO:1
CPF_PROF:11 CPFUNICO:1 CBO:6 CBOUNICO:6 NOMEPROF:60 CNS_PROF:15 CONSELHO:2 REGISTRO:13 VINCULAC:6 VINCUL_C:1
VINCUL_A:1 VINCUL_N:1 PROF_SUS:1 PROFNSUS:1 HORAOUTR:3 HORAHOSP:3 HORA_AMB:3 COMPETEN:6 UFMUNRES:6 NAT_JUR:4
""")
PF_2005 = layout("""
CNES:7 CODUFMUN:6 REGSAUDE:4 MICR_REG:6 DISTRSAN:4 DISTRADM:4 TPGESTAO:1 PF_PJ:1 CPF_CNPJ:14 NIV_DEP:1
CNPJ_MAN:14 ESFERA_A:2 ATIVIDAD:2 RETENCAO:2 NATUREZA:2 CLIENTEL:2 TP_UNID:2 TURNO_AT:2 NIV_HIER:2 TERCEIRO:1
CPF_PROF:11 CBO:5 CBOUNICO:5 NOMEPROF:60 CNS_PROF:15 CONSELHO:2 REGISTRO:13 VINCULAC:1 VINCUL_C:1 VINCUL_A:1
VINCUL_N:1 HORAOUTR:3 HORAHOSP:3 HORA_AMB:3 COMPETEN:6 PROF_SUS:1 PROFNSUS:1 CPFUNICO:11 UFMUNRES:6
""")

# Every column seen in any file surveyed (AC every month, RR/DF/SE at seven dates, 2005-2026).
ST_ALL = set("""
ALVARA AP01CV01 AP01CV02 AP01CV03 AP01CV04 AP01CV05 AP01CV06 AP01CV07 AP02CV01 AP02CV02 AP02CV03 AP02CV04
AP02CV05 AP02CV06 AP02CV07 AP03CV01 AP03CV02 AP03CV03 AP03CV04 AP03CV05 AP03CV06 AP03CV07 AP04CV01 AP04CV02
AP04CV03 AP04CV04 AP04CV05 AP04CV06 AP04CV07 AP05CV01 AP05CV02 AP05CV03 AP05CV04 AP05CV05 AP05CV06 AP05CV07
AP06CV01 AP06CV02 AP06CV03 AP06CV04 AP06CV05 AP06CV06 AP06CV07 AP07CV01 AP07CV02 AP07CV03 AP07CV04 AP07CV05
AP07CV06 AP07CV07 ATENDAMB ATENDHOS ATEND_PR ATIVIDAD AV_ACRED AV_PNASS CENTRCIR CENTRNEO CENTROBS CLASAVAL
CLIENTEL CNES CNPJ_MAN CODUFMUN COD_CEP COD_IR COLETRES COMISS01 COMISS02 COMISS03 COMISS04 COMISS05 COMISS06
COMISS07 COMISS08 COMISS09 COMISS10 COMISS11 COMISS12 COMISSAO COMPETEN CONTRATE CONTRATM CO_AGENC CO_BANCO
CPF_CNPJ C_CORREN DISTRADM DISTRSAN DT_ACRED DT_ATUAL DT_EXPED DT_PNASS DT_PUBLE DT_PUBLM ESFERA_A GESPRG1E
GESPRG1M GESPRG2E GESPRG2M GESPRG3E GESPRG3M GESPRG4E GESPRG4M GESPRG5E GESPRG5M GESPRG6E GESPRG6M LEITHOSP
MICR_REG NATUREZA NAT_JUR NIVATE_A NIVATE_H NIV_DEP NIV_HIER ORGEXPED PF_PJ QTINST01 QTINST02 QTINST03
QTINST04 QTINST05 QTINST06 QTINST07 QTINST08 QTINST09 QTINST10 QTINST11 QTINST12 QTINST13 QTINST14 QTINST15
QTINST16 QTINST17 QTINST18 QTINST19 QTINST20 QTINST21 QTINST22 QTINST23 QTINST24 QTINST25 QTINST26 QTINST27
QTINST28 QTINST29 QTINST30 QTINST31 QTINST32 QTINST33 QTINST34 QTINST35 QTINST36 QTINST37 QTLEIT05 QTLEIT06
QTLEIT07 QTLEIT08 QTLEIT09 QTLEIT19 QTLEIT20 QTLEIT21 QTLEIT22 QTLEIT23 QTLEIT32 QTLEIT34 QTLEIT38 QTLEIT39
QTLEIT40 QTLEITP1 QTLEITP2 QTLEITP3 REGSAUDE RES_BIOL RES_COMU RES_QUIM RES_RADI RETENCAO SERAP01P SERAP01T
SERAP02P SERAP02T SERAP03P SERAP03T SERAP04P SERAP04T SERAP05P SERAP05T SERAP06P SERAP06T SERAP07P SERAP07T
SERAP08P SERAP08T SERAP09P SERAP09T SERAP10P SERAP10T SERAP11P SERAP11T SERAPOIO TPGESTAO TP_PREST TP_UNID
TURNO_AT URGEMERG VINC_SUS
""".split())
EP_ALL = set("""
AP01CV01 AP01CV02 AP01CV03 AP01CV04 AP01CV05 AP01CV06 AP01CV07 AP02CV01 AP02CV02 AP02CV03 AP02CV04 AP02CV05
AP02CV06 AP02CV07 AP03CV01 AP03CV02 AP03CV03 AP03CV04 AP03CV05 AP03CV06 AP03CV07 AP04CV01 AP04CV02 AP04CV03
AP04CV04 AP04CV05 AP04CV06 AP04CV07 AP05CV01 AP05CV02 AP05CV03 AP05CV04 AP05CV05 AP05CV06 AP05CV07 AP06CV01
AP06CV02 AP06CV03 AP06CV04 AP06CV05 AP06CV06 AP06CV07 AP07CV01 AP07CV02 AP07CV03 AP07CV04 AP07CV05 AP07CV06
AP07CV07 ASSENTAD ATEND_PR ATIVIDAD CLIENTEL CNES CNPJ_MAN CODUFMUN COD_CEP COD_IR COMPETEN CPF_CNPJ DESCSEGM
DISTRADM DISTRSAN DT_ATIVA DT_DESAT ESCOLA ESFERA_A GESPRG1E GESPRG1M GESPRG2E GESPRG2M GESPRG3E GESPRG3M
GESPRG4E GESPRG4M GESPRG5E GESPRG5M GESPRG6E GESPRG6M IDEQUIPE ID_AREA ID_SEGM INDIGENA MICR_REG MOTDESAT
NATUREZA NAT_JUR NIVATE_A NIVATE_H NIV_DEP NIV_HIER NOMEAREA NOME_EQP PF_PJ POPGERAL PRONASCI QUILOMBO
REGSAUDE RETENCAO TERCEIRO TIPOSEGM TIPO_EQP TPGESTAO TP_DESAT TP_PREST TP_UNID TURNO_AT VINC_SUS
""".split())
PF_ALL = set("""
ATIVIDAD CBO CBOUNICO CLIENTEL CNES CNPJ_MAN CNS_PROF CODUFMUN COMPETEN CONSELHO CPFUNICO CPF_CNPJ CPF_PROF
DISTRADM DISTRSAN ESFERA_A HORAHOSP HORAOUTR HORA_AMB MICR_REG NATUREZA NAT_JUR NIV_DEP NIV_HIER NOMEPROF
PF_PJ PROFNSUS PROF_SUS REGISTRO REGSAUDE RETENCAO TERCEIRO TPGESTAO TP_UNID TURNO_AT UFMUNRES VINCULAC
VINCUL_A VINCUL_C VINCUL_N
""".split())


# ---------------------------------------------------------------- registry
def test_cnes_is_registered_after_sia_and_sim():
    assert list(c.DATABASES) == ["SIA", "SIM", "CNES"] and c.DEFAULT_DATABASES == ("SIA",)
    db = c.DATABASES["CNES"]
    assert list(db.types) == ["ST", "EP", "PF"] and db.default == ("ST",)
    assert [ft.id for ft in (c.ST, c.EP, c.PF)] == ["CNES/ST", "CNES/EP", "CNES/PF"]
    assert {e.view for e in c.all_eras()} >= {"cnes_st", "cnes_ep", "cnes_pf"}
    assert c.ST.period == c.EP.period == c.PF.period == "month"
    assert c.EP.eras[0].first == 200704 and c.ST.eras[0].first == c.PF.eras[0].first == 200508


@pytest.mark.parametrize("name, table, uf, comp", [
    ("STSP2312.dbc", "CNES/ST", "SP", 202312),
    ("EPAC0704.dbc", "CNES/EP", "AC", 200704),
    ("PFRJ2610.dbc", "CNES/PF", "RJ", 202610),
    ("PASP2312.dbc", "PA", "SP", 202312),  # SIA names are untouched
    ("DOSP2022.dbc", "SIM/DO", "SP", 2022),
])
def test_names(name, table, uf, comp):
    rf = c.parse_name(name)
    assert (rf.table, rf.uf, rf.competencia) == (table, uf, comp)


def test_names_rejected():
    assert c.parse_name("STBR2312.dbc") is None  # not a state
    assert c.parse_name("STAC23.dbc") is None
    assert c.parse_name("EQAC2312.dbc") is None  # equipment: not registered


def test_partition_keys():
    p = c.group([c.parse_name("EPAC2312.dbc", 10)])[0]
    assert p.key == "CNES/EP/AC/202312" and p.files[0].name == "EPAC2312.dbc"


def test_parse_databases_and_tables():
    assert c.parse_databases("cnes") == [c.DATABASES["CNES"]]
    assert c.parse_tables(None, "cnes") == [c.ST]
    assert c.parse_tables("all", "cnes") == [c.ST, c.EP, c.PF]
    assert c.parse_tables("pf,st", "cnes") == [c.ST, c.PF]
    assert c.parse_tables(None) == [c.PA]  # SIA stays the default
    with pytest.raises(ValueError, match="ep is a CNES table: add --database cnes"):
        c.parse_tables("ep")
    with pytest.raises(ValueError, match="do is a SIM table"):
        c.parse_tables("do", "cnes")


def test_wanted_dirs():
    base = c.FTP_CNES_DIR
    assert list(c.wanted_dirs([c.ST, c.EP, c.PF], 202301, 202312)) == [f"{base}/ST", f"{base}/EP", f"{base}/PF"]
    assert list(c.wanted_dirs([c.EP], 200501, 200612)) == []  # no team files before Apr/2007
    assert list(c.wanted_dirs([c.ST], 200501, 200612)) == [f"{base}/ST"]


def test_match_listing_keeps_types_apart():
    """Each folder holds one type: a name of another type in it is not taken."""
    listing = [("STAC2312.dbc", 100), ("STSP2312.dbc", 4_400_000), ("EPAC2312.dbc", 50), ("README.txt", 1)]
    got = c.match_listing(listing, [c.ST, c.EP, c.PF], list(c.ST.eras))
    assert sorted(f.name for f in got) == ["STAC2312.dbc", "STSP2312.dbc"]


# -------------------------------------------------------------- dictionary
@pytest.mark.parametrize("ft, seen", [(c.ST, ST_ALL), (c.EP, EP_ALL), (c.PF, PF_ALL)])
def test_every_column_seen_is_described(ft, seen):
    d = ft.eras[0].dictionary
    assert seen - set(d) == set()
    assert all(isinstance(v, str) and v.strip() for v in d.values())
    assert {"competencia", "uf", "_ARQUIVO_ORIGEM"} <= set(d)


def test_quantity_columns_exist():
    assert set(dictionary_cnes.ST_QUANTITY_COLS) <= ST_ALL
    assert set(dictionary_cnes.PF_QUANTITY_COLS) <= PF_ALL
    assert {"QTLEITP1", "QTINST37", "QTLEIT40"} <= set(dictionary_cnes.ST_QUANTITY_COLS)


def test_care_payer_grid():
    assert {f"AP0{a}CV0{v}" for a in range(1, 8) for v in range(1, 8)} <= set(dictionary_cnes.ATENDIMENTO)


# ------------------------------------------------------------- store, views
def row(fields, **kw):
    base = {n: "" for n, _ in fields}
    base.update(kw)
    return [base[n] for n, _ in fields]


@pytest.fixture
def store(tmp_path, make_dbf):
    """SIA PA plus CNES ST (2005 and 2023 layouts), EP and PF (2005 and 2026), converted from DBF
    files with the real column names and widths."""
    s = Store(tmp_path / "data")
    pa_part = c.group([c.parse_name("PAAC2205.dbc", 10)])[0]
    built = s.tmp / "b"
    built.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist([{"PA_QTDAPR": "4"}]), built / "PAAC2205.parquet")
    s.record(pa_part, 1, s.publish(pa_part, built))
    files = [
        ("STAC0508", ST_2005, [row(ST_2005, CNES="2000733", CODUFMUN="120040", TP_UNID="02", QTLEITP1="  3",
                                   COMPETEN="200508")]),
        ("STAC2312", ST_2023, [
            row(ST_2023, CNES="2000733", CODUFMUN="120040", TP_UNID="02", QTLEITP1="0012", QTINST01="002",
                NAT_JUR="1244", COMPETEN="202312"),
            row(ST_2023, CNES="9999999", CODUFMUN="120040", TP_UNID="22", QTLEITP1="xx", COMPETEN="202312")]),
        ("EPAC2312", EP_2023, [
            row(EP_2023, CNES="2000733", IDEQUIPE="120040000100000001", TIPO_EQP="70", DT_DESAT="900001",
                TP_DESAT="0", COMPETEN="202312"),
            row(EP_2023, CNES="2000733", IDEQUIPE="120040000100000002", TIPO_EQP="76", DT_DESAT="202311",
                TP_DESAT="2", MOTDESAT="02", COMPETEN="202312")]),
        ("PFAC0508", PF_2005, [row(PF_2005, CNES="2000733", CPF_PROF="abc", CBO="06105", HORA_AMB=" 20",
                                   VINCULAC="1", COMPETEN="200508")]),
        ("PFAC2610", PF_2026, [
            row(PF_2026, CNES="2000733", CPF_PROF="abc", CPFUNICO="1", CBO="225142", CBOUNICO="225142",
                HORA_AMB="040", COMPETEN="202610"),
            row(PF_2026, CNES="2000733", CPF_PROF="abc", CBO="225125", CBOUNICO="225125", HORA_AMB="",
                COMPETEN="202610")]),
    ]
    for name, fields, rows in files:
        p = c.group([c.parse_name(name + ".dbc", 100)])[0]
        built = s.tmp / "b"
        built.mkdir(parents=True, exist_ok=True)
        dbf = make_dbf(name + ".dbf", fields, rows)
        n = convert.dbf_to_parquet(dbf, built / (name + ".parquet"), origin=name + ".dbc")
        s.record(p, n, s.publish(p, built))
    return s


def test_layout_and_manifest(store):
    assert (store.root / "cnes_st" / "competencia=202312" / "uf=AC" / "STAC2312.parquet").exists()
    m = store.manifest()
    assert m["CNES/ST/AC/202312"]["table"] == "CNES/ST" and m["CNES/ST/AC/202312"]["rows"] == 2
    assert m["CNES/PF/AC/200508"]["files"] == {"PFAC0508.dbc": 100}
    assert "PA/AC/202205" in m


def test_cnes_views(store):
    con = query.connect(store)
    assert {"pa", "cnes_st", "cnes_st_raw", "cnes_ep", "cnes_pf"} <= set(query.views(con))
    got = con.execute("""SELECT competencia, CNES, TP_UNID, QTLEITP1, QTINST01, NAT_JUR, _ARQUIVO_ORIGEM
                         FROM cnes_st ORDER BY competencia, CNES""").fetchall()
    # the 2005 layout has no NAT_JUR (NULL); 'xx' beds -> NULL; codes keep their leading zeros
    assert got == [
        (200508, "2000733", "02", 3, None, None, "STAC0508.dbc"),
        (202312, "2000733", "02", 12, 2, "1244", "STAC2312.dbc"),
        (202312, "9999999", "22", None, None, None, "STAC2312.dbc"),
    ]
    assert con.execute("SELECT typeof(QTLEITP1), typeof(competencia), typeof(CNES) FROM cnes_st LIMIT 1"
                       ).fetchone() == ("BIGINT", "INTEGER", "VARCHAR")
    # active teams: TP_DESAT = '0'
    assert con.execute("SELECT COUNT(*), COUNT(*) FILTER (TP_DESAT = '0') FROM cnes_ep").fetchone() == (2, 1)
    assert con.execute("""SELECT competencia, COUNT(DISTINCT CPF_PROF), COUNT(CPFUNICO), SUM(HORA_AMB)
                          FROM cnes_pf GROUP BY ALL ORDER BY 1""").fetchall() == [(200508, 1, 0, 20), (202610, 1, 1, 40)]
    assert con.execute("SELECT SUM(PA_QTDAPR) FROM pa").fetchone() == (4,)


# ------------------------------------------------------------------- CLI
runner = CliRunner()


def run(store, *args):
    return runner.invoke(app, ["--data-dir", str(store.root), *args])


def test_cli_status(store):
    r = run(store, "status", "-D", "cnes", "-T", "all")
    assert r.exit_code == 0, r.output
    assert "cnes st (Estabelecimentos)" in r.output and "cnes ep (Equipes)" in r.output
    assert "cnes pf (Profissionais)" in r.output and "pa (" not in r.output
    r = run(store, "status")  # SIA by default
    assert r.exit_code == 0 and "pa (" in r.output and "cnes" not in r.output


def test_cli_schema_describes_every_column(store):
    r = run(store, "schema", "-D", "cnes", "-T", "all")
    assert r.exit_code == 0, r.output
    assert "View cnes_st" in r.output and "View cnes_ep" in r.output and "View cnes_pf" in r.output
    # schema leaves the description blank for a column the dictionary lacks: there is none
    con = query.connect(store)
    for ft in (c.ST, c.EP, c.PF):
        era = ft.eras[0]
        cols = {r_[0].upper() for r_ in con.execute(f"DESCRIBE {era.view}").fetchall()}
        assert cols - {k.upper() for k in era.dictionary} == set(), era.view


def test_cli_fetch_dry_run(store, monkeypatch):
    seen = []

    def fake_list(types, start, end):
        seen.append(([t.id for t in types], start, end))
        files = [c.parse_name(n, s) for n, s in (("STAC2312.dbc", 100), ("STSP2312.dbc", 4_400_000),
                                                  ("EPAC2312.dbc", 100), ("PAAC2205.dbc", 10))]
        return [f for f in files if f.table in {t.id for t in types}]

    monkeypatch.setattr(c, "list_remote", fake_list)
    r = run(store, "fetch", "-D", "cnes", "-T", "st,ep", "-f", "2023-12", "-t", "2023-12", "--dry-run")
    assert r.exit_code == 0, r.output
    assert seen[-1] == (["CNES/ST", "CNES/EP"], 202312, 202312)
    assert "CNES ST SP 2023-12" in r.output and "CNES ST AC 2023-12" not in r.output
    assert "3 state-months match: 2 already up to date" in r.output
