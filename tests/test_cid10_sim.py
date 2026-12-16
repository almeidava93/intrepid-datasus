"""cid10_sim: ICD-10 with the WHO 2019 update, from DATASUS's TabWin files for SIM. Parsing
the CNV chapter files (markers, discontinued codes, names that overflow their field), the
bundled table, and the view next to SIGTAP's cid10."""
import csv
import re
import zipfile

import pytest

from intrepid_datasus import cid10_sim, convert, query
from intrepid_datasus.store import Store
from test_sim import DO_2022, do_row, part


def cnv_line(seq: int, desc: str, codes: str) -> str:
    """A CNV line as DATASUS writes it: 9-char sequence, 2 spaces, 100-char description, codes."""
    return f"{seq:>9}  {desc:<100}{codes}"


def cnv(*lines: str) -> str:
    return "\r\n".join([f"N {len(lines)} 4 L", *lines, ""])


# Real lines of CID10_01.CNV, CID10_02.CNV and CID10_09.CNV (June/2025).
CH01 = cnv(
    cnv_line(1, "A00 Cólera", "A00 ,"),
    cnv_line(13, "@A021 Sepse por salmonela", "A021,"),
    cnv_line(68, "@A09 Outras gastroenterites e colites de origem infecciosa e as não especificadas", "A09 ,"),
    cnv_line(69, "&A090- Outras gastroenterites e colites não especificadas de origem infecciosa", "A090,"),
    cnv_line(427, "#A90 Dengue [dengue clássico]  >> A97", "A90 ,"),
    cnv_line(454, "&A97 Dengue", "A97 ,"),
    cnv_line(458, "&A979 Dengue, não especificada", "A979,"),
    # 101 characters: the last letter runs into the code field
    "      921  &B98 Outros agentes infecciosos especificados como causa de doenças classificadas em outros "
    "capítulosB98 ,",
)
CH02 = cnv(
    cnv_line(489, "&C809 Neoplasia maligna de localização primária não especificada", "C809,"),
    # the code was typed inside the bracket
    "      490  &C884 Linfoma de células B de zona marginal extranodal de tecido linfoide associado a tecido "
    "mucoso [C884,linfoma MALT ou TLAB]",
)


def test_parse_cnv():
    rows = {r["codigo"]: r for r in cid10_sim.parse_cnv(CH01, "01")}
    assert list(rows) == ["A00", "A021", "A09", "A090", "A90", "A97", "A979", "B98"]
    assert rows["A00"] == {"codigo": "A00", "nome": "Cólera", "capitulo": "01", "atualizacao": None,
                           "substituida_por": None, "marca": None}
    assert rows["A021"]["atualizacao"] == "alterada" and rows["A021"]["nome"] == "Sepse por salmonela"
    assert (rows["A090"]["atualizacao"], rows["A090"]["marca"]) == ("nova", "&-")
    assert rows["A90"] == {"codigo": "A90", "nome": "Dengue [dengue clássico]", "capitulo": "01",
                            "atualizacao": "descontinuada", "substituida_por": "A97", "marca": "#"}
    assert rows["A979"]["nome"] == "Dengue, não especificada"
    assert rows["B98"]["nome"].endswith("em outros capítulos")
    c884 = {r["codigo"]: r for r in cid10_sim.parse_cnv(CH02, "02")}["C884"]
    assert c884["nome"].endswith("tecido mucoso [linfoma MALT ou TLAB]")


def test_parse_cnv_rejects_a_line_without_code():
    with pytest.raises(ValueError, match="CID10_05"):
        cid10_sim.parse_cnv(cnv(cnv_line(1, "Sem código", "X,")), "05")


def make_zip(path, chapters: dict[str, str], folder="OBITOS_CID10_TAB/tabdo") -> None:
    with zipfile.ZipFile(path, "w") as z:
        for ch, text in chapters.items():
            z.writestr(f"{folder}/CID10_{ch}.CNV", text.encode("latin-1"))
            z.writestr(f"{folder}/CID10_{ch}_ST.CNV", b"N 0 4 L\r\n")  # subtotal copy: not read
        z.writestr(f"{folder}/CID10_3DN.CNV", b"N 0 3 L\r\n")


def test_from_zip(tmp_path):
    chapters = {f"{i:02d}": cnv(cnv_line(1, f"Z{i:02d} Capítulo {i}", f"Z{i:02d} ,")) for i in range(3, 23)}
    chapters |= {"01": CH01, "02": CH02}
    p = tmp_path / "OBITOS_CID10_TAB.zip"
    make_zip(p, chapters)
    with zipfile.ZipFile(p, "a") as z:  # tabinf/ (infant deaths) repeats the files: tabdo/ wins
        z.writestr("OBITOS_CID10_TAB/tabinf/CID10_01.CNV", cnv(cnv_line(1, "A00 Outro nome", "A00 ,")))
    rows = cid10_sim.from_zip(p)
    assert len(rows) == 8 + 2 + 20
    assert [r["codigo"] for r in rows] == sorted(r["codigo"] for r in rows)
    assert {r["codigo"]: r["nome"] for r in rows}["A00"] == "Cólera"
    out = tmp_path / "cid10_sim.csv"
    cid10_sim.write_csv(rows, out)
    assert out.read_bytes().startswith(b"codigo,nome,capitulo,atualizacao,substituida_por,marca\n")
    assert list(csv.DictReader(out.open(encoding="utf-8")))[0]["nome"] == "Cólera"


