"""Pruebas del descubrimiento de SECOP (secop/descubrir.py) con una API falsa, sin red."""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "secop"))
import descubrir as de

RAIZ = pathlib.Path(__file__).resolve().parents[1]


def test_columnas_de_personas_nunca_se_resumen():
    for campo in ["nombre_ordenador_del_gasto", "n_mero_de_documento_ordenador_del_gasto", "tipo_de_documento_ordenador_de_pago",
                  "cargo_del_ordenador_del_gasto", "documento_proveedor", "nombre_representante_legal", "nit_entidad",
                  "identificaci_n_del_contratista", "correo_electr_nico", "estado_del_contratista"]:
        assert de.es_personal(campo) and not de.es_categorica(campo), campo


def test_columnas_categoricas_si_se_resumen():
    for campo in ["nivel_entidad", "orden_entidad", "orden", "modalidad_de_contrataci_n", "tipo_de_contrato",
                  "origen_de_los_recursos", "estado_contrato", "rama", "entidad_centralizada"]:
        assert de.es_categorica(campo), campo
    assert not de.es_categorica("valor_del_contrato") and not de.es_categorica("fecha_de_firma")


def test_conjuntos_candidatos():
    assert de.es_candidato("SECOP Integrado") and de.es_candidato("SECOP II - Contratos Electrónicos")
    assert de.es_candidato("SECOP I - Procesos de Compra Pública")
    assert not de.es_candidato("Tienda Virtual del Estado Colombiano - Consolidado")


def api_falsa():
    """Catálogo con un conjunto que interesa y uno que no; el que interesa tiene columnas personales y categóricas."""
    pedidos = []
    columnas = [("nombre_ordenador_del_gasto", "text"), ("n_mero_de_documento_ordenador_del_gasto", "text"),
                ("estado_contrato", "text"), ("orden", "text"), ("fecha_de_firma", "calendar_date"), ("valor_del_contrato", "number")]

    def get(path, params=None):
        pedidos.append((path, params))
        if path == "/api/catalog/v1":
            return {"results": [{"resource": {"id": "aaaa-1111", "name": "SECOP II - Contratos Electrónicos"}},
                                {"resource": {"id": "bbbb-2222", "name": "Tienda Virtual del Estado"}}]}, 0.1
        if path == "/api/views/aaaa-1111.json":
            return {"name": "SECOP II - Contratos Electrónicos", "license": {"name": "Public Domain"},
                    "columns": [{"fieldName": c, "name": c, "dataTypeName": t} for c, t in columnas]}, 0.1
        if params and "anio" in params["$select"]:
            return [{"anio": "2024", "n": "10"}], 0.5
        campo = params["$group"]
        return [{campo: "Valor A", "n": "7"}, {campo: "Valor B", "n": "3"}], 0.2

    get.pedidos = pedidos
    return get


def test_main_no_consulta_ni_guarda_columnas_personales(tmp_path):
    get = api_falsa()
    salida = tmp_path / "descubrimiento.json"
    r = de.main(get=get, salida=salida)
    assert list(r["conjuntos"]) == ["aaaa-1111"]          # el conjunto que no interesa ni se describe
    info = json.loads(salida.read_text(encoding="utf-8"))["conjuntos"]["aaaa-1111"]
    assert sorted(info["valores"]) == ["estado_contrato", "orden"]
    assert info["campo_fecha"] == "fecha_de_firma" and info["por_anio"] == [{"anio": "2024", "n": "10"}]
    consultados = " ".join(p["$select"] for _, p in get.pedidos if p and "$select" in p)
    assert "ordenador" not in consultados                  # ni siquiera se le piden a la API


def test_error_en_un_conjunto_no_tumba_la_corrida(tmp_path):
    def get(path, params=None):
        if path == "/api/catalog/v1":
            return {"results": [{"resource": {"id": "cccc-3333", "name": "SECOP Integrado"}}]}, 0.1
        raise TimeoutError("datos.gov.co no respondió")
    r = de.main(get=get, salida=tmp_path / "d.json")
    assert "no respondió" in r["conjuntos"]["cccc-3333"]["error"]


def test_depurar_quita_lo_personal_de_un_descubrimiento_viejo():
    viejo = {"conjuntos": {"x": {"valores": {"orden": [1], "nombre_ordenador_del_gasto": [2]}}, "y": {"error": "e"}}}
    assert de.depurar(viejo)["conjuntos"]["x"]["valores"] == {"orden": [1]}


def test_el_descubrimiento_publicado_no_trae_columnas_personales():
    publicado = json.loads((RAIZ / "secop" / "descubrimiento.json").read_text(encoding="utf-8"))
    for id_, info in publicado["conjuntos"].items():
        for campo in info.get("valores", {}):
            assert de.es_categorica(campo), (id_, campo)
