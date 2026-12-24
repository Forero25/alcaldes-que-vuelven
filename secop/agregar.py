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
import datetime as dt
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
# Hasta el año en curso (hora de Bogotá): con el rango fijo, desde enero de 2027 el año en curso no se pediría y
# 2026, ya completo, se seguiría tratando como el año incompleto.
HOY = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=5)).date()
ANIOS = range(2012, HOY.year + 1)
NO_CONTRATO = ["Convocado", "Borrador", "Cancelado", "Descartado", "Desierto", "Terminado Anormalmente después de Convocado",
               "Rechazado", "No Adjudicado", "Expresión de Interés", "Abierto", "Presentación de oferta", "Evaluación"]
# En SECOP I los nombres llevan el departamento delante ("ANTIOQUIA - ALCALDÍA MUNICIPIO DE BELLO").
# Se excluyen las alcaldías locales de Bogotá, las secretarías y los fondos de desarrollo local.
DONDE = ("(upper(nivel_entidad) = 'TERRITORIAL')"
         " AND (upper(nombre_de_la_entidad) like '%ALCALD%' OR upper(nombre_de_la_entidad) like 'MUNICIPIO%' OR upper(nombre_de_la_entidad) like '%- MUNICIPIO%')"
         " AND NOT (upper(nombre_de_la_entidad) like '%LOCAL%' OR upper(nombre_de_la_entidad) like '%SECRETAR%' OR upper(nombre_de_la_entidad) like '%FONDO%')"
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
    """(departamento, municipio) normalizados -> código DIVIPOLA del DANE (datos/divipola.csv)."""
    mapa = {}
    with open("datos/divipola.csv", encoding="utf-8") as fh:
        for f in csv.DictReader(fh):
            mapa[(norm(f["departamento"]), norm(f["municipio"]))] = int(f["codmpio"])
    return mapa, "datos/divipola.csv"


class Divipola:
    """Asigna códigos DIVIPOLA a pares (departamento, municipio) de SECOP, con el nombre de la entidad de respaldo."""

    def __init__(self, mapa: dict):
        self.mapa = mapa
        self.dptos = sorted({d for d, _ in mapa})
        self.cache: dict = {}

    def dpto(self, nombre: str) -> str | None:
        d = norm(nombre).replace("DISTRITO CAPITAL DE ", "").replace("ARCHIPIELAGO DE ", "")
        if not d or d == "NO DEFINIDO":
            return None
        cands = [x for x in self.dptos if x == d]
        if not cands:  # primero por prefijo ("VALLE" con "VALLE DEL CAUCA"); solo si no hay, por contenido
            cands = [x for x in self.dptos if len(x) >= 4 and (x.startswith(d) or d.startswith(x))]
        if not cands:
            cands = [x for x in self.dptos if len(x) >= 4 and (d in x or x in d)]
        return max(cands, key=len) if len(cands) >= 1 and len({self.mapa_codigo_dpto(x) for x in cands}) == 1 else None

    def mapa_codigo_dpto(self, d: str) -> int:
        return next(v // 1000 for (dd, _), v in self.mapa.items() if dd == d)

    def __call__(self, dpto: str, mpio: str, entidad: str) -> int | None:
        k = (dpto, mpio, entidad)
        if k not in self.cache:
            self.cache[k] = self._buscar(dpto, mpio, entidad)
        return self.cache[k]

    def _buscar(self, dpto, mpio, entidad):
        d = self.dpto(dpto)
        if d is None:
            return None
        cod = self.mapa_codigo_dpto(d)
        muni = {m: v for (dd, m), v in self.mapa.items() if v // 1000 == cod}
        m = norm(mpio)
        if m in muni:
            return muni[m]
        if m and m != "NO DEFINIDO":
            c = {v for k, v in muni.items() if k.startswith(m) or m.startswith(k) or f" {k}" in f" {m}" or f" {m}" in f" {k}"}
            if len(c) == 1:
                return c.pop()
        # Respaldo: el municipio dentro del nombre de la entidad (el más largo que aparezca como palabra completa).
        e = f" {norm(entidad)} "
        hallados = sorted([(len(k), v) for k, v in muni.items() if f" {k} " in e], reverse=True)
        if hallados and (len(hallados) == 1 or hallados[0][0] > hallados[1][0]):
            return hallados[0][1]
        return None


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
    codigo = Divipola(mapa)
    print("DIVIPOLA", id_divipola, len(mapa), flush=True)
    filas, prov, sin_codigo = [], [], {}
    for a in ANIOS:
        where = f"{DONDE} AND date_extract_y(fecha_de_firma_del_contrato) = {a}"
        g = paginar({"$select": "departamento_entidad, municipio_entidad, nombre_de_la_entidad, origen, modalidad_de_contrataci_n, tipo_de_contrato, count(*) as contratos, sum(valor_contrato) as valor",
                     "$where": where, "$group": "departamento_entidad, municipio_entidad, nombre_de_la_entidad, origen, modalidad_de_contrataci_n, tipo_de_contrato",
                     "$order": "departamento_entidad, municipio_entidad, nombre_de_la_entidad, origen, modalidad_de_contrataci_n, tipo_de_contrato"})
        for f in g:
            c = codigo(f.get("departamento_entidad"), f.get("municipio_entidad"), f.get("nombre_de_la_entidad"))
            if c is None:
                k = f"{f.get('departamento_entidad')} | {f.get('municipio_entidad')} | {f.get('nombre_de_la_entidad')}"
                sin_codigo[k] = sin_codigo.get(k, 0) + int(f["contratos"])
                continue
            filas.append({"codmpio": c, "anio": a, "origen": f.get("origen"), "modalidad": f.get("modalidad_de_contrataci_n"),
                          "tipo": f.get("tipo_de_contrato"), "contratos": int(f["contratos"]), "valor": float(f.get("valor") or 0)})
        try:
            p = paginar({"$select": "departamento_entidad, municipio_entidad, nombre_de_la_entidad, count(distinct documento_proveedor) as proveedores",
                         "$where": where, "$group": "departamento_entidad, municipio_entidad, nombre_de_la_entidad", "$order": "departamento_entidad, municipio_entidad, nombre_de_la_entidad"})
            for f in p:
                c = codigo(f.get("departamento_entidad"), f.get("municipio_entidad"), f.get("nombre_de_la_entidad"))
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
        acum = {}
        for f in prov:
            acum[(f["codmpio"], f["anio"])] = acum.get((f["codmpio"], f["anio"]), 0) + f["proveedores"]
        prov = [{"codmpio": k[0], "anio": k[1], "proveedores": v} for k, v in sorted(acum.items())]
        with open(out / "secop_proveedores.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(prov[0].keys()))
            w.writeheader(); w.writerows(prov)
    total = sum(f["contratos"] for f in filas)
    perdidos = sum(sin_codigo.values())
    control = {"fuente": "SECOP Integrado (rpmr-utcd), datos.gov.co, CC BY-SA 4.0", "divipola": id_divipola,
               "contratos_con_codigo": total, "contratos_sin_codigo": perdidos, "pct_sin_codigo": round(perdidos / max(total + perdidos, 1), 5),
               "principales_sin_codigo": sorted(sin_codigo.items(), key=lambda x: -x[1])[:40], "segundos": round(time.time() - t0),
               "fecha_descarga": HOY.isoformat()}
    (out / "secop_control.json").write_text(json.dumps(control, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in control.items() if k != "principales_sin_codigo"}, ensure_ascii=False))
    if control["pct_sin_codigo"] > 0.05:
        sys.exit("Más del 5 % de los contratos no se pudo asignar a un municipio: revisar el cruce de nombres")


if __name__ == "__main__":
    main()
