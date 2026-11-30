"""Busca en datos.gov.co los conjuntos de SECOP y describe los candidatos, sin guardar filas.

Las filas de SECOP traen nombres y documentos de contratistas: aquí solo se guardan esquemas, conteos y valores
de columnas categóricas.
"""
import json
import pathlib
import time
import urllib.parse
import urllib.request

BASE = "https://www.datos.gov.co"
UA = {"User-Agent": "alcaldes-que-vuelven (github.com/Forero25/alcaldes-que-vuelven)"}


def get(path, params=None, timeout=300):
    url = f"{BASE}{path}" + ("?" + urllib.parse.urlencode(params) if params else "")
    t0 = time.time()
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return json.loads(r.read()), round(time.time() - t0, 1)


catalogo, _ = get("/api/catalog/v1", {"q": "SECOP", "limit": 60, "only": "datasets"})
candidatos = [{"id": r["resource"]["id"], "nombre": r["resource"]["name"], "filas_actualizadas": r["resource"].get("data_updated_at")}
              for r in catalogo["results"]]
salida = {"catalogo": candidatos, "conjuntos": {}}
for c in candidatos:
    n = c["nombre"].lower()
    if not any(k in n for k in ("integrado", "secop i ", "secop i -", "procesos de compra", "contratos electr")):
        continue
    try:
        meta, _ = get(f"/api/views/{c['id']}.json")
        cols = [{"campo": x["fieldName"], "nombre": x["name"], "tipo": x["dataTypeName"]} for x in meta["columns"]]
        info = {"nombre": meta["name"], "licencia": (meta.get("license") or {}).get("name"), "columnas": cols, "valores": {}}
        campos = {x["campo"] for x in cols}
        for campo in campos:
            if any(k in campo for k in ("nivel", "orden", "modalidad", "tipo_de_contrato", "origen", "estado", "rama", "centraliz")):
                try:
                    v, s = get(f"/resource/{c['id']}.json", {"$select": f"{campo}, count(*) as n", "$group": campo, "$order": "n DESC", "$limit": 30})
                    info["valores"][campo] = v
                except Exception as e:  # noqa: BLE001
                    info["valores"][campo] = str(e)
        fechas = [x["campo"] for x in cols if x["tipo"] == "calendar_date" and "firma" in x["campo"]]
        if fechas:
            v, s = get(f"/resource/{c['id']}.json", {"$select": f"date_extract_y({fechas[0]}) as anio, count(*) as n", "$group": "anio", "$order": "anio"})
            info["por_anio"], info["campo_fecha"], info["segundos_por_anio"] = v, fechas[0], s
        salida["conjuntos"][c["id"]] = info
    except Exception as e:  # noqa: BLE001
        salida["conjuntos"][c["id"]] = {"error": str(e)}
pathlib.Path("secop").mkdir(exist_ok=True)
pathlib.Path("secop/descubrimiento.json").write_text(json.dumps(salida, ensure_ascii=False, indent=1))
print(json.dumps([(k, v.get("nombre"), len(v.get("columnas", []))) for k, v in salida["conjuntos"].items()], ensure_ascii=False))
