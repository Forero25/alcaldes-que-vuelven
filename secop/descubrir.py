"""Busca en datos.gov.co los conjuntos de SECOP y describe los candidatos, sin guardar filas.

Las filas de SECOP traen nombres y documentos de contratistas y de funcionarios: aquí solo se guardan esquemas,
conteos y valores de columnas categóricas. Una columna con datos de personas (nombre, documento, ordenador del gasto
o de pago, contratista, proveedor, representante legal, contacto) nunca se resume aunque su nombre también coincida
con una palabra categórica. Antes el filtro buscaba solo «orden», «origen», «estado»... y por eso «nombre_ordenador_del_gasto»
y «n_mero_de_documento_ordenador_del_gasto» de SECOP II terminaron con sus 30 valores más frecuentes en el JSON publicado.
"""
import json
import pathlib
import time
import unicodedata
import urllib.parse
import urllib.request

BASE = "https://www.datos.gov.co"
UA = {"User-Agent": "alcaldes-que-vuelven (github.com/Forero25/alcaldes-que-vuelven)"}
SALIDA = pathlib.Path("secop/descubrimiento.json")

# Conjuntos que interesan: SECOP Integrado, SECOP I y los contratos electrónicos de SECOP II.
CLAVES_CONJUNTO = ("integrado", "secop i ", "secop i -", "procesos de compra", "contratos electr")
# Columnas categóricas cuyos valores más frecuentes sí se resumen.
CLAVES_CATEGORICAS = ("nivel", "orden", "modalidad", "tipo_de_contrato", "origen", "estado", "rama", "centraliz")
# Marcas de columnas con datos de personas: nunca se resumen.
CLAVES_PERSONALES = ("nombre", "documento", "identificaci", "cedula", "nit", "ordenador", "contratista", "proveedor",
                     "representante", "correo", "email", "telefono", "direccion", "supervisor", "cargo")


def get(path, params=None, timeout=300):
    url = f"{BASE}{path}" + ("?" + urllib.parse.urlencode(params) if params else "")
    t0 = time.time()
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return json.loads(r.read()), round(time.time() - t0, 1)


def _sin_tildes(texto):
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


def es_candidato(nombre):
    """True si el nombre del conjunto corresponde a SECOP Integrado, SECOP I o contratos de SECOP II."""
    return any(k in nombre.lower() for k in CLAVES_CONJUNTO)


def es_personal(campo):
    """True si la columna puede traer nombres, documentos o datos de contacto de una persona."""
    c = _sin_tildes(campo)
    return any(k in c for k in CLAVES_PERSONALES)


def es_categorica(campo):
    """True si se pueden publicar los valores más frecuentes de la columna."""
    return not es_personal(campo) and any(k in _sin_tildes(campo) for k in CLAVES_CATEGORICAS)


def describir(id_, get=get):
    """Esquema, licencia, valores de las columnas categóricas y conteo por año de firma de un conjunto."""
    meta, _ = get(f"/api/views/{id_}.json")
    cols = [{"campo": x["fieldName"], "nombre": x["name"], "tipo": x["dataTypeName"]} for x in meta["columns"]]
    info = {"nombre": meta["name"], "licencia": (meta.get("license") or {}).get("name"), "columnas": cols, "valores": {}}
    for campo in sorted({x["campo"] for x in cols if es_categorica(x["campo"])}):
        try:
            v, _ = get(f"/resource/{id_}.json", {"$select": f"{campo}, count(*) as n", "$group": campo, "$order": "n DESC", "$limit": 30})
            info["valores"][campo] = v
        except Exception as e:  # noqa: BLE001
            info["valores"][campo] = str(e)
    fechas = [x["campo"] for x in cols if x["tipo"] == "calendar_date" and "firma" in x["campo"]]
    if fechas:
        v, s = get(f"/resource/{id_}.json", {"$select": f"date_extract_y({fechas[0]}) as anio, count(*) as n", "$group": "anio", "$order": "anio"})
        info["por_anio"], info["campo_fecha"], info["segundos_por_anio"] = v, fechas[0], s
    return info


def depurar(salida):
    """Quita de un descubrimiento ya guardado los valores de columnas que no son categóricas publicables."""
    for info in salida.get("conjuntos", {}).values():
        if "valores" in info:
            info["valores"] = {c: v for c, v in info["valores"].items() if es_categorica(c)}
    return salida


def main(get=get, salida=SALIDA):
    catalogo, _ = get("/api/catalog/v1", {"q": "SECOP", "limit": 60, "only": "datasets"})
    candidatos = [{"id": r["resource"]["id"], "nombre": r["resource"]["name"], "filas_actualizadas": r["resource"].get("data_updated_at")}
                  for r in catalogo["results"]]
    resultado = {"catalogo": candidatos, "conjuntos": {}}
    for c in candidatos:
        if not es_candidato(c["nombre"]):
            continue
        try:
            resultado["conjuntos"][c["id"]] = describir(c["id"], get)
        except Exception as e:  # noqa: BLE001
            resultado["conjuntos"][c["id"]] = {"error": str(e)}
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps([(k, v.get("nombre"), len(v.get("columnas", []))) for k, v in resultado["conjuntos"].items()], ensure_ascii=False))
    return resultado


if __name__ == "__main__":
    main()
