"""SISAB report client: page parsing, CSV parsing and request building (no network)."""
import pandas as pd
import pytest
from typer.testing import CliRunner

from intrepid_datasus import sisab
from intrepid_datasus.cli import app

PAGE = """<html><body>
<form id="j_idt17" name="j_idt17" method="post" action="/other.xhtml"><input type="hidden" name="j_idt17" /></form>
<form id="j_idt44" name="j_idt44" method="post" action="/paginas/x/RelSauProducao.xhtml;jsessionid=abc&amp;x=1">
<select id="unidGeo" name="unidGeo"><option value="brasil">Brasil</option><option value="estado">Estado</option></select>
<select name="j_idt76" multiple="multiple"><option value="202402">FEV/2024</option><option value="202401">JAN/2024</option></select>
<select name="j_idt89" multiple="multiple"><option value="eq-esf">Eq. de Sa&uacute;de da Fam&iacute;lia</option></select>
<select id="sexo" name="sexo" multiple="multiple"><option value="0">Masculino</option><option value="1">Feminino</option></select>
<label for="cid-F32-1"> <input type="checkbox" onclick="addCid('F32-1')" id="cid-F32-1" name="cid-F32-1" /> CID (F32) Episódios Depressivos
</label>
<label for="cid-P76-4"> <input type="checkbox" onclick="addCid('P76-4')" id="cid-P76-4" name="cid-P76-4" /> CIAP (P76) Perturbações Depressivas
</label>
<input type="checkbox" onclick="addSigtap('0301010064')" id="sigtap-0301010064" /> CONSULTA MEDICA
<input id="verTela" type="submit" name="verTela" value="Ver em tela" />
<a href="#" onclick="mojarra.jsfcljs(document.getElementById('j_idt44'),{'j_idt189':'j_idt189'},'');return false">Excel</a>
<a href="#" onclick="mojarra.jsfcljs(document.getElementById('j_idt44'),{'j_idt192':'j_idt192'},'');return false">Csv</a>
</form>
<input type="hidden" name="javax.faces.ViewState" id="javax.faces.ViewState" value="123:456" />
</body></html>"""

CSV = """Secretaria de Atenção Primária à Saúde - SAPS/MS
Dados sujeitos à alteração
---Descrição dos Filtros Utilizados---
"Competência: JAN/2024, FEV/2024."
Tipo de Produção: Atendimento Individual.


Uf;Ibge;Municipio;JAN/2024;FEV/2024;
SP;355030;SÃO PAULO;448.009;930.309;
RJ;330455;RIO DE JANEIRO;1;-;


Fonte: Sistema de Informação em Saúde para a Atenção Básica - SISAB;
Dado gerado em: 16 de Dezembro de 2026 - 14:25h
"""


@pytest.fixture
def form():
    return sisab.parse_form(PAGE)


def test_parse_form(form):
    assert form.form_id == "j_idt44"
    assert form.action == "/paginas/x/RelSauProducao.xhtml;jsessionid=abc&x=1"
    assert form.view_state == "123:456"
    assert (form.month_field, form.team_field) == ("j_idt76", "j_idt89")
    assert form.export == {"excel": "j_idt189", "csv": "j_idt192"}
    assert form.months == [202401, 202402]
    assert form.selects["j_idt89"] == [("eq-esf", "Eq. de Saúde da Família")]
    assert form.codes["cid"] == [("F32-1", "CID (F32) Episódios Depressivos"),
                                 ("P76-4", "CIAP (P76) Perturbações Depressivas")]
    assert form.codes["sigtap"] == [("0301010064", "CONSULTA MEDICA")]


