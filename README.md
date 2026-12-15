# ¿Contratan distinto los alcaldes que vuelven?

En Colombia un alcalde no puede reelegirse para el periodo siguiente, pero sí volver después. En 1.031 de las 3.288 elecciones de alcaldía de 2015, 2019 y 2023, uno de los dos primeros candidatos ya había sido alcalde del municipio y el otro no. Este repositorio compara los municipios donde ese exalcalde ganó por poco con aquellos donde perdió por poco (regresión discontinua) y mide si la alcaldía contrata distinto en el periodo siguiente, con SECOP I y II.

**Artículo:** [Escritos · ¿Contratan distinto los alcaldes que vuelven?](https://nicolasforero.pages.dev/escritos/alcaldes-que-vuelven/) · [English](https://nicolasforero.pages.dev/en/writing/returning-mayors/)

## Resultado

No encuentro diferencia en la contratación. Donde el exalcalde perdió por poco, el 71,9 % de los contratos de la alcaldía fueron por contratación directa; donde ganó por poco, el salto estimado es −3,5 puntos, con un intervalo robusto del 95 % de −8,7 a +1,5 (p = 0,16). Ninguno de los seis resultados es significativo al 5 %.

| Periodo siguiente | Si perdió por poco | Salto si ganó | IC 95 % | p |
| --- | ---: | ---: | ---: | ---: |
| Contratación directa (% de contratos) | 71,9 % | −3,5 | −8,7 a +1,5 | 0,16 |
| Prestación de servicios (%) | 75,7 % | −3,8 | −7,7 a +0,6 | 0,10 |
| Modalidades competitivas (%) | 26,2 % | +2,6 | −2,3 a +7,7 | 0,29 |
| Proveedores distintos por contrato | 0,60 | −0,03 | −0,09 a +0,01 | 0,12 |
| Contratos al año por mil electores | 30,7 | +0,2 | −8,6 a +9,9 | 0,89 |
| Valor adjudicado por contratación directa (%) | 45,3 % | +1,8 | −5,1 a +10,0 | 0,52 |

Lo que sí se puede descartar: un aumento de la contratación directa mayor que 1,5 puntos.

**Validación**

- Densidad (Cattaneo, Jansson y Ma): p = 0,45; no hay más duelos a un lado del corte.
- Balance: ninguna de seis características previas salta en el corte (tamaño del censo, número de candidatos, participación y la contratación del periodo anterior).
- Ancho de banda de 0,5 a 2 veces el óptimo: el salto en contratación directa va de −3,3 a −3,8 y el intervalo siempre cruza el cero.
- Cortes falsos en −10, −5, +5 y +10 puntos: ninguno significativo (p entre 0,07 y 0,75).
- Sin los duelos de menos de medio punto o de un punto: −3,5 y −2,9.
- Cambio frente al periodo anterior: −0,2 puntos (−7,7 a +7,4).
- Por elección: 2019 da −9,7 puntos (p = 0,017), 2015 y 2023 casi cero. Con tres pruebas no lo tomo como hallazgo; ese periodo coincidió con la pandemia.

Todas las cifras salen de `publicado/rdd.json`, que escribe `analisis/correr.py`.

## Cómo está hecho

```
electoral/derivar.py   bases del CEDE (locales) -> datos/duelos.csv, sin nombres ni partidos
secop/agregar.py       SECOP Integrado, agregado en el servidor -> datos/secop_*.csv
analisis/panel.py      une duelos y contratación por periodo de gobierno
analisis/rdd.py        rdrobust, rddensity, gráficas por tramos
analisis/correr.py     estimación principal, balance y robustez -> publicado/rdd.json
```

- **Exalcaldes.** Un candidato es exalcalde si coincide con un alcalde elegido en el mismo municipio en una elección anterior, desde 1988. La regla exige el mismo primer apellido y al menos dos coincidencias más (nombres compatibles en orden, segundo apellido). Prefiere dejar pasar un exalcalde dudoso a marcar a un homónimo; `tests/test_derivar.py` tiene casos reales que debe aceptar y rechazar.
- **Duelo válido.** Exactamente un elegido, que además es el más votado. El margen es la diferencia de votos entre el exalcalde y su rival sobre los votos por candidatos. 13 elecciones sin ganador claro quedan fuera.
- **Contratación.** SECOP Integrado (SECOP I y II), filtrado a alcaldías del orden territorial y agregado por municipio, año, modalidad y tipo con consultas SoQL agrupadas. Cada entidad se asigna a su municipio por nombre con códigos DIVIPOLA; el proceso se detiene si más del 5 % de los contratos quedan sin municipio (hoy, 0,29 % de 5,4 millones).
- **Estimación.** `rdrobust` con polinomio local lineal, kernel triangular, ancho de banda óptimo (MSE), intervalo robusto con corrección de sesgo, errores agrupados por municipio y efectos fijos de elección. Se exigen al menos 30 contratos en el periodo. Quedan 1.000 duelos con datos.
- **Pruebas.** `tests/test_rdd.py` comprueba con datos simulados que el estimador encuentra un salto conocido y no inventa uno cuando no lo hay.
- **Automatización.** `secop.yml` vuelve a agregar SECOP cada mes; `analisis.yml` reestima cuando cambian los datos o el análisis.

Para correrlo:

```bash
pip install -e .
CEDE_DIR=/ruta/a/las/bases python electoral/derivar.py   # requiere las bases del CEDE
python secop/agregar.py
python analisis/correr.py
pytest
```

## Lo que este análisis no hace

- **No mide con quién se contrata ni a qué precio.** Los agregados no dicen si un exalcalde vuelve a contratar a los contratistas de su primer periodo; para eso habría que seguir contratistas, y este proyecto no publica datos de contratistas.
- **No dice nada sobre corrupción.** Más contratación directa no es corrupción, ni menos es transparencia. Son señales estadísticas sobre cómo se contrata.
- **No aplica a municipios donde no se presenta un exalcalde.** El efecto es para elecciones reñidas entre un exalcalde y un nuevo.
- **No cubre bien las ciudades grandes.** Ahí buena parte de la contratación la firman secretarías con nombre propio, que no entran en la definición de alcaldía. Solo 31 de los 1.031 duelos son de municipios con más de 100.000 electores.
- **Puede perder exalcaldes.** La regla de nombres es conservadora; esos errores diluirían un efecto, no lo crearían.
- **El periodo 2024-2027 está incompleto.** Se usan los años completos disponibles. Un año cuenta como completo un mes después de terminado, porque los contratos de diciembre se registran en SECOP con días de retraso: 2026 entra con la corrida del 1 de febrero de 2027.

## Datos y licencias

Detalle en [DATA.md](DATA.md).

- **Resultados electorales:** Centro de Datos CEDE, Universidad de los Andes (v1.1.1). El CEDE autorizó publicar el código y los resultados agregados, incluidas tablas derivadas. **Las bases crudas no están aquí y no se redistribuyen.**
- **Contratación:** SECOP Integrado, Colombia Compra Eficiente, en datos.gov.co (CC BY-SA 4.0).
- **Códigos DIVIPOLA:** DANE.