def test_from_zip_needs_every_chapter_once(tmp_path):
    p = tmp_path / "a.zip"
    make_zip(p, {"01": CH01})
    with pytest.raises(ValueError, match="22 chapter files"):
        cid10_sim.from_zip(p)
    chapters = {f"{i:02d}": cnv(cnv_line(1, f"Z{i:02d} x", f"Z{i:02d} ,")) for i in range(1, 23)}
    chapters["02"] = cnv(cnv_line(1, "Z01 again", "Z01 ,"))
    make_zip(p, chapters)
    with pytest.raises(ValueError, match="Z01 is in chapters 01 and 02"):
        cid10_sim.from_zip(p)


# ------------------------------------------------------------- bundled table
@pytest.fixture(scope="module")
def bundled():
    with cid10_sim.DATA_PATH.open(encoding="utf-8", newline="") as fh:
        return {r["codigo"]: r for r in csv.DictReader(fh)}


def test_bundled_table(bundled):
    assert 14_000 < len(bundled) < 15_000
    assert all(re.fullmatch(r"[A-Z]\d{2,3}", k) for k in bundled)
    assert {r["capitulo"] for r in bundled.values()} == {f"{i:02d}" for i in range(1, 23)}
    assert all(r["nome"] for r in bundled.values())
    # the most common causes of death in 2025 that SIGTAP's cid10 does not name
    for code in ("I489", "C809", "A099", "L899", "A090", "C800", "A979", "A972", "R572", "K358", "C799",
                 "A971", "I482", "K352", "I480", "R65", "K64", "C86", "G14"):
        assert bundled[code]["atualizacao"] == "nova", code
    assert bundled["I489"]["nome"] == "Flutter e fibrilação atrial não especificados"
    assert (bundled["A90"]["atualizacao"], bundled["A90"]["substituida_por"]) == ("descontinuada", "A97")
    assert bundled["J189"]["atualizacao"] == "" and bundled["J189"]["capitulo"] == "10"


# --------------------------------------------------------------------- views
@pytest.fixture
def store(tmp_path, make_dbf):
    """SIM DO for AC 2025, with causes coded with the 2019 update."""
    s = Store(tmp_path / "data")
    p = part("DOAC2025.dbc")
    built = s.tmp / "b"
    built.mkdir(parents=True)
    rows = [do_row(DO_2022, CONTADOR=str(i), DTOBITO="01012025", CAUSABAS=cb)
            for i, cb in enumerate(["I489", "A979", "J189", "R65", "XXXX"])]
    n = convert.dbf_to_parquet(make_dbf("d.dbf", DO_2022, rows), built / "DOAC2025.parquet", origin="DOAC2025.dbc")
    s.record(p, n, s.publish(p, built))
    return s


def test_view_without_sigtap(store):
    con = query.connect(store)
    names = set(query.views(con))
    assert "cid10_sim" in names and "cid10" not in names  # built in; SIGTAP's cid10 needs a fetch
    assert con.execute("SELECT typeof(codigo), typeof(capitulo) FROM cid10_sim LIMIT 1").fetchone() == (
        "VARCHAR", "VARCHAR")
    got = con.execute("""SELECT d.CAUSABAS, c.nome, c.atualizacao FROM sim_do d
                         LEFT JOIN cid10_sim c ON c.codigo = d.CAUSABAS ORDER BY d.CONTADOR""").fetchall()
    assert got == [
        ("I489", "Flutter e fibrilação atrial não especificados", "nova"),
        ("A979", "Dengue, não especificada", "nova"),
        ("J189", "Pneumonia não especificada", None),
        ("R65", "Síndrome de resposta inflamatória sistêmica [SRIS]", "nova"),
        ("XXXX", None, None),
    ]


def test_view_next_to_sigtap(store, tmp_path):
    """SIGTAP's cid10 stays as it was; cid10_sim names the codes it lacks."""
    from test_sigtap import make_zip as sigtap_zip
    from intrepid_datasus import sigtap

    st = sigtap.SigtapStore(store.root)
    z = sigtap_zip(tmp_path / "s.zip", [("0301010064", "CONSULTA")])
    with zipfile.ZipFile(z, "a") as zz:
        zz.writestr("tb_cid_layout.txt", "Coluna,Tamanho,Inicio,Fim,Tipo\nCO_CID,4,1,4,VARCHAR2\n"
                    "NO_CID,100,5,104,VARCHAR2\nTP_SEXO,1,105,105,CHAR\n")
        zz.writestr("tb_cid.txt", ("J189" + "Pneumonia nao especificada".ljust(100) + "I").encode("latin-1"))
    sigtap.import_zip(z, st.dir / "competencia=202512")
    con = query.connect(store)
    assert con.execute("SELECT codigo, nome FROM cid10").fetchall() == [("J189", "Pneumonia nao especificada")]
    got = con.execute("""SELECT d.CAUSABAS, COALESCE(c.nome, s.nome) FROM sim_do d
                         LEFT JOIN cid10 c ON c.codigo = d.CAUSABAS
                         LEFT JOIN cid10_sim s ON s.codigo = d.CAUSABAS
                         WHERE d.CAUSABAS IN ('J189', 'I489') ORDER BY 1""").fetchall()
    assert got == [("I489", "Flutter e fibrilação atrial não especificados"), ("J189", "Pneumonia nao especificada")]