@pytest.mark.parametrize("remove, msg", [
    ('name="verTela"', "Report form not found"),
    ('name="javax.faces.ViewState"', "ViewState"),
    ('<option value="202402">FEV/2024</option><option value="202401">JAN/2024</option>', "month or team"),
    ('<option value="eq-esf">', "month or team"),
    (">Csv</a>", "CSV export link"),
])
def test_parse_form_refuses_changed_site(remove, msg):
    """Each piece the client relies on, removed from the page, stops it with a clear error."""
    assert remove in PAGE
    with pytest.raises(sisab.SisabError, match=msg):
        sisab.parse_form(PAGE.replace(remove, ""))


def test_cid_key():
    assert sisab.cid_key("F32") == "F32-1"
    assert sisab.cid_key("f32.0") == "F320-1"
    assert sisab.cid_key("ciap:P76") == "P76-4"
    assert sisab.cid_key("P76-4") == "P76-4"


def test_parse_csv():
    rep = sisab.parse_csv(CSV)
    assert rep.filters == ["Competência: JAN/2024, FEV/2024.", "Tipo de Produção: Atendimento Individual."]
    assert rep.label_columns == ["Uf", "Ibge", "Municipio"]
    assert rep.table.to_dict("records")[0] == {
        "Uf": "SP", "Ibge": "355030", "Municipio": "SÃO PAULO", "JAN/2024": 448009, "FEV/2024": 930309}
    assert rep.table["FEV/2024"].tolist() == [930309, 0]


def test_parse_csv_two_label_columns():
    text = CSV.replace("Uf;Ibge;Municipio;JAN/2024;FEV/2024;", "Cod Região de Saúde;Região de Saúde;Masculino;")
    text = text.replace("SP;355030;SÃO PAULO;448.009;930.309;", "105;Baixo Acre;21.388;")
    text = text.replace("RJ;330455;RIO DE JANEIRO;1;-;", "168;Alto Acre;3.805;")
    rep = sisab.parse_csv(text)
    assert rep.label_columns == ["Cod Região de Saúde", "Região de Saúde"]
    assert rep.table["Masculino"].tolist() == [21388, 3805]


def test_parse_csv_without_table():
    with pytest.raises(sisab.SisabError):
        sisab.parse_csv("x\n---Descrição---\nCompetência: JAN/2024.\n")


def test_tidy_competencia_columns():
    q = sisab.Query(months=[202401, 202402], row="municipio", col="competencia", producao="atendimento-individual")
    long = sisab.tidy(sisab.parse_csv(CSV), q)
    assert list(long.columns) == ["uf", "ibge", "municipio", "competencia", "quantidade"]
    assert long.iloc[0].to_dict() == {"uf": "SP", "ibge": "355030", "municipio": "SÃO PAULO",
                                      "competencia": 202401, "quantidade": 448009}


def test_validate_sets_production_type():
    q = sisab.Query(months=[202401], cids=["F32"], col="competencia")
    q.validate()
    assert q.producao == "atendimento-individual"


@pytest.mark.parametrize("kw, msg", [
    (dict(col="municipio"), "only be a row"),
    (dict(col="sexo", row="sexo"), "differ"),
    (dict(col="sexo"), "production type"),
    (dict(col="motivo-visita", cids=["F32"]), "different production types"),
    (dict(col="cid", producao="atendimento-individual"), "needs --cid"),
    (dict(col="conduta", producao="procedimento"), "atendimento-individual"),
    (dict(geo="uf"), "needs places"),
    (dict(filters={"nope": ["1"]}), "Unknown filter"),
])
def test_validate_errors(kw, msg):
    with pytest.raises(ValueError, match=msg):
        sisab.Query(months=[202401], **kw).validate()


def test_validate_months_against_form(form):
    with pytest.raises(ValueError, match="not offered"):
        sisab.Query(months=[201901]).validate(form)


