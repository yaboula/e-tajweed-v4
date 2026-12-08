# ET-V4 — AYAH-MARKER-NUMBER-RECOGNITION-01

## Alcance e insumos

Entrega técnica para aprobación del propietario. El reconocimiento parte del detector operativo aprobado en `d7595cba6906fc6065a40be8f0f9904eec0feee4` y de sus 6.226 detecciones. Verifica los SHA-256 de las detecciones, del manifiesto rectangular y de los PNG utilizados. Conserva los identificadores, las coordenadas del PNG y del JPEG, los centros y las incidencias del detector. [Informe de detección](ayah-marker-detection-01.md)

El comando de reconocimiento trabaja con los píxeles de los PNG oficiales. La auditoría lee después los pares `sura_no` y `aya_no` del corpus fijado por SHA-256. Los campos `page`, `line_start`, `line_end` y el texto de las aleyas quedan fuera del cálculo. La numeración se contrasta dentro de cada sura y el resultado visual original se conserva en todos los casos.

## Evaluación y método seleccionado

Las cifras son latinas, impresas con una tipografía de trazo grueso. Las aperturas tienen fondos coloreados y la mayoría de los marcadores regulares comparten una cámara clara bajo varios tipos de borde. Las cifras están comprimidas en aproximadamente 15–20 px de altura. En algunos marcadores se tocan entre sí o con el borde.

