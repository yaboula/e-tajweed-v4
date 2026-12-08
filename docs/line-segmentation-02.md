# ET-V4 · LINE-SEGMENTATION-02 · Validación global

**28 de 604 páginas (4,64 %) superaron todos los controles automáticos en cada corte.** Otras 101 requirieron revisión de márgenes, conexiones periféricas o pertenencia. En 475 se detectó al menos una conexión de tinta al umbral de núcleo. La evaluación corresponde a estos criterios y a los PNG preparados. En particular, la revisión por muestra permite observar errores visibles, mientras que la pertenencia de todos los signos requiere comprobaciones adicionales.

## Adaptación y prueba inicial

La herramienta conserva el modo de reproducción de la página 003. El modo global mide el período vertical por autocorrelación dentro de bloques de texto. Las bandas de cabecera y las cajas de basmala de v2 se incorporan como bandas independientes y se excluyen del perfil de texto. Dos proyecciones con umbrales fijos del canal más oscuro, 175 y 205, permiten detectar picos incluso en escritura gris o de color. La coherencia se coteja con el período, la segunda proyección y la posición de los marcadores. Las bandas extraídas son tiras horizontales de ancho completo y coordenadas contiguas. Los umbrales se usan para medir el original RGB. [Antecedentes sobre proyección y componentes en texto árabe](https://dergipark.org.tr/en/pub/ijiam/article/1407236)

| Página | Renglones textuales | Bandas editoriales | Cortes seguros / dudosos / problemáticos |
| --- | ---: | ---: | --- |
| 001 | 6 | 2 | 7 / 0 / 0 |
| 002 | 6 | 2 | 7 / 0 / 0 |
| 006 | 15 | 0 | 8 / 2 / 4 |
| 106 | 13 | 2 | 10 / 2 / 2 |
| 207 | 14 | 1 | 13 / 1 / 0 |
| 208 | 14 | 1 | 13 / 1 / 0 |
| 355 | 15 | 0 | 10 / 4 / 0 |
| 604 | 9 | 6 | 12 / 2 / 0 |

La revisión de las ocho páginas piloto confirmó sus renglones y las bandas editoriales. La cabecera de la sura 10 quedó en 207 y su basmala en 208. Los 15 renglones de 355 se detectaron a partir del raster y de su geometría, sin usar la continuidad textual como restricción de número de renglones. El margen inferior de 006 permanece íntegro en el último renglón.

## Resultados automáticos de las 604 páginas

| Estado | Páginas por su peor corte | Cortes |
| --- | ---: | ---: |
| Seguro según los controles automáticos | 28 (4,64 %) | 6.343 (75,14 %) |
| Dudoso | 101 (16,72 %) | 974 (11,54 %) |
| Problemático | 475 (78,64 %) | 1.125 (13,33 %) |
| Estructura o número de renglones incierto | 0 | — |

Se obtuvieron **8.819 renglones textuales, 114 cabeceras y 113 basmalas**, con **8.442 cortes**. El número de renglones varió entre 6 y 15. El inventario confirma 795.846.766 píxeles recompuestos exactamente y registra las coordenadas del PNG y del JPEG nativo, el SHA-256 por banda y la pertenencia geométrica de cada caja editorial y de marcador. Las 6.453 cajas v2 quedaron enteras en una banda. El cotejo de píxeles halló tinta de algunos marcos fuera de la extensión vertical declarada de sus cajas.

El selector protege las cajas y minimiza enlaces de ocho vecinos que cruzan el límite. Entre posiciones limpias da prioridad al margen continuo más amplio. En las mismas ventanas entre anclas, el selector geométrico redujo de **2.047 a 1.592** los cortes con enlaces a umbral 235 respecto a la proyección sola. Se detectaron 463 cortes con una sola posición limpia consecutiva a umbral 235 y 458 con dos. 129 páginas tenían todos los cortes libres de enlaces a umbral 175 y 65 a umbral 235. Estas cifras miden conectividad y complementan la clasificación de página, que también considera la proximidad de signos.

`problematic` registra tinta conectada a umbral 175, invasión de una caja protegida o compresión de la ventana normal de búsqueda. `doubtful` registra una conexión periférica a umbral 235, un margen de una sola posición o un componente compacto cuya geometría indica posible pertenencia al otro lado. `safe` exige que esos controles pasen. El inventario conserva, además, el resultado a 205, 225, 240 y 245, todos los componentes compactos cercanos detectados y la distancia a posibles cuerpos de letra. Los 118 cortes con indicios de pertenencia incluyen 35 ya clasificados como problemáticos.

## Validación visual selectiva

Se cribaron los **2.099 cortes dudosos o problemáticos** en 38 hojas con 3.160 recortes localizados. El cribado permite distinguir tipos de conflicto y dirigir la inspección de contexto. Las decisiones de pertenencia confirmadas visualmente se consignan como ejemplos, con alcance distinto al de un inventario exhaustivo de signos desplazados. También se revisaron **48 cortes seguros seleccionados al azar**, de 47 páginas, usando el ancho completo de la zona de corte y la semilla `60620261208`. En esa muestra se observaron cero conflictos visibles.

| Caso comprobado | Observación visual |
| --- | --- |
| 006/C03 y 455/C09 | Los cortes atraviesan la punta de descendentes, uno negro y otro verde. |
| 119/C03 | El corte alcanza un signo pequeño del grupo inferior. Los umbrales más claros añaden conexiones periféricas. |
| 109/C08 | La kasra de la línea superior, caja `[668,737,686,747]`, queda completa en la banda inferior. Otros puntos del mismo corte sí atraviesan tinta. |
| 196/C05 | La proximidad al trazo superior activa el aviso, aunque el signo completo pertenece al renglón inferior donde quedó. |
| 305/C01 | El corte atraviesa el borde de la cabecera fuera del límite de su caja v2. La caja geométrica en sí se conserva. |
| 404/C10 | La conexión aparece en la franja clara de un borde editorial, con cero enlaces a umbral 175. |
| 604/C03 | Una sola posición limpia separa dos renglones de una sura corta. |

## Reproducción y siguiente decisión

Los dos barridos tardaron **88,138 s y 80,710 s** en el equipo de prueba. Produjeron el mismo JSONL por SHA-256 (`7fec31fded86560b587e646a5525fbd2abe5f8b2f9c2305dedf9a3f61c6c8b9a`). Pasaron 57 pruebas automatizadas. La reproducción del experimento 003 conservó exactamente sus 18 archivos.

```powershell
uv sync --locked --group ayah-markers
New-Item -ItemType Directory -Force -Path generated/line-segmentation-02 | Out-Null
uv run --locked --group ayah-markers python -m tools.line_segmentation --inventory --output generated/line-segmentation-02/inventario.jsonl
uv run --locked --group ayah-markers python -m tools.line_review --inventory generated/line-segmentation-02/inventario.jsonl --output generated/line-segmentation-02/revision
uv run --locked --group ayah-markers python -m tools.line_segmentation --from-inventory generated/line-segmentation-02/inventario.jsonl --page 604 --output generated/line-segmentation-02/pagina-604
```

Para la fase siguiente conviene verificar primero la extensión real de los bordes editoriales sobre los píxeles. En los pasos entre renglones, conviene separar las conexiones de tinta de la asignación de signos completos al cuerpo de letra correspondiente. Los casos con tinta densa a ambos lados pueden necesitar un tratamiento local por componentes que preserve el RGB fuente. Los de halo o margen estrecho pueden revisarse con ampliaciones antes de decidir si requieren intervención. El inventario conserva ambos tipos de incertidumbre para esa decisión.

El checkpoint privado `E-TAJWEED V4 / Checkpoints / ET-V4 — LINE-SEGMENTATION-02` contiene el inventario, las estadísticas, el plan reproducible de revisión, la muestra aleatoria y los ejemplos ampliados. Las imágenes de todos los renglones se regeneran desde las coordenadas. El trabajo queda en diagnóstico global para revisión del propietario.
