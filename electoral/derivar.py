"""Tabla de duelos exalcalde contra candidato nuevo, a partir de los resultados electorales del CEDE.

Las bases crudas del CEDE (Universidad de los Andes) no se redistribuyen: este script las lee de una carpeta
local (variable CEDE_DIR) y escribe solo una tabla derivada por municipio y elección, sin nombres ni partidos.
El CEDE autorizó por correo (19-nov-2026) publicar tablas derivadas como los márgenes de victoria por municipio
y elección, citando la fuente. Quien quiera replicar desde cero puede pedir las bases a datoscede@uniandes.edu.co.

Definiciones
- Candidatos: filas con apellido (se excluyen votos en blanco, nulos, no marcados y los comités del voto en blanco).
- Una elección es válida si hay exactamente un elegido y es el candidato con más votos.
- Exalcalde: candidato que coincide con un alcalde elegido en ese mismo municipio en una elección anterior (desde
  1988), según la regla conservadora de `mismo_nombre`.
- Duelo: elección en la que, entre los dos más votados, uno es exalcalde y el otro no.
- Margen del exalcalde: (votos del exalcalde − votos del otro) / votos de todos los candidatos. Positivo si ganó.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import unicodedata

import numpy as np
import pandas as pd

ESPECIALES = re.compile(r"COMITE|PROMOTOR|VOTOS? EN BLANCO|NULOS|NO MARCAD")
ELECCIONES = (2015, 2019, 2023)


def norm(s) -> str:
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper()
    return re.sub(r"\s+", " ", re.sub(r"[^A-Z ]", " ", s)).strip()


def leer(carpeta: pathlib.Path) -> pd.DataFrame:
    partes = []
    for f in sorted(carpeta.glob("*_alcaldia.csv")):
        d = pd.read_csv(f, low_memory=False)
        partes.append(d[["ano", "coddpto", "codmpio", "codigo_partido", "primer_apellido", "segundo_apellido", "nombres", "votos", "elegido"]
                        + [c for c in ("censoe_total",) if c in d.columns]])
    return pd.concat(partes, ignore_index=True)


def candidatos(d: pd.DataFrame) -> pd.DataFrame:
    c = d[d.primer_apellido.notna() & ~d.nombres.map(norm).str.contains(ESPECIALES)].copy()
    c["n1"], c["a1"], c["a2"] = c.nombres.map(norm), c.primer_apellido.map(norm), c.segundo_apellido.map(norm)
    c["votos"] = pd.to_numeric(c.votos, errors="coerce").fillna(0)
    return c


def mismo_nombre(n_a: str, a1_a: str, a2_a: str, n_b: str, a1_b: str, a2_b: str) -> bool:
    """¿Es la misma persona? Exige el mismo primer apellido y, además, al menos dos piezas de evidencia.

    - Los nombres de pila deben ser compatibles en orden: iguales o uno la inicial del otro
      ("EDUARDO E" con "EDUARDO ENRIQUE"); un nombre distinto descarta ("MARIO ANDRES" contra "MARIO ROBERTO").
    - El segundo apellido debe coincidir o faltar en uno de los dos.
    - Evidencia: cada nombre de pila que coincide completo cuenta 1, y el segundo apellido igual cuenta 1.
    Es conservador a propósito: prefiere no marcar a un exalcalde dudoso que marcar a un homónimo.
    """
    if not a1_a or a1_a != a1_b:
        return False
    if a2_a and a2_b and a2_a != a2_b:
        return False
    ta, tb = n_a.split(), n_b.split()
    if not ta or not tb:
        return False
    evidencia = 0
    for x, y in zip(ta, tb):
        if x == y:
            evidencia += 1
        elif (len(x) == 1 and y.startswith(x)) or (len(y) == 1 and x.startswith(y)):
            continue
        else:
            return False
    if a2_a and a2_a == a2_b:
        evidencia += 1
    return evidencia >= 2


def marcar_exalcaldes(c: pd.DataFrame) -> pd.DataFrame:
    c = c.copy()
    gan = c[c.elegido == 1]
    por_mpio = {m: list(zip(g.ano, g.n1, g.a1, g.a2)) for m, g in gan.groupby("codmpio")}
    exalcalde, ultimo, mandatos = [], [], []
    for r in c.itertuples():
        previos = [ano for ano, n1, a1, a2 in por_mpio.get(r.codmpio, []) if ano < r.ano and mismo_nombre(r.n1, r.a1, r.a2, n1, a1, a2)]
        exalcalde.append(bool(previos)); ultimo.append(max(previos) if previos else np.nan); mandatos.append(len(previos))
    c["exalcalde"], c["ultimo_mandato"], c["mandatos_previos"] = exalcalde, ultimo, mandatos
    return c


def duelos(c: pd.DataFrame, anios=ELECCIONES) -> tuple[pd.DataFrame, dict]:
    filas, control = [], {}
    for y in anios:
        e = c[c.ano == y].sort_values(["codmpio", "votos"], ascending=[True, False])
        ctl = {"municipios": int(e.codmpio.nunique())}
        validos = []
        for m, g in e.groupby("codmpio"):
            if (g.elegido == 1).sum() != 1 or g.iloc[0].elegido != 1 or len(g) < 2 or g.votos.sum() <= 0:
                continue
            validos.append(m)
            a, b = g.iloc[0], g.iloc[1]
            if a.exalcalde == b.exalcalde:
                continue
            ex, nuevo = (a, b) if a.exalcalde else (b, a)
            total = g.votos.sum()
            filas.append({
                "ano": y, "coddpto": int(a.coddpto), "codmpio": int(m),
                "margen_exalcalde": round(float((ex.votos - nuevo.votos) / total), 6),
                "gano_exalcalde": int(ex.votos > nuevo.votos),
                "n_candidatos": int(len(g)), "votos_candidatos": int(total),
                "censo_electoral": int(a.censoe_total) if "censoe_total" in g and pd.notna(a.censoe_total) else None,
                "anios_desde_ultimo_mandato": int(y - ex.ultimo_mandato),
                "mandatos_previos_exalcalde": int(ex.mandatos_previos),
                "mismo_partido_que_saliente": None,
            })
        ctl["validas"] = len(validos)
        ctl["excluidas_sin_elegido_claro"] = ctl["municipios"] - len(validos)
        control[y] = ctl
    d = pd.DataFrame(filas)
    for y in anios:
        control[y]["duelos"] = int((d.ano == y).sum()) if len(d) else 0
        control[y]["duelos_menos_5pp"] = int(((d.ano == y) & (d.margen_exalcalde.abs() < 0.05)).sum()) if len(d) else 0
    return d, control


def main():
    carpeta = pathlib.Path(os.environ.get("CEDE_DIR", "../cede"))
    c = marcar_exalcaldes(candidatos(leer(carpeta)))
    d, control = duelos(c)
    d = d.drop(columns=["mismo_partido_que_saliente"])
    pathlib.Path("datos").mkdir(exist_ok=True)
    d.sort_values(["ano", "codmpio"]).to_csv("datos/duelos.csv", index=False)
    meta = {"fuente": "Centro de Datos CEDE, Universidad de los Andes: Resultados electorales de Colombia, v1.1.1 (Torres, Barinas-Forero, Forero-Mesa, Sánchez y Tibavisco, Documentos CEDE 2026-16). Tabla derivada publicada con autorización del CEDE (19-nov-2026).",
            "elecciones": {str(k): v for k, v in control.items()},
            "regla_de_nombres": "mismo primer apellido, nombres compatibles en orden (iguales o inicial) y al menos dos piezas de evidencia; ver mismo_nombre()"}
    pathlib.Path("datos/duelos_control.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