def test_form_data(form):
    q = sisab.Query(months=[202401, 202402], row="municipio", col="sexo", geo="municipio",
                    places=["355030"], producao="atendimento-individual",
                    filters={"tipo-equipe": ["eq-esf"]}, cids=["F32", "ciap:P76"], age=(10, 19))
    data = q.form_data(form)
    assert ("unidGeo", "municipio") in data and ("estadoMunicipio", "35") in data
    assert ("municipios", "355030") in data
    assert [v for k, v in data if k == "j_idt76"] == ["202401", "202402"]
    assert ("selectLinha", "MUN.CO_MUNICIPIO_IBGE") in data and ("selectcoluna", "CO_SEXO") in data
    assert ("tpProducao", "4") in data
    assert [v for k, v in data if k == "sexo"] == ["0", "1"]  # the column dimension gets all its values
    assert ("j_idt89", "eq-esf") in data
    assert ("lsCid", "F32-1,P76-4,") in data
    assert ("idadeInicio", "10") in data and ("tpIdade", "ano") in data


def test_form_data_municipalities_of_one_state(form):
    q = sisab.Query(months=[202401], row="municipio", geo="municipio", places=["355030", "330455"])
    with pytest.raises(ValueError, match="one state"):
        q.form_data(form)


def test_split_by_month_and_state():
    q = sisab.Query(months=[202402, 202401], row="municipio", geo="municipio",
                    places=["355030", "330455", "350950"], producao="procedimento")
    parts = sisab.split(q)
    assert [(p.months, p.places) for p in parts] == [
        ([202401], ["355030", "350950"]), ([202402], ["355030", "350950"]),
        ([202401], ["330455"]), ([202402], ["330455"])]
    assert len({p.key() for p in parts}) == 4
    assert len(sisab.split(q, by_month=False)) == 2


def test_fetch_uses_cache(tmp_path):
    q = sisab.Query(months=[202401, 202402], row="municipio", col="competencia", producao="atendimento-individual")
    cache = sisab.Cache(tmp_path)
    for p in sisab.split(q):
        cache.put(p, CSV.encode("latin-1"))

    class NoNetwork:
        def export(self, q):
            raise AssertionError("should not be called")

    df = sisab.fetch(q, cache=cache, client=NoNetwork())
    assert len(df) == 8 and df["quantidade"].sum() == 2 * (448009 + 930309 + 1)


def test_cli_rejects_bad_query(tmp_path):
    r = CliRunner().invoke(app, ["-d", str(tmp_path), "sisab", "fetch", "--from", "2024", "--col", "sexo"])
    assert r.exit_code != 0 and "production type" in r.output


def test_cli_options_lists_dimensions():
    r = CliRunner().invoke(app, ["sisab", "options"])
    assert r.exit_code == 0 and "motivo-visita" in r.output


def _panel(rows):
    return pd.DataFrame(rows, columns=["uf", "ibge", "municipio", "competencia", "quantidade"])


def test_irregular_rules():
    df = _panel([
        # steady town: never flagged
        *[("AC", "1", "STEADY", m, 1000) for m in (202501, 202502, 202503, 202504)],
        # zero in Feb; Mar missing; the change rule does not fire next to them
        ("AC", "2", "GAPS", 202501, 1000), ("AC", "2", "GAPS", 202502, 0), ("AC", "2", "GAPS", 202504, 1000),
        # a dip: Mar falls to 1/4, Apr recovers 4x
        ("AC", "3", "DIP", 202501, 800), ("AC", "3", "DIP", 202502, 800),
        ("AC", "3", "DIP", 202503, 200), ("AC", "3", "DIP", 202504, 800),
        # small town: 10 -> 60 is 6x but below min_volume
        ("AC", "4", "SMALL", 202501, 10), ("AC", "4", "SMALL", 202502, 60),
        ("AC", "4", "SMALL", 202503, 10), ("AC", "4", "SMALL", 202504, 10),
    ])
    f = sisab.irregular(df, ratio=3, min_volume=100)
    got = list(zip(f["municipio"], f["competencia"], f["regra"]))
    assert got == [("GAPS", 202502, "zero"), ("GAPS", 202503, "missing"),
                   ("DIP", 202503, "drop"), ("DIP", 202504, "jump")]
    dip = f[f["regra"] == "drop"].iloc[0]
    assert dip["motivo"] == "MAR/2025: 200, 1/4.0 of FEV/2025 (800; median month 800)"
    assert f[f["regra"] == "missing"].iloc[0]["motivo"] == "MAR/2025: no data returned (median month 1,000)"


