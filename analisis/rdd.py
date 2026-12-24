"""Regresión discontinua: ¿contratan distinto los alcaldes que vuelven al cargo?

Unidad: municipio × elección (2015, 2019, 2023) en la que, entre los dos más votados, uno ya había sido alcalde y
el otro no. Variable de asignación: margen del exalcalde (positivo si ganó). Tratamiento: ganó el exalcalde.
Resultados: la contratación de la alcaldía durante el periodo de gobierno siguiente (SECOP I y II).

Estimación (Calonico, Cattaneo y Titiunik, 2014): polinomio local lineal, núcleo triangular, ancho de banda
óptimo para el error cuadrático medio, intervalo robusto con corrección de sesgo, errores agrupados por municipio
(un municipio puede aparecer en varias elecciones) y efectos fijos de elección como covariables.

Validaciones: densidad del margen en el corte (Cattaneo, Jansson y Ma), balance de características previas,
cortes falsos, sensibilidad al ancho de banda y prueba de la "dona" (sin las elecciones más apretadas).
"""
from __future__ import annotations

import json
import pathlib

import numpy as np
import pandas as pd
from rdrobust import rdbwselect, rdrobust

ANIOS = (2015, 2019, 2023)


def efectos_fijos(d: pd.DataFrame) -> np.ndarray | None:
    anios = sorted(d.ano.unique())
    if len(anios) < 2:
        return None
    return np.column_stack([(d.ano == a).astype(float) for a in anios[1:]])


def estimar(d: pd.DataFrame, y: str, h: float | None = None, corte: float = 0.0, dona: float = 0.0) -> dict | None:
    """Efecto en el corte de `y`; devuelve estimación convencional, intervalo robusto y tamaños."""
    d = d[d[y].notna()].copy()
    if dona > 0:
        d = d[(d.margen_exalcalde - corte).abs() >= dona]
    if len(d) < 40 or (d.margen_exalcalde >= corte).sum() < 15 or (d.margen_exalcalde < corte).sum() < 15:
        return None
    kw = dict(c=corte, p=1, kernel="triangular", cluster=d.codmpio.to_numpy(), vce="cr1")
    cov = efectos_fijos(d)
    if cov is not None:
        kw["covs"] = cov
    if h is not None:
        kw["h"] = h
    r = rdrobust(d[y].to_numpy(float), d.margen_exalcalde.to_numpy(float), **kw)
    coef = float(np.asarray(r.coef).ravel()[0])
    ic = np.asarray(r.ci)[2]  # fila "Robust"
    p = float(np.asarray(r.pv).ravel()[2])
    hh = float(np.asarray(r.bws).ravel()[0])
    n = np.asarray(r.N_h).ravel()
    return {"efecto": round(coef, 5), "ic95_robusto": [round(float(ic[0]), 5), round(float(ic[1]), 5)], "p_robusto": round(p, 4),
            "ancho": round(hh, 4), "n_izquierda": int(n[0]), "n_derecha": int(n[1])}


def media_en_el_corte(d: pd.DataFrame, y: str, h: float) -> float:
    """Promedio del resultado entre los que el exalcalde perdió por poco (lado izquierdo, dentro del ancho)."""
    v = d[(d.margen_exalcalde < 0) & (d.margen_exalcalde > -h)][y].dropna()
    return round(float(v.mean()), 5) if len(v) else float("nan")


def binned(d: pd.DataFrame, y: str, ancho: float = 0.02, rango: float = 0.3) -> list[dict]:
    """Promedios por tramos del margen, para la gráfica de la discontinuidad."""
    e = d[(d.margen_exalcalde.abs() <= rango) & d[y].notna()].copy()
    e["tramo"] = np.floor(e.margen_exalcalde / ancho) * ancho + ancho / 2
    g = e.groupby("tramo")[y].agg(["mean", "size"]).reset_index()
    return [{"x": round(float(a), 4), "y": round(float(b), 5), "n": int(n)} for a, b, n in g.to_numpy()]


def densidad(d: pd.DataFrame) -> dict:
    from rddensity import rddensity
    r = rddensity(X=d.margen_exalcalde.to_numpy(float), c=0)
    return {"p_valor": round(float(r.test["p_jk"]), 4), "n_izquierda": int((d.margen_exalcalde < 0).sum()), "n_derecha": int((d.margen_exalcalde >= 0).sum())}


def analizar(panel: pd.DataFrame, resultados: dict[str, str], previas: dict[str, str]) -> dict:
    out = {"n_duelos": int(len(panel)), "por_eleccion": panel.groupby("ano").size().astype(int).to_dict(),
           "gano_exalcalde": round(float(panel.gano_exalcalde.mean()), 4), "densidad": densidad(panel),
           "principal": {}, "balance": {}, "sensibilidad": {}, "cortes_falsos": {}, "dona": {}, "graficas": {}}
    for y, nombre in resultados.items():
        r = estimar(panel, y)
        if r is None:
            continue
        r["nombre"], r["media_izquierda"] = nombre, media_en_el_corte(panel, y, r["ancho"])
        r["n_con_dato"] = int(panel[y].notna().sum())
        out["principal"][y] = r
        h = r["ancho"]
        out["sensibilidad"][y] = [{"factor": f, **(estimar(panel, y, h=h * f) or {})} for f in (0.5, 0.75, 1.25, 1.5, 2.0)]
        out["cortes_falsos"][y] = [{"corte": c, **(estimar(panel[(panel.margen_exalcalde > 0) == (c > 0)], y, corte=c) or {})} for c in (-0.10, -0.05, 0.05, 0.10)]
        out["dona"][y] = [{"dona": dn, **(estimar(panel, y, dona=dn) or {})} for dn in (0.005, 0.01)]
        out["graficas"][y] = binned(panel, y)
    for x, nombre in previas.items():
        r = estimar(panel, x)
        if r is not None:
            r["nombre"] = nombre
            out["balance"][x] = r
    return out


def guardar(out: dict, ruta="publicado/rdd.json"):
    pathlib.Path(ruta).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(ruta).write_text(json.dumps(out, ensure_ascii=False, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)), encoding="utf-8")
