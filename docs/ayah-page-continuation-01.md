# ET-V4 — AYAH-PAGE-CONTINUATION-01

## Alcance e insumos

Entrega técnica para aprobación del propietario. Parte del reconocimiento aprobado en `76e0074b1b2963fa351f366b4ff74d64a29377bb`. El comando comprueba las huellas SHA-256 del reconocimiento, su auditoría, el corpus, el manifiesto rectangular y los 604 PNG. Valida la correspondencia de los 6.214 marcadores numerados con el orden original de IDs globales. La comparación textual usa `id`, `sura_no`, `aya_no` y `aya_text` de `warshData_v2-1.json`. [Reconocimiento aprobado](ayah-marker-number-recognition-01.md) · [Consolidación de los PNG](consolidacion-imagenes.md)

## Método y alternativas

| Alternativa | Evaluación |
| --- | --- |
| Recuento y orden de marcadores | Identifican el final de la última aleya de la página izquierda y el de la siguiente. La escritura posterior al último marcador es la evidencia que distingue las dos disposiciones. |
| Componentes conectados y proyección de tinta | Seleccionados para examinar los 603 límites. Se enmascaran las cabeceras internas verificadas y los ornamentos numerados y vacíos. En la última fila se inspecciona el área a la izquierda del marcador, según el orden de lectura RTL. También se inspecciona toda la zona situada por debajo de esa fila. En la página siguiente se constata la ocupación antes del primer marcador. [Proyección de líneas en el mushaf](https://jtec.utem.edu.my/jtec/article/download/4419/3279/11571) · [Componentes y estadísticos de OpenCV](https://docs.opencv.org/4.13.0/d3/dc0/group__imgproc__shape.html) |
| OCR árabe y alineación con el texto candidato | Tesseract.js 7.0.0 con modelo árabe LSTM, tres preparaciones de imagen y PSM 7 y 13. El ranking de candidatos usa PSM 7 y combina la similitud del final de la primera página con la del comienzo de la siguiente. El primer candidato coincidió con el corte visual en los cuatro casos. La legibilidad irregular y la separación respecto a candidatos alternativos fueron insuficientes para aceptar automáticamente los cortes. [Guía de calidad de Tesseract](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html) · [Tesseract.js](https://github.com/naptha/tesseract.js) |
| OCR coránico entrenado específicamente | Se investigaron modelos y corpus para imágenes coránicas, incluidas otras ediciones y líneas renderizadas. Su transferencia a este impreso requeriría una evaluación propia. Un nuevo entrenamiento habría sido desproporcionado para los cuatro cortes que quedaban por resolver. [Estudio de OCR coránico](https://doi.org/10.1109/access.2021.3064019) · [Ficha de Unlimited-OCR ajustado a texto uthmaní](https://huggingface.co/AyoubChLin/unlimited-ocr-quran-uthmani) |

El escáner conserva por límite los dos marcadores vecinos, las regiones de inspección y las mediciones de componentes y proyección. La presencia de texto por ambos métodos después del marcador identifica los candidatos. Los residuos débiles se conservan para revisión. La cabecera y una eventual basmala en la parte superior se tratan como contexto editorial. La ocupación de la página siguiente por sí sola carece de valor para declarar continuidad.

Se variaron la distancia al final de fila entre 46 y 54 px desde el centro del marcador y el umbral de luminancia entre 190 y 215. En las 12 configuraciones con distancia de 48 a 54 px aparecieron las mismas cuatro zonas de texto posterior coherente. A 46 px entraron además los descendentes de las imágenes 508 y 531. En el ajuste operativo de 50 px, solo 531 quedó como residuo débil. Las 598 ausencias automáticas tuvieron como máximo 11 píxeles residuales bajo el umbral de proyección en las dos zonas inspeccionadas. En 531 hubo 36 píxeles en dos filas de un trazo descendente de la propia última línea, a la derecha del marcador 14.

## Inventario y cortes confirmados

| Comprobación | Resultado |
| --- | --- |
| Límites examinados | 603 de 603 |
| Sin continuación | 599 |
| Con continuación | 4 |
| Resueltos automáticamente | 598 ausencias |
| Necesitaron intervención visual | 5 límites. Cuatro testigos textuales bilaterales y un residuo geométrico |
| Límites sin resolver | 0 |
| Recomposición de las aleyas afectadas | 4 de 4 idénticas a su secuencia UTF-8 original |
| Evidencia cotejada con MASTER-606 | 10 recortes de las cinco revisiones conservan exactamente los píxeles RGB nativos |
| Pruebas | 38 aprobadas, incluidas ocho específicas de esta misión |
| Rendimiento | 11,46 s y 12,06 s en dos pases completos con el mismo inventario y catálogo. Windows 11, Python 3.14.2 y OpenCV 4.13 |

| Límite | Sura y aleya | ID global | Intervalo de la primera página | Intervalo de la segunda página |
| --- | --- | ---: | --- | --- |
| 085–086 | 4:44 | 536 | `[0, 135)` | `[135, 230)` |
| 317–318 | 20:86 | 2434 | `[0, 162)` | `[162, 271)` |
| 354–355 | 24:36 | 2824 | `[0, 120)` | `[120, 305)` |
| 355–356 | 24:42 | 2830 | `[0, 324)` | `[324, 423)` |

Todos los cortes se localizaron buscando de forma única los testigos contiguos observados en los dos recortes de página. Los cuatro coinciden con las continuidades históricas que constaban en el traspaso. El barrido se ejecutó sobre todos los límites antes de contrastar esa coincidencia. Como cada página contiene al menos un marcador numerado, tampoco hay aleyas que atraviesen una página intermedia completa.

El OCR ordenó los candidatos correctos en primer lugar. El mejor puntaje del lado menos legible osciló entre 0,67 y 0,74. Su similitud es una métrica de alineación aproximada. La regla de aceptación automática exige 0,85 en ambos lados y una ventaja de 0,075 sobre el segundo candidato. Los testigos visuales se usaron en los cuatro cortes.

## Convención Unicode y elementos editoriales

Los intervalos son semiabiertos y usan índices de puntos de código Unicode en base cero sobre `aya_text`, con independencia de la dirección de lectura y del número de bytes. Se asigna a la página anterior el separador interpalabra situado entre los testigos de las dos páginas. En los cuatro cortes son dos espacios `U+0020` consecutivos. El comienzo de la siguiente página es el índice de la primera palabra impresa en ella. Se conservan las marcas combinantes, los controles de dirección, los espacios especiales y el carácter terminal codificado.

Los fragmentos corresponden a cortes directos del original por índice. Las claves de letras base se calculan temporalmente para alinear los testigos y se descartan. El carácter de numeración al final de cada aleya queda asociado a la página del marcador visible y se etiqueta como elemento editorial dentro del fragmento original. El signo `U+06DE` al inicio del ID 2830 queda en su posición y con su propia etiqueta editorial. Los ornamentos vacíos conservan su tratamiento en el reconocimiento previo.

## Reproducir

Restaurar las entradas de preparación y reconocimiento en las rutas documentadas por sus checkpoints. Extraer `witness.json` y `ocr-experiment.json` del paquete privado de esta misión.

```powershell
uv sync --locked --group ayah-markers
uv run --locked --group ayah-markers python -m unittest discover -s tests -v
$mission = "generated/ayah-page-continuation-01"
uv run --locked --group ayah-markers python -m tools.ayah_page_continuation --witness "$mission/witness.json" --ocr "$mission/ocr-experiment.json" --output "$mission/boundary-inventory.json" --catalog "$mission/continuations.json"
uv run --locked --group ayah-markers python -m tools.render_ayah_boundary_evidence --inventory "$mission/boundary-inventory.json" --master tajwid-warsh.pdf --control 508 --output "$mission/review"
uv run --locked --group ayah-markers python -m experiments.ayah_boundary_sensitivity --output "$mission/geometry-sensitivity.json"
```

La herramienta admite `--prepare-ocr` para regenerar los recortes de la prueba. Para repetir el OCR de forma opcional, instalar `tesseract.js@7.0.0` con `npm install --prefix <directorio-de-experimento> tesseract.js@7.0.0` y ejecutar `node experiments/ayah_boundary_ocr.cjs <recortes> <salida-json> <directorio-de-experimento>`. El reconocimiento árabe utiliza el modelo LSTM cargado localmente. Su huella y la versión probada quedan en las mediciones privadas.

## Entrega y recuperación

`boundary-inventory.json` contiene los 603 límites con estados, anclas y mediciones. `continuations.json` contiene solo las cuatro aleyas afectadas, con fragmentos originales, intervalos y huellas. Los testigos, las lecturas experimentales y los paneles de revisión están en `E-TAJWEED V4 / Checkpoints / ET-V4 — AYAH-PAGE-CONTINUATION-01`. El índice fija enlaces, huellas y rutas. El código y las pruebas se conservan en la rama `codex/ayah-page-continuation-01`.