def test_irregular_ratio_is_inclusive_and_configurable():
    df = _panel([("AC", "1", "X", 202501, 300), ("AC", "1", "X", 202502, 100)])
    assert sisab.irregular(df, ratio=3)["regra"].tolist() == ["drop"]
    assert sisab.irregular(df, ratio=3.5).empty


def test_cli_irregular(tmp_path):
    rows = [("AC", "120001", "A", m, t, q) for m, q in ((202501, 900), (202502, 100), (202503, 900))
            for t in ("Atendimento Individual",)]
    rows += [("AC", "120001", "A", m, "Visita Domiciliar", 0) for m in (202501, 202502, 202503)]
    path = tmp_path / "f.csv"
    pd.DataFrame(rows, columns=["uf", "ibge", "municipio", "competencia", "tipo_producao", "quantidade"]).to_csv(path, index=False)
    out = tmp_path / "flags.csv"
    r = CliRunner().invoke(app, ["sisab", "irregular", str(path), "-o", str(out)])
    assert r.exit_code == 0, r.output
    assert pd.read_csv(out)["regra"].tolist() == ["drop", "jump"]
    r = CliRunner().invoke(app, ["sisab", "irregular", str(path), "-p", "Visita Domiciliar", "-o", str(out)])
    assert pd.read_csv(out)["regra"].tolist() == ["zero"] * 3


class FakeClient:
    """Answers every part with CSV, after a delay; records how many ran at once."""

    def __init__(self, delay=0.05, fail_on=None):
        import threading

        self.delay, self.fail_on = delay, fail_on
        self.lock = threading.Lock()
        self.running = self.peak = self.calls = 0

    def export(self, q):
        import time

        with self.lock:
            self.calls += 1
            self.running += 1
            self.peak = max(self.peak, self.running)
        try:
            time.sleep(self.delay)
            if q.months == [self.fail_on]:
                raise sisab.SisabError("boom")
            return CSV.encode("latin-1")
        finally:
            with self.lock:
                self.running -= 1


def _year_query():
    return sisab.Query(months=list(range(202401, 202413)), row="municipio", col="competencia",
                       producao="atendimento-individual")


@pytest.mark.parametrize("workers", [1, 2, 4, 8])
def test_fetch_parallel_same_result_and_bounded(tmp_path, workers):
    fake = FakeClient()
    df = sisab.fetch(_year_query(), cache=sisab.Cache(tmp_path), client=fake, workers=workers)
    assert fake.calls == 12 and fake.peak == workers
    seq = sisab.fetch(_year_query(), client=FakeClient(delay=0), workers=1)
    pd.testing.assert_frame_equal(df, seq)  # parts come back in month order whatever finishes first


def test_fetch_parallel_skips_cached_and_keeps_done_parts_on_failure(tmp_path):
    cache = sisab.Cache(tmp_path)
    q = _year_query()
    parts = sisab.split(q)
    cache.put(parts[0], CSV.encode("latin-1"))
    fake = FakeClient(fail_on=202406)
    with pytest.raises(sisab.SisabError):
        sisab.fetch(q, cache=cache, client=fake, workers=2)
    assert fake.calls <= 11  # January came from the cache
    cached = [p.months[0] for p in parts if cache.get(p) is not None]
    assert 202401 in cached and 202406 not in cached and len(cached) >= 5


def test_fetch_workers_limit():
    with pytest.raises(ValueError, match="between 1 and 8"):
        sisab.fetch(_year_query(), client=FakeClient(), workers=9)
