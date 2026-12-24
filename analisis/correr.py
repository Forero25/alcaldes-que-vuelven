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
    "cambio_pct_directa": "Cambio en contratación directa frente al periodo anterior (puntos)",
    "cambio_pct_prestacion": "Cambio en prestación de servicios frente al periodo anterior (puntos)",
    "cambio_pct_competitiva": "Cambio en modalidades competitivas frente al periodo anterior (puntos)",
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
    ruta_c = pathlib.Path("datos/secop_control.json")
    control = json.loads(ruta_c.read_text(encoding="utf-8")) if ruta_c.exists() else {}
    ultimo = pn.ultimo_anio_completo(secop.anio, control.get("fecha_descarga"))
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
    out["por_eleccion"] = {int(a): rdd.estimar(panel[panel.ano == a], "pct_directa") for a in sorted(panel.ano.unique())}
    m = panel.margen_exalcalde
    tramos = (m[(m.abs() <= 0.3)] // 0.02 * 0.02 + 0.01).round(3)
    out["histograma"] = [{"x": float(k), "n": int(v)} for k, v in tramos.value_counts().sort_index().items()]
    out["elecciones_validas"] = {k: v["validas"] for k, v in json.loads(pathlib.Path("datos/duelos_control.json").read_text(encoding="utf-8"))["elecciones"].items()}
    out["exalcalde_gano_por_eleccion"] = panel.groupby("ano").gano_exalcalde.mean().round(4).to_dict()
    out["censo_mediano"] = float(panel.censo_electoral.median())
    out["duelos_censo_mayor_100mil"] = int((panel.censo_electoral > 100000).sum())
    out["anios_desde_ultimo_mandato_mediana"] = float(panel.anios_desde_ultimo_mandato.median())
    rdd.guardar(out)
    print(json.dumps({k: out[k] for k in ("n_duelos", "cobertura", "densidad")}, ensure_ascii=False))
    for k, v in out["principal"].items():
        print(k, v)
    for k, v in out["balance"].items():
        print("balance", k, v["efecto"], v["ic95_robusto"], v["p_robusto"])


if __name__ == "__main__":
    main()