| Método | Muestra visual inicial | Contraste frente a 6.214 lecturas esperadas | Decisión |
| --- | ---: | ---: | --- |
| Tesseract.js 7.0.0, LSTM inglés y lista de dígitos | 130/149 con PSM 7. PSM 8 y 13 dieron 115/149 cada uno | Sin pasada integral | Comparable sobre los mismos 149 recortes. Se probó localmente con cámara central, contraste, ampliación de 5× y borde blanco. [Control de segmentación de Tesseract](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html) · [Tesseract.js](https://github.com/naptha/tesseract.js) |
| Componentes conectados y plantillas de dígitos | 149/149 | 6.192/6.214 | Segmentación rápida. El contacto con el marco puede incorporar un dígito al componente del ornamento y dejar una lectura parcial. [OpenCV](https://docs.opencv.org/4.13.0/d3/dc0/group__imgproc__shape.html) |
| Proyección vertical de tinta y plantillas de dígitos | 149/149 | 6.213/6.214 | Recupera cifras en contacto y conserva los cortes que mejor se ajustan a las plantillas. En la página 130 el marco ensancha el perfil de un número de dos cifras. |
| Selección visual híbrida | 149/149 | 6.214/6.214 | Usa proyección si cumple los umbrales visuales y recurre a componentes cuando la proyección resulta débil. Conserva ambas hipótesis para revisión. |

El banco de 459 muestras de dígito se reconstruye de 63 ornamentos transcritos visualmente en las páginas 001, 003, 007, 031, 077 y 373. La calibración versiona etiquetas de los recortes y obtiene las muestras de píxeles de los PNG oficiales al ejecutar el programa. Cada dígito se compara por similitud de forma normalizada y proporción. El puntaje y el margen frente a la segunda clase son medidas de similitud. El estado expresa acuerdo entre segmentaciones, lectura sustentada por una sola, interior claro, duda o anomalía de forma.

## Orden, contraste y excepciones

1. Se agrupan centros de marcador en filas de hasta 28 px de rango vertical. Cada fila se lee de derecha a izquierda. En 437 casos el orden resultante difiere de la posición del identificador geométrico.
2. Se detectan las franjas ornamentales verdes de cabecera mediante ocupación horizontal. Las 114 franjas de las 604 páginas separan 114 secuencias. Una cabecera al pie puede preceder al primer número de su sura en la página siguiente.
3. La auditoría compara cada secuencia impresa con la serie esperada de su sura. Registra discrepancias, números repetidos, ausencias y propuestas adicionales. Cuando se procesa una sola página, el auditor comprueba saltos locales y el inicio tras una cabecera visible. La asociación absoluta requiere el alcance completo.
4. Se vuelve a intentar el reconocimiento en las propuestas alternativas de la detección anterior que quedaron fuera de los 6.226 recuadros. En las imágenes 050, 568 y 590, las tres propuestas corresponden a escritura. La inspección visual lo corroboró.

Los doce ornamentos de interior claro tienen entre cero y dos píxeles por debajo del umbral de oscuridad en la ventana central. Todos conservan el borde ornamental y están entre números impresos consecutivos, en tres casos con uno de los vecinos en la página anterior. Su identidad editorial queda pendiente. Conservan identificador y coordenadas, con `visual_number` y `expected_number` nulos. El checkpoint previo contiene la comparación RGB de los doce con el maestro.

## Resultados

| Comprobación | Resultados |
| --- | --- |
| Cobertura de entrada | 6.226 de 6.226 ornamentos en 604 de 604 PNG |
| Reconocimiento aceptado | 6.214 números y 12 interiores vacíos. Cero lecturas sin resolver |
| Longitud de los números | 968 de una cifra, 4.287 de dos y 959 de tres |
| Acuerdo entre métodos | 6.191 números con acuerdo, 22 recuperados por proyección y uno por componentes |
| Contraste por sura | 6.214 de 6.214 comparaciones y 114 de 114 secuencias coincidentes. Cero saltos, duplicados intrasecuencia y transiciones discrepantes detectados |
| Exactitud en recortes transcritos | 243 de 243 estados y lecturas correctos, incluidos 241 números y dos interiores vacíos |
| Revisión focal de incidencias | 23 diferencias entre segmentaciones, 12 vacíos y tres propuestas descartadas. Cero sustituciones manuales de la salida |
| Rendimiento | 63,687 s y 65,595 s en dos ejecuciones completas con un trabajador. Python 3.14.2 y OpenCV 4.13.0 en Windows 11 |
| Reproducibilidad | 30 pruebas aprobadas. Las dos ejecuciones completas produjeron el mismo SHA-256 `6cdcbc808ed1cb0214b6830033ec3028d43beab013f8c3956fece7017c412b21` |

La muestra inicial contiene 149 recortes reservados y la de confirmación, 94 recortes en siete páginas elegidas con semilla 60603. La página 450 de esta segunda muestra incluye un caso observado durante el análisis de contactos con el borde. Las muestras y sus transcripciones se entregan en el checkpoint. La concordancia completa por sura y la revisión focal aportan verificaciones distintas. La exactitud visual medida corresponde a los recortes transcritos. Pueden existir límites compartidos entre las dos segmentaciones y el detector.

## Ejecución y formatos

Restaurar el manifiesto y los PNG oficiales en sus ubicaciones de PREPARE-IMAGES-01. Extraer `detections.json` y `comparison.json` desde los resultados del detector aceptado en `generated/ayah-marker-detection-01/`. La carpeta de calibración usa las seis páginas de referencia además de la página pedida. Se pueden indicar otras rutas con `--images`, `--manifest` y `--detections`.

```powershell
uv sync --locked --group ayah-markers
uv run --locked --group ayah-markers python -m unittest discover -s tests -v
$mission = "generated/ayah-marker-number-recognition-01"
uv run --locked --group ayah-markers python -m tools.ayah_marker_numbers --page 113 --output "$mission/page-113.json"
uv run --locked --group ayah-markers python -m tools.ayah_marker_numbers --output "$mission/recognition.json"
uv run --locked --group ayah-markers python -m tools.audit_ayah_marker_numbers --recognition "$mission/recognition.json" --comparison generated/ayah-marker-detection-01/comparison.json --reference "$mission/references/reference.json" --reference "$mission/references/reference-confirmation.json" --output "$mission/audit.json"
uv run --locked --group ayah-markers python -m tools.render_ayah_number_evidence --recognition "$mission/recognition.json" --audit "$mission/audit.json" --output "$mission/review"
```

- `recognition.json` conserva la geometría y los campos `reading_index_in_page`, `row_in_page`, `visual_number`, `status`, `certainty` y `evidence`. Las cajas locales de cifra se expresan dentro de `box_prepared`, con origen superior izquierdo y límites finales exclusivos.
- `audit.json` conserva las transiciones, las comprobaciones indexadas por identificador original, la numeración esperada y las posibles discrepancias. Su huella de entrada vincula inequívocamente ambos archivos.
- `review/` contiene atlas de lecturas discrepantes, interiores vacíos y alternativas de detección, y las hojas sin superposiciones que respaldan las referencias.

## Persistencia

El código y las pruebas están en `codex/ayah-marker-number-recognition-01`. El estado recuperable está en `E-TAJWEED V4 / Checkpoints / ET-V4 — AYAH-MARKER-NUMBER-RECOGNITION-01`. Su índice fija commit, enlaces, tamaños, huellas y destinos. Los PNG, el corpus y el maestro siguen en sus ubicaciones oficiales. Los dos JSON de esta misión describen posiciones y números impresos. La definición de fragmentos transpaginales y el mapa definitivo pertenecen a fases posteriores.
