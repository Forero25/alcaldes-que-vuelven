"""Contratación de las alcaldías por municipio y año, desde SECOP Integrado (SECOP I y II) en datos.gov.co.

Todo se agrega en el servidor con SoQL (`group by`): no se descargan filas de contratos ni datos de contratistas.
Salidas en datos/:
- secop_alcaldias.csv: municipio (DIVIPOLA) × año × origen × modalidad × tipo de contrato, con contratos y valor.
- secop_proveedores.csv: proveedores distintos por municipio y año (si el servidor admite count(distinct)).
- secop_control.json: cobertura del cruce de nombres de municipio con DIVIPOLA y conteos de control.

Alcaldía = entidad territorial cuyo nombre empieza por "Alcaldía" o "Municipio" (la administración central del
municipio). Se descartan los procesos que no llegaron a contrato (convocados, cancelados, desiertos, etc.).
Licencia de SECOP Integrado: CC BY-SA 4.0 (Colombia Compra Eficiente).
"""
from __future__ import annotations

import csv
import io
import json
import pathlib
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

BASE = "https://www.datos.gov.co"
SECOP = "rpmr-utcd"
UA = {"User-Agent": "alcaldes-que-vuelven (github.com/Forero25/alcaldes-que-vuelven)"}
ANIOS = range(2012, 2027)
NO_CONTRATO = ["Convocado", "Borrador", "Cancelado", "Descartado", "Desierto", "Terminado Anormalmente después de Convocado",
               "Rechazado", "No Adjudicado", "Expresión de Interés", "Abierto", "Presentación de oferta", "Evaluación"]
DONDE = ("(upper(nivel_entidad) = 'TERRITORIAL') AND (upper(nombre_de_la_entidad) like 'ALCALD%' OR upper(nombre_de_la_entidad) like 'MUNICIPIO%')"
         " AND estado_del_proceso NOT IN (" + ", ".join(f"'{e}'" for e in NO_CONTRATO) + ")")


