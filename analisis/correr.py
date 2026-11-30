"""Construye el panel y estima la regresión discontinua. Escribe publicado/rdd.json (solo agregados)."""
import json
import pathlib
import sys

import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import panel as pn  # noqa: E402
import rdd  # noqa: E402

RESULTADOS = {
    "pct_directa": "Contratos por contratación directa (%)",
    "pct_prestacion": "Contratos de prestación de servicios (%)",
    "pct_competitiva": "Contratos por modalidades competitivas (%)",
    "contratos_por_mil_electores": "Contratos al año por cada mil electores",
    "proveedores_por_contrato": "Proveedores distintos por contrato",
    "pct_directa_valor": "Valor contratado por contratación directa (%)",
}
PREVIAS = {
    "log_censo": "Tamaño del censo electoral (log)",
    "n_candidatos": "Número de candidatos",
    "participacion": "Votos por candidatos sobre el censo",
    "pct_directa_previo": "Contratación directa en el periodo anterior (%)",
    "pct_prestacion_previo": "Prestación de servicios en el periodo anterior (%)",
    "contratos_por_mil_electores_previo": "Contratos por mil electores en el periodo anterior",
}


def main():
    duelos = pd.read_csv("datos/duelos.csv")
    secop = pd.read_csv("datos/secop_alcaldias.csv")
    ruta_p = pathlib.Path("datos/secop_proveedores.csv")
    prov = pd.read_csv(ruta_p) if ruta_p.exists() else None
    ultimo = int(secop.anio.max()) - 1  # el último año está incompleto
    panel = pn.construir(duelos, secop, prov, ultimo)
    out = rdd.analizar(panel, {k: v for k, v in RESULTADOS.items() if k in panel}, {k: v for k, v in PREVIAS.items() if k in panel})
    out["ultimo_anio_completo"] = ultimo
    out["cobertura"] = {k: int(panel[k].notna().sum()) for k in RESULTADOS if k in panel}
    out["cobertura_por_eleccion"] = panel.assign(con=panel.pct_directa.notna()).groupby("ano").con.agg(["sum", "size"]).astype(int).to_dict("index")
    out["min_contratos"] = pn.MIN_CONTRATOS
    out["descriptivo"] = {
        "exalcalde_gano_pct": round(float(panel.gano_exalcalde.mean()), 4),
        "media_pct_directa": round(float(panel.pct_directa.mean()), 4),
        "media_pct_directa_por_ganador": panel.groupby("gano_exalcalde").pct_directa.mean().round(4).to_dict(),
    }
    rdd.guardar(out)
    print(json.dumps({k: out[k] for k in ("n_duelos", "cobertura", "densidad")}, ensure_ascii=False))
    for k, v in out["principal"].items():
        print(k, v)
    for k, v in out["balance"].items():
        print("balance", k, v["efecto"], v["ic95_robusto"], v["p_robusto"])


if __name__ == "__main__":
    main()
