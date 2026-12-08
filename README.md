# E-TAJWEED V4

Quran Reference Dataset (QRD) registra la tinta observada en MASTER-606 y la vincula con los puntos de código originales del corpus Warsh. La primera fase de desarrollo prepara el entorno para una página completa de Al-Fātiḥah con correspondencia, color e interacción verificables.

## Entorno local

El proyecto usa Git, Python 3.14.2 y `uv`. El archivo `uv.lock` fija las dependencias de inspección de PDF, validación de JSON, composición y trabajo tipográfico.

Desde la raíz, estos comandos sincronizan el entorno y cotejan la copia local de trabajo.

```powershell
uv sync --locked
uv run --locked python tools/verify_workspace.py
```

El manifiesto fija las rutas, tamaños y SHA-256 de los dos maestros, los originales tipográficos y el paquete de continuidad. Los maestros se leen desde la raíz. Los dos originales tipográficos se guardan en `.local/sources/` y el paquete de continuidad en `.local/continuidad/`. Los archivos de estas ubicaciones se mantienen fuera del índice de Git, junto con los borradores de páginas y auditorías, el diagnóstico privado y los productos generados. El CSV histórico queda como referencia de auditoría. El inventario Unicode de trabajo se obtiene del JSON maestro.

## Candidata tipográfica 0.005

El perfil experimental usa `cv62=1`. Esta secuencia reconstruye la candidata desde la raíz mediante la receta del paquete extraído y guarda el binario bajo `generated/typography/`.

```powershell
New-Item -ItemType Directory -Force -Path generated/typography | Out-Null
uv run --locked python .local/continuidad/paquete/qrd_font_digitalkhatt_donor/build_from_originals.py .local/sources/ScheherazadeNew-Medium.ttf .local/sources/DigitalKhattV2.otf.zip generated/typography/E-Tajweed-Warsh-Naskh-0.005.ttf
uv run --locked python tools/verify_workspace.py
```

La sección de licencias de la copia privada conserva el texto OFL 1.1 de la base. El perfil registra la huella exacta del binario experimental que se espera obtener.

## Organización

| Ruta | Responsabilidad |
|---|---|
| `sources/` | Manifiestos, huellas y procedencia de los originales. |
| `docs/decisions/` | Decisiones vigentes de V4. |
| `catalogs/` | Paleta y equivalencias gráficas de V4. |
| `schemas/` | Contratos de datos y de auditoría. |
| `tools/extraction/` | Herramientas mecánicas de inspección y validación. |
| `dataset/pages/` | Fragmentos y observaciones QRD por página. |
| `typography/` | Perfil OpenType vinculado a la fuente candidata. |
| `renderer/` | Proyección de observaciones hacia SVG interactivo. |
| `audits/` | Revisiones y evidencia de aceptación. |
| `tests/` | Fixtures y regresiones. |
| `experiments/` | Índice de materiales históricos. |
| `generated/` | Artefactos reproducibles de trabajo local. |

Los materiales de partida y el rechazo del último ensayo de página 3 se localizan desde el [índice de continuidad](experiments/README.md). El dossier ET-V4-BOOTSTRAP-01 contiene el diagnóstico y la propuesta del primer piloto.

## Piloto de Al-Fātiḥah

El candidato de la página coránica 1 está en `dataset/pages/001.json`. La composición utiliza la página física 3 de MASTER-606, la paleta histórica del paquete privado de continuidad y el perfil tipográfico 0.005. El comando coteja las entradas y regenera la vista local a partir de esa revisión de los datos.

```powershell
uv run --locked python -m tools.extraction.fatiha
```

La vista autocontenida queda en `generated/fatiha/index.html` junto con el SVG. Allí pueden seleccionarse palabras, comparar con la imagen nativa y copiar la aleya original. El informe de comprobaciones y la ficha para la revisión independiente quedan en `audits/001.json` y `audits/001.md`. Los datos de página y sus productos se conservan en el área local.

## Preparación de MASTER-606

Las 604 imágenes aprobadas están en `generated/prepare-images-01/result/prepared/`. La [guía de consolidación y restauración](docs/consolidacion-imagenes.md) identifica la carpeta oficial de Drive, los maestros y la extracción de JPEG bajo demanda. El [informe del recorte rectangular](docs/prepare-images-01-rectangular.md) documenta la geometría y las excepciones.

## Localización de marcadores de aleya

La misión AYAH-MARKER-DETECTION-01 dispone de un detector por imagen o por lote, una comprobación de coordenadas y un visor de revisión con los PNG oficiales. El [informe de la misión](docs/ayah-marker-detection-01.md) describe la reproducción, las métricas y los casos pendientes de aprobación.

El propietario aceptó el detector como entrada operativa para AYAH-MARKER-NUMBER-RECOGNITION-01. El [informe de reconocimiento](docs/ayah-marker-number-recognition-01.md) documenta la lectura de los números impresos, el orden por filas y las comprobaciones frente al corpus.

El propietario aprobó el reconocimiento como entrada para AYAH-PAGE-CONTINUATION-01. El [informe de continuidades](docs/ayah-page-continuation-01.md) registra el examen de los 603 límites, las cuatro divisiones y la convención Unicode.

El propietario aprobó los cuatro cortes. [PAGE-TEXT-DATASET-01](docs/page-text-dataset-01.md) documenta la primera edición de la colección textual de MASTER-606 y su mapa de paginación.

## Colección textual operativa

`et-v4-page-text/2` es la única colección textual operativa de MASTER-606. El [informe de cierre](docs/input-data-integrity-close-01.md) registra las comprobaciones y la restauración. El [manifiesto operativo](sources/page-text-release.json) identifica la colección vigente y su antecedente histórico. El [contrato de consumo](docs/page-text-consumption-v2.md) fija las reglas de índices Unicode, numeración y elementos editoriales.

## Paleta de MASTER-606

El [catálogo operativo](catalogs/palette.json) identifica los nueve colores confirmados del texto coránico. El [informe cromático](docs/color-palette-01.md) registra el barrido de los 604 PNG, las muestras y el uso de la herramienta de reconocimiento y comprobación.

## Segmentación experimental por renglones

La [primera prueba de cortes horizontales](docs/line-segmentation-01.md) documenta la página 003, las coordenadas y la verificación de los recortes.

La [validación global de cortes rectos](docs/line-segmentation-02.md) documenta el barrido de las 604 páginas, los conflictos detectados y su revisión visual selectiva.

La [prueba de agrupación B2](docs/line-segmentation-03.md) verifica la unión de bandas a partir del inventario y examina bloques de distintos tamaños.

El [ensayo E1–E4](docs/visual-optimization-01.md) mide la extracción gráfica y cromática y el efecto de la auditoría sobre una muestra reservada.