def get(path: str, params: dict | None = None, timeout: int = 600, intentos: int = 4):
    url = f"{BASE}{path}" + ("?" + urllib.parse.urlencode(params) if params else "")
    for i in range(intentos):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return json.loads(r.read())
        except Exception as e:  # noqa: BLE001
            if i == intentos - 1:
                raise
            print("reintento", i + 1, e, flush=True)
            time.sleep(10 * (i + 1))


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().upper()
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"[^A-Z ]", " ", s)
    s = re.sub(r"\b(D C|DC|DISTRITO CAPITAL|DISTRITO TURISTICO Y CULTURAL|DISTRITO ESPECIAL.*|DE INDIAS)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def divipola() -> tuple[dict, str]:
    """(departamento, municipio) normalizados -> código DIVIPOLA, desde el conjunto del DANE en datos.gov.co."""
    cat = get("/api/catalog/v1", {"q": "DIVIPOLA municipios", "limit": 20, "only": "datasets"})
    for r in cat["results"]:
        rid = r["resource"]["id"]
        cols = [c.lower() for c in r["resource"].get("columns_field_name", [])]
        cod = next((c for c in cols if "cod" in c and "mpio" in c), None)
        nom = next((c for c in cols if "nom" in c and "mpio" in c), None)
        dep = next((c for c in cols if "dpto" in c and "nom" in c), None)
        if cod and nom and dep:
            filas = get(f"/resource/{rid}.json", {"$select": f"{dep}, {nom}, {cod}", "$limit": 5000})
            mapa = {}
            for f in filas:
                mapa[(norm(f[dep]), norm(f[nom]))] = int(str(f[cod]).replace(".", "")[-5:])
            if len(mapa) > 1000:
                return mapa, rid
    raise RuntimeError("No se encontró DIVIPOLA en datos.gov.co")


ALIAS_DPTO = {"BOGOTA": "BOGOTA", "SAN ANDRES PROVIDENCIA Y SANTA CATALINA": "ARCHIPIELAGO DE SAN ANDRES PROVIDENCIA Y SANTA CATALINA",
              "SAN ANDRES": "ARCHIPIELAGO DE SAN ANDRES PROVIDENCIA Y SANTA CATALINA", "NORTE SANTANDER": "NORTE DE SANTANDER",
              "VALLE": "VALLE DEL CAUCA", "GUAJIRA": "LA GUAJIRA"}


def codigo(mapa: dict, dpto: str, mpio: str) -> int | None:
    d, m = norm(dpto), norm(mpio)
    d = ALIAS_DPTO.get(d, d)
    if (d, m) in mapa:
        return mapa[(d, m)]
    # Bogotá y otros distritos aparecen con nombres largos
    candidatos = [v for (dd, mm), v in mapa.items() if dd.startswith(d[:6]) and (mm == m or mm.startswith(m) or m.startswith(mm))]
    return candidatos[0] if len(candidatos) == 1 else None


def paginar(params: dict, pagina: int = 50000) -> list[dict]:
    filas, offset = [], 0
    while True:
        p = dict(params, **{"$limit": pagina, "$offset": offset})
        lote = get(f"/resource/{SECOP}.json", p)
        filas += lote
        if len(lote) < pagina:
            return filas
        offset += pagina


def main():
    t0 = time.time()
    mapa, id_divipola = divipola()
    print("DIVIPOLA", id_divipola, len(mapa), flush=True)
    filas, prov, sin_codigo = [], [], {}
    for a in ANIOS:
        where = f"{DONDE} AND date_extract_y(fecha_de_firma_del_contrato) = {a}"
        g = paginar({"$select": "departamento_entidad, municipio_entidad, origen, modalidad_de_contrataci_n, tipo_de_contrato, count(*) as contratos, sum(valor_contrato) as valor",
                     "$where": where, "$group": "departamento_entidad, municipio_entidad, origen, modalidad_de_contrataci_n, tipo_de_contrato",
                     "$order": "departamento_entidad, municipio_entidad, origen, modalidad_de_contrataci_n, tipo_de_contrato"})
        for f in g:
            c = codigo(mapa, f.get("departamento_entidad"), f.get("municipio_entidad"))
            if c is None:
                k = f"{f.get('departamento_entidad')} | {f.get('municipio_entidad')}"
                sin_codigo[k] = sin_codigo.get(k, 0) + int(f["contratos"])
                continue
            filas.append({"codmpio": c, "anio": a, "origen": f.get("origen"), "modalidad": f.get("modalidad_de_contrataci_n"),
                          "tipo": f.get("tipo_de_contrato"), "contratos": int(f["contratos"]), "valor": float(f.get("valor") or 0)})
        try:
            p = paginar({"$select": "departamento_entidad, municipio_entidad, count(distinct documento_proveedor) as proveedores",
                         "$where": where, "$group": "departamento_entidad, municipio_entidad", "$order": "departamento_entidad, municipio_entidad"})
            for f in p:
                c = codigo(mapa, f.get("departamento_entidad"), f.get("municipio_entidad"))
                if c is not None:
                    prov.append({"codmpio": c, "anio": a, "proveedores": int(f["proveedores"])})
        except Exception as e:  # noqa: BLE001
            print("sin proveedores distintos", a, e, flush=True)
        print(a, len(g), "grupos", round(time.time() - t0), "s", flush=True)

    out = pathlib.Path("datos")
    out.mkdir(exist_ok=True)
    with open(out / "secop_alcaldias.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0].keys()))
        w.writeheader(); w.writerows(filas)
    if prov:
        with open(out / "secop_proveedores.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(prov[0].keys()))
            w.writeheader(); w.writerows(prov)
    total = sum(f["contratos"] for f in filas)
    perdidos = sum(sin_codigo.values())
    control = {"fuente": "SECOP Integrado (rpmr-utcd), datos.gov.co, CC BY-SA 4.0", "divipola": id_divipola,
               "contratos_con_codigo": total, "contratos_sin_codigo": perdidos, "pct_sin_codigo": round(perdidos / max(total + perdidos, 1), 5),
               "principales_sin_codigo": sorted(sin_codigo.items(), key=lambda x: -x[1])[:40], "segundos": round(time.time() - t0)}
    (out / "secop_control.json").write_text(json.dumps(control, ensure_ascii=False, indent=1))
    print(json.dumps({k: v for k, v in control.items() if k != "principales_sin_codigo"}, ensure_ascii=False))
    if control["pct_sin_codigo"] > 0.05:
        sys.exit("Más del 5 % de los contratos no se pudo asignar a un municipio: revisar el cruce de nombres")


if __name__ == "__main__":
    main()
