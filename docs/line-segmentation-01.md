# ET-V4 · LINE-SEGMENTATION-01 · Primera prueba

**Resultado experimental.** La página coránica 003 de MASTER-606 admite 14 cortes horizontales de ancho completo y 15 renglones contiguos. Los 15 PNG recompusieron exactamente los **1.319.760 píxeles RGB** del recorte oficial de 940 × 1.404. Los cortes C09 y C13 tienen un margen de una sola posición con el umbral conservador empleado.

## Método y contraste

El perfil horizontal cuenta píxeles cuyo canal RGB más oscuro es ≤175. Así cuentan también el gris y las tintas de color, aunque su luminancia sea mayor. Los máximos del perfil suavizado se separan usando el período estimado por autocorrelación, **92 px** en esta página. Entre cada par de máximos, el algoritmo da prioridad a conservar completas las cajas de marcadores y a minimizar los enlaces verticales o diagonales de tinta que cruzarían el corte. Se usan cuatro umbrales fijos del canal más oscuro, de 175 a 235, para medir los núcleos y sus bordes. Los recortes se toman directamente del PNG RGB original. [Revisión de proyección horizontal y componentes en texto árabe](https://dergipark.org.tr/en/pub/ijiam/article/1407236)

La referencia de comparación usa solo el mínimo del perfil en dos filas contiguas. Cambian cuatro posiciones. En C09, la proyección sola elige `y=835` y atraviesa una conexión de borde del signo inferior a la altura de `x≈78` con umbral 235. El corte elegido, `y=834`, conserva esa conexión del lado inferior. La herramienta conserva las 11 cajas de marcadores en renglones individuales.

## Cortes y pertenencia

- **Tinta atravesada.** Cero componentes conectados de ocho vecinos cruzan los cortes a los cuatro umbrales usados en la selección. Al elevar el umbral de sensibilidad a 240 aparece una conexión pálida en C09. A 245 se observan 10 componentes conectados a través de nueve cortes. A estos niveles entran halos y ruido claro de la imagen. Se registran por separado en `segmentation.json`.
- **Signos completos en un renglón vecino.** La revisión visual de los 14 límites y de los renglones adyacentes encontró cero signos completos visiblemente desplazados. En C09 se cotejaron el descendente del renglón 9 y el signo pequeño del renglón 10. En C13 se cotejaron el descendente a la izquierda del renglón 13 y el signo alto del renglón 14. C02 y C04 también se ampliaron por la presencia de píxeles próximos al corte. La pertenencia visual es una observación de esta página. La comprobación de conectividad por sí sola cubre la continuidad física de la tinta.

## Coordenadas exactas

Origen cero en el PNG preparado. El corte en `y` queda entre las filas `y−1` e `y`. Todos los renglones abarcan `x ∈ [0, 940)` en el PNG. En el JPEG nativo de la página física 5 se suman 30 a `x` y 48 a `y`.

| Renglón | Intervalo y en el PNG | Intervalo y en el JPEG nativo |
| ---: | --- | --- |
| 1 | `[0,106)` | `[48,154)` |
| 2 | `[106,190)` | `[154,238)` |
| 3 | `[190,285)` | `[238,333)` |
| 4 | `[285,372)` | `[333,420)` |
| 5 | `[372,463)` | `[420,511)` |
| 6 | `[463,559)` | `[511,607)` |
| 7 | `[559,656)` | `[607,704)` |
| 8 | `[656,744)` | `[704,792)` |
| 9 | `[744,834)` | `[792,882)` |
| 10 | `[834,929)` | `[882,977)` |
| 11 | `[929,1022)` | `[977,1070)` |
| 12 | `[1022,1116)` | `[1070,1164)` |
| 13 | `[1116,1205)` | `[1164,1253)` |
| 14 | `[1205,1304)` | `[1253,1352)` |
| 15 | `[1304,1404)` | `[1352,1452)` |

## Reproducción y revisión

Con los insumos restaurados del [cierre de preparación](input-data-integrity-close-01.md), ejecutar en la raíz y con un directorio de salida nuevo.

```powershell
uv sync --locked --group ayah-markers
uv run --locked --group ayah-markers python -m tools.line_segmentation --output generated/line-segmentation-01/result
```

Una segunda ejecución reprodujo por SHA-256 los 18 archivos del experimento. Un cotejo independiente de cada recorte con Pillow confirmó la continuidad y la igualdad de los píxeles. La ejecución duró aproximadamente 1,3 s en el equipo de prueba. Pasaron las 54 pruebas del repositorio.

El checkpoint privado `E-TAJWEED V4 / Checkpoints / ET-V4 — LINE-SEGMENTATION-01` contiene la página anotada, los nueve recortes ampliados y el ZIP con los 15 PNG individuales y `segmentation.json`. La página anotada y las ampliaciones son copias de revisión. La investigación queda detenida en la página 003 para evaluación del propietario.
