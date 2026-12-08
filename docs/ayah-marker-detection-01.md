# ET-V4 — AYAH-MARKER-DETECTION-01

## Estado y material de entrada

Entrega técnica para revisión del propietario. El detector localiza ornamentos con la forma de un marcador de final de aleya en los 604 PNG RGB aprobados de MASTER-606. La fuente es la consolidación PREPARE-IMAGES-01 del commit `54e18d7e3c54b8f47fd318eb73183139529fec63`. El detector comprueba el SHA-256 del manifiesto aprobado y el de cada PNG que abre.

La referencia oficial está en `E-TAJWEED V4 / Imágenes preparadas` y la copia de trabajo en `generated/prepare-images-01/result/prepared/`. El manifiesto de geometría tiene SHA-256 `0a4d568f6568441447e79ec94e1babf3fd0bf46c1a6f80d002fb7aaaa842f189`. Los ocho paquetes y su recuperación se describen en la [guía de restauración](consolidacion-imagenes.md).

## Alternativas investigadas

| Alternativa | Evidencia y decisión |
| --- | --- |
| Correlación normalizada con máscara, OpenCV | Ensayo inicial de plantillas dorada, delineada, rellena y de relleno inferior. Dio 6.214 propuestas. La inspección encontró 12 omisiones. Once eran ornamentos reducidos de interior claro. El otro era un contorno en 122 desplazado por el muestreo a media escala. La máscara excluye la zona central para generalizar frente a variaciones del interior. [API de OpenCV](https://docs.opencv.org/4.13.0/df/dfb/group__imgproc__object.html) |
| Contornos y jerarquía, OpenCV | Los rasgos de tamaño, proporción y área de la silueta y de su cámara despejada dieron 6.228 propuestas. Localizaron los 6.226 ornamentos de la salida híbrida y señalaron dos letras en recuadros rayados como candidatos adicionales. La cámara permite detectar copias cuyo borde exterior toca otras letras. [Análisis estructural de OpenCV](https://docs.opencv.org/4.13.0/d3/dc0/group__imgproc__shape.html) |
| Detección circular | Considerada por su simplicidad. El contorno observado tiene dos puntas y hombros y cambia de tamaño en las aperturas y en los ornamentos pequeños. La prueba de contornos conserva la geometría de estos bordes. [Transformada de círculos de OpenCV](https://docs.opencv.org/4.13.0/da/d53/tutorial_py_houghcircles.html) |
| Herramientas especializadas | `quran/ayah-detection` incluye plantillas para otra edición y un flujo que asigna números de aleya. `quran_marker` combina señales de forma para la edición Kemenag y contempla rescates condicionados por recuentos. Ambas sirvieron como antecedentes y GitHub no declaraba licencia en ninguno de los dos repositorios al consultarlos. El detector de V4 usa su propia implementación y las primitivas Apache-2.0 de OpenCV. [quran/ayah-detection](https://github.com/quran/ayah-detection) · [quran_marker](https://github.com/agusibrahim/quran_marker) · [Licencia de OpenCV](https://opencv.org/license/) |
| Detección aprendida y OCR | El trabajo de Salama et al. estudia cajas de aleyas completas mediante Faster R-CNN. Las anotaciones de `quran-bounding-labels` incluyen marcadores de otras imágenes. Entrenar y medir una red sobre MASTER-606 requeriría su propio conjunto anotado y una validación de transferencia. La alternativa no se entrenó en esta misión. [Artículo](https://ijasat.com/index.php/ijasat_en/article/view/47) · [Conjunto de anotaciones](https://huggingface.co/datasets/devgongaji/quran-bounding-labels) |

## Solución seleccionada

El detector combina dos propuestas geométricas. La correlación explora la página a media escala. Los contornos recorren la resolución nativa con dos umbrales de luminancia y generan candidatos desde el borde o la cámara interior. La correlación ajusta las propuestas en su vecindad a resolución nativa y la supresión por proximidad unifica detecciones superpuestas. Las plantillas se reconstruyen al vuelo a partir de pequeñas regiones de los PNG oficiales 001, 003 y 602. Sus píxeles permanecen en la colección autorizada.

Cuando la silueta cumple el criterio y se alinea con la plantilla, el programa toma el recuadro del contorno. Si la silueta se mezcla con tinta vecina, usa el recuadro de la plantilla y marca `outline_estimated`. Los umbrales, las escalas y la supresión son iguales para todas las páginas de una misma clase geométrica. Los candidatos dependen de los píxeles y la geometría, sin consultar texto, recuentos esperados ni paginación del corpus. La etiqueta de plantilla refleja la mejor coincidencia visual y el puntaje de correlación expresa similitud.

## Resultados y validación

| Comprobación | Resultado |
| --- | --- |
| Imágenes procesadas | 604 de 604, con 604 SHA-256 cotejados |
| Ornamentos en la salida híbrida | 6.226, incluidos 12 con interior claro |
| Plantilla de mayor similitud | 5.689 delineados, 479 de relleno oscuro, 47 de relleno inferior y 11 dorados |
| Localización | 6.171 recuadros de contorno y 55 ajustados por plantilla |
| Auditoría geométrica | 6.226 identificadores únicos y recuadros dentro de ambos raster. Cero pares de centros a 14 px o menos en la misma página. Todas las traslaciones al JPEG nativo coinciden con el manifiesto |
| Pruebas automatizadas | 19 pasadas, incluidas las 9 de preparación existentes |
| Rendimiento | 89,19 s para el lote, unos 6,77 PNG/s. Python 3.14.2, OpenCV 4.13.0, Windows 11 y 6 trabajadores en un i7-13620H |
| Repetición | 93,47 s y SHA-256 de `detections.json` idéntico en la segunda ejecución completa |

Los contornos y las plantillas se compararon en las 604 páginas. La inspección del atlas confirmó las 12 omisiones de la plantilla inicial y los dos falsos candidatos de contornos en 568 y 590. En 050 se descartó una tercera propuesta a partir de plantilla. Se revisó visualmente el encuadre de los 55 casos ajustados por plantilla. La auditoría conserva los puntajes, las discrepancias y las posiciones para volver a abrir cada caso.

La suma de los tiempos por página fue 390,38 s para el barrido de plantillas multiescala y 15,79 s para el barrido de contornos con dos umbrales, durante la primera ejecución en paralelo. El tiempo de pared de 89,19 s incluye lectura, SHA-256, decodificación, ambos barridos, refinamiento y consolidación de resultados.

Dos muestras de centros se transcribieron sobre imágenes sin superposiciones. Se emparejó cada centro con una sola detección, dentro de 12 px nativos, y se computaron ausencias, propuestas extra, duplicados y distancia de centro. Los centros transcritos tienen la resolución de la hoja de inspección y un margen de anotación.

| Muestra | Híbrido | Plantilla inicial | Contornos | Distancia de centro del híbrido |
| --- | --- | --- | --- | --- |
| Descubrimiento, 8 páginas y 105 referencias | 105 aciertos, 0 falsos positivos, 0 omisiones | 104 aciertos, 0 falsos positivos, 1 omisión | 105 aciertos, 0 falsos positivos, 0 omisiones | Mediana 2,05 px, máximo 5,43 px |
| Confirmación, 8 páginas y 80 referencias | 80 aciertos, 0 falsos positivos, 0 omisiones | 80 aciertos, 0 falsos positivos, 0 omisiones | 80 aciertos, 0 falsos positivos, 0 omisiones | Mediana 1,81 px, máximo 6,16 px |

La precisión y la sensibilidad observadas para el híbrido fueron 185/185 en conjunto, con cero duplicados en esas muestras. La página 113 intervino en el ajuste de escalas. La segunda muestra incluyó las dos aperturas y seis páginas regulares sorteadas después de fijar la configuración. La apertura 001 aporta una plantilla. En una segunda lectura de la página 508 a escala nativa se corrigieron dos errores de transcripción visual y se conservó la versión inicial de las anotaciones. Los dos métodos usan señales de forma relacionadas. La revisión de discrepancias y las muestras aportan evidencia parcial sobre la exhaustividad global. La certificación exhaustiva requiere un inventario visual independiente de las 604 páginas.

## Anomalías y revisión pendiente

- Los doce ornamentos con interior claro están en 013, 030, 038, 060, 080, 093, 103, 113, 423, 545, 559 y 573. Los parches RGB coinciden, píxel a píxel, con los JPEG extraídos de MASTER-606 para esos casos. Su interpretación editorial queda pendiente. Se incluyen en el resultado visual con `light_interior`. Once son más estrechos que 48 px y llevan también `small_ornament`.
- Los 55 contornos ajustados se conservan con sus coordenadas y `outline_estimated`. El atlas permite inspeccionar la extensión junto a la tinta vecina.
- Los tres candidatos descartados de 050, 568 y 590 quedan en la auditoría con el motivo observado y la evidencia visual.
- Las exclusiones del recorte oficial limitan el área evaluada y remiten al informe de PREPARE-IMAGES-01. [Geometría aprobada](prepare-images-01-rectangular.md)

## Uso y reproducción

Desde la raíz, con la colección oficial restaurada.

```powershell
uv sync --locked --group ayah-markers
uv run --locked --group ayah-markers python -m unittest discover -s tests -v
uv run --locked --group ayah-markers python -m tools.ayah_markers --page 113 --output generated/ayah-marker-detection-01/page-113.json
uv run --locked --group ayah-markers python -m tools.ayah_markers --output generated/ayah-marker-detection-01/detections.json --comparison generated/ayah-marker-detection-01/comparison.json
```

`--images` y `--manifest` permiten indicar rutas restauradas en otra ubicación. Para ejecutar una página de apertura hacen falta el PNG solicitado y la plantilla de 001. Para ejecutar una página regular hacen falta también los PNG 003 y 602. La salida de detecciones es determinista en el entorno fijado. El archivo de comparación registra tiempos, que varían según la ejecución.

```powershell
$mission = "generated/ayah-marker-detection-01"
uv run --locked --group ayah-markers python -m tools.audit_ayah_markers --detections "$mission/detections.json" --comparison "$mission/comparison.json" --reference "$mission/references/reference-discovery.json" --reference "$mission/references/reference-confirmation.json" --output "$mission/review"
```

### Formato de entrega

- `detections.json` tiene versión de formato, huella del manifiesto, totales y un registro por página. `page` corresponde al número de imagen y `pdf_page` a la página física del PDF, ambos en base uno.
- Cada marcador tiene un identificador local determinista `pNNN-NN`, ordenado por la coordenada vertical del centro y, en empate, de derecha a izquierda. Es un identificador geométrico de esta salida.
- `box_prepared` y `box_native` son recuadros de píxeles `[x0, y0, x1, y1)`, origen superior izquierdo y límites derecho e inferior exclusivos. `center_prepared` y `center_native` expresan sus centros, aptos para valores medios de píxel. `crop_native` conserva la traslación. En 113, `[721, 309, 759, 358)` pasa a `[751, 357, 789, 406)` al sumar `(30, 48)`.
- `comparison.json` guarda las propuestas de los métodos y los tiempos. `review/audit.json` recoge las verificaciones, la comparación y las métricas visuales. `review/review.html` permite cambiar de página, alternar recuadros, filtrar incidencias y exportar centros en modo ciego. Si se mueve el visor, se puede seleccionar la carpeta `prepared` desde el navegador.

## Persistencia

GitHub conserva el código, pruebas e informe en `codex/ayah-marker-detection-01`. El checkpoint privado está en `E-TAJWEED V4 / Checkpoints / ET-V4 — AYAH-MARKER-DETECTION-01`. Su índice fija commit, enlaces, tamaños, huellas y destinos de restauración. Los paquetes nuevos contienen resultados, evidencia y un respaldo del código. La recuperación de las imágenes y maestros reutiliza los oficiales de PREPARE-IMAGES-01.
