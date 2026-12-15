"""Une los duelos con la contratación de la alcaldía en el periodo de gobierno siguiente y en el anterior.

Periodos: elección de 2015 → 2016-2019; 2019 → 2020-2023; 2023 → 2024 en adelante (hasta el último año completo
disponible). El periodo anterior sirve para comprobar balance: si la elección se decide "al azar" cerca del corte,
la contratación previa no debería saltar.

Resultados (proporciones sobre el número de contratos, menos sensibles a errores de digitación en el valor):
- pct_directa: contratos por contratación directa.
- pct_prestacion: contratos de prestación de servicios.
- pct_competitiva: licitación, selección abreviada, concurso de méritos, mínima cuantía y subasta.
- contratos_por_mil_electores: contratos al año por cada mil personas en el censo electoral.
- proveedores_por_contrato: proveedores distintos por contrato (más bajo = contratos más concentrados).
- pct_directa_valor: parte del valor contratado por contratación directa (secundario: el valor tiene errores).
Un periodo cuenta solo si la alcaldía firmó al menos MIN_CONTRATOS contratos en él.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MIN_CONTRATOS = 30
PERIODOS = {2015: (2016, 2019), 2019: (2020, 2023), 2023: (2024, 2027)}
PREVIOS = {2015: (2012, 2015), 2019: (2016, 2019), 2023: (2020, 2023)}
COMPETITIVAS = ("licitaci", "selecci", "concurso", "minima cuant", "mínima cuant", "subasta")


def ultimo_anio_completo(anios: pd.Series, fecha_descarga: str | None = None, rezago_dias: int = 31) -> int:
    """Último año que se puede tratar como completo.

    Un año cuenta como completo cuando la descarga se hizo al menos `rezago_dias` después de que terminó: los contratos
    firmados a fin de año se registran en SECOP con días de retraso, así que la corrida del 1 de enero todavía no tiene
    diciembre completo. Sin fecha de descarga (archivos anteriores a este cambio) se usa la regla de antes: el último
    año con datos está incompleto."""
    maximo = int(anios.max())
    if not fecha_descarga:
        return maximo - 1
    corte = (pd.Timestamp(fecha_descarga) - pd.Timedelta(days=rezago_dias)).year - 1
    return min(corte, maximo)


def clasificar(secop: pd.DataFrame) -> pd.DataFrame:
    s = secop.copy()
    m = s.modalidad.fillna("").str.lower()
    t = s.tipo.fillna("").str.lower()
    s["directa"] = m.str.contains("directa")
    s["competitiva"] = m.apply(lambda x: any(k in x for k in COMPETITIVAS))
    s["prestacion"] = t.str.startswith("prestaci")
    return s


def por_periodo(secop: pd.DataFrame, prov: pd.DataFrame | None, rangos: dict, ultimo_anio: int) -> pd.DataFrame:
    s = clasificar(secop)
    partes = []
    for eleccion, (a0, a1) in rangos.items():
        a1 = min(a1, ultimo_anio)
        if a1 < a0:
            continue
        x = s[(s.anio >= a0) & (s.anio <= a1)]
        g = x.groupby("codmpio")
        r = pd.DataFrame({
            "contratos": g.contratos.sum(),
            "directa": x[x.directa].groupby("codmpio").contratos.sum(),
            "competitiva": x[x.competitiva].groupby("codmpio").contratos.sum(),
            "prestacion": x[x.prestacion].groupby("codmpio").contratos.sum(),
            "valor": g.valor.sum(),
            "valor_directa": x[x.directa].groupby("codmpio").valor.sum(),
            "anios": a1 - a0 + 1,
        }).fillna(0)
        if prov is not None and len(prov):
            p = prov[(prov.anio >= a0) & (prov.anio <= a1)].groupby("codmpio").proveedores.sum()
            r["proveedores"] = p
        r["ano"] = eleccion
        partes.append(r.reset_index())
    return pd.concat(partes, ignore_index=True)


def indicadores(p: pd.DataFrame, censo: pd.Series | None = None) -> pd.DataFrame:
    ok = p.contratos >= MIN_CONTRATOS
    out = pd.DataFrame({"codmpio": p.codmpio, "ano": p.ano})
    out["pct_directa"] = np.where(ok, p.directa / p.contratos, np.nan)
    out["pct_competitiva"] = np.where(ok, p.competitiva / p.contratos, np.nan)
    out["pct_prestacion"] = np.where(ok, p.prestacion / p.contratos, np.nan)
    out["pct_directa_valor"] = np.where(ok & (p.valor > 0), p.valor_directa / p.valor.where(p.valor > 0), np.nan)
    if "proveedores" in p:
        out["proveedores_por_contrato"] = np.where(ok, p.proveedores / p.contratos, np.nan)
    out["contratos_al_anio"] = np.where(ok, p.contratos / p.anios, np.nan)
    return out


def construir(duelos: pd.DataFrame, secop: pd.DataFrame, prov: pd.DataFrame | None, ultimo_anio: int) -> pd.DataFrame:
    post = indicadores(por_periodo(secop, prov, PERIODOS, ultimo_anio))
    pre = indicadores(por_periodo(secop, prov, PREVIOS, ultimo_anio))
    pre = pre.rename(columns={c: f"{c}_previo" for c in pre.columns if c not in ("codmpio", "ano")})
    d = duelos.merge(post, on=["codmpio", "ano"], how="left").merge(pre, on=["codmpio", "ano"], how="left")
    d["contratos_por_mil_electores"] = d.contratos_al_anio / d.censo_electoral * 1000
    d["contratos_por_mil_electores_previo"] = d.contratos_al_anio_previo / d.censo_electoral * 1000
    # Diferencia en discontinuidades: el cambio frente al periodo anterior quita las diferencias permanentes
    # entre municipios y hace la estimación más precisa.
    for k in ("pct_directa", "pct_prestacion", "pct_competitiva"):
        d[f"cambio_{k}"] = d[k] - d[f"{k}_previo"]
    d["log_censo"] = np.log(d.censo_electoral)
    d["participacion"] = d.votos_candidatos / d.censo_electoral
    return d
