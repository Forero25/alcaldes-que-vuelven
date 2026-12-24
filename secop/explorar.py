"""Exploración puntual de nombres de entidades y municipios en SECOP Integrado (solo agregados, sin contratistas)."""
import json, pathlib, sys
sys.path.insert(0, "secop")
from agregar import get, SECOP

q = {}
def g(nombre, params):
    try:
        q[nombre] = get(f"/resource/{SECOP}.json", params)
    except Exception as e:  # noqa: BLE001
        q[nombre] = str(e)

g("secopi_alcald_2016", {"$select": "nombre_de_la_entidad, departamento_entidad, municipio_entidad, nivel_entidad, count(*) as n", "$where": "origen='SECOPI' AND date_extract_y(fecha_de_firma_del_contrato)=2016 AND upper(nombre_de_la_entidad) like '%ALCALD%'", "$group": "nombre_de_la_entidad, departamento_entidad, municipio_entidad, nivel_entidad", "$order": "n DESC", "$limit": 60})
g("secopi_nivel_2016", {"$select": "nivel_entidad, count(*) as n", "$where": "origen='SECOPI' AND date_extract_y(fecha_de_firma_del_contrato)=2016", "$group": "nivel_entidad"})
g("secopi_muni_2016", {"$select": "municipio_entidad, count(*) as n", "$where": "origen='SECOPI' AND date_extract_y(fecha_de_firma_del_contrato)=2016", "$group": "municipio_entidad", "$order": "n DESC", "$limit": 30})
g("secopi_estados_2016", {"$select": "estado_del_proceso, count(*) as n", "$where": "origen='SECOPI' AND date_extract_y(fecha_de_firma_del_contrato)=2016", "$group": "estado_del_proceso", "$order": "n DESC", "$limit": 30})
g("secopii_nodefinido_2024", {"$select": "nombre_de_la_entidad, departamento_entidad, count(*) as n", "$where": "origen='SECOPII' AND date_extract_y(fecha_de_firma_del_contrato)=2024 AND municipio_entidad='No Definido' AND upper(nombre_de_la_entidad) like '%ALCALD%'", "$group": "nombre_de_la_entidad, departamento_entidad", "$order": "n DESC", "$limit": 30})
g("secopi_por_anio", {"$select": "date_extract_y(fecha_de_firma_del_contrato) as anio, count(*) as n", "$where": "origen='SECOPI' AND upper(nombre_de_la_entidad) like '%ALCALD%'", "$group": "anio", "$order": "anio"})
pathlib.Path("secop/explorar.json").write_text(json.dumps(q, ensure_ascii=False, indent=1), encoding="utf-8")
print("ok")
