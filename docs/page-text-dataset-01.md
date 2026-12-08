# ET-V4 — PAGE-TEXT-DATASET-01

## Colección textual de MASTER-606

Se generó un JSON para cada una de las 604 imágenes aprobadas. La entrega parte de AYAH-PAGE-CONTINUATION-01, aceptada en `424e750d3cca3d6dc51c5a828015e96f41c5d0d1`. Usa MASTER-606 y las misiones aprobadas como autoridad de la distribución visual. Usa `warshData_v2-1.json` como autoridad de texto e identificadores. [Continuidades y cortes Unicode](ayah-page-continuation-01.md) · [Reconocimiento numérico](ayah-marker-number-recognition-01.md)

El generador recorre los marcadores de cada página en el orden RTL verificado. Cada marcador numerado termina la aleya que le corresponde. Los cuatro cortes aprobados añaden el fragmento inicial al final de la página anterior y colocan el fragmento final con su marcador en la siguiente. La verificación reconstruye la asignación desde el orden global de aleyas y los marcadores de terminación, coteja las 603 fronteras y comprueba la geometría referenciada. El campo `page` del corpus se consulta exclusivamente después, en la comparación histórica.

## Contrato de cada página

El esquema `et-v4-page-text/1` está versionado y se incluye en el paquete. Los archivos usan UTF-8 y rutas `pages/001.json` a `pages/604.json`. [Esquema JSON](../schemas/et-v4-page-text-v1.schema.json)

| Campo | Significado |
| --- | --- |
| `page` y `pdf_page` | Imagen preparada y página física de MASTER-606, ambas desde uno |
| `image` | Nombre del PNG oficial, SHA-256, dimensiones y recorte respecto al JPEG nativo |
| `fragments` | Registros en orden de lectura, con `id` global original, `sura`, `ayah`, `kind`, `span_unicode` y `text` |
| `kind` | `complete` para una aleya íntegra, `initial` para su parte anterior al corte y `final` para la parte que termina en la página siguiente |
| `span_unicode` | Intervalo semiabierto `[inicio, fin)` en puntos de código de la cadena completa `aya_text`, con origen cero |
| `numbered_marker` | ID de detección y recuadros aprobados en PNG y JPEG. Su valor es nulo en un fragmento inicial |
| `encoded_signs` | Referencias al carácter terminal original, a `U+06DE` y a `U+06E9`, con intervalos absolutos en la aleya. Cada signo permanece dentro de `text` |
| `editorial` | Bandas verticales aprobadas de cabeceras y los ornamentos vacíos con sus identificadores y coordenadas previas |

`text` es un corte directo de `aya_text`. El carácter terminal codificado se mantiene incluso cuando existe una referencia aparte al ornamento visible. Los cuatro fragmentos iniciales conservan los dos espacios interpalabra al final. Las restantes marcas combinantes, los espacios especiales y los controles de dirección también se preservan. Los recuadros se refieren a los ornamentos y las bandas a las cabeceras observadas. Las referencias de signos codificados son únicamente textuales. La asociación geométrica de palabras y caracteres corresponde a una fase posterior.

## Ejemplos reales

| Archivo en el paquete | Caso | Datos para cotejar |
| --- | --- | --- |
| `pages/001.json` | Página íntegra | PDF físico 3, siete aleyas completas con IDs 1–7 y una cabecera |
| `pages/121.json` | Diferencia de paginación | El ID 746, 5:79, es el primer registro. El corpus histórico indicaba la página 120 |
| `pages/085.json` y `pages/086.json` | Continuidad del ID 536 | `[0,135)` inicial en 085. `[135,230)` final con marcador `p086-01` en 086 |
| `pages/355.json` | Dos continuidades en la misma página | Comienza con el final del ID 2824, `[120,305)`, con marcador `p355-01`. Termina con el inicio del ID 2830, `[0,324)` |

## Validación exhaustiva

| Comprobación | Resultado |
| --- | --- |
| Páginas e imágenes | 604 JSON conformes con el esquema y 604 SHA-256 de PNG cotejados |
| Registros | 6.218, repartidos en 6.210 aleyas completas, 4 fragmentos iniciales y 4 finales |
| Integridad textual | 6.214 de 6.214 cadenas recompuestas byte por byte en UTF-8. 737.012 puntos de código y 1.409.037 bytes preservados |
| Paginación y referencias | 603 límites cotejados, los 4 cortes aprobados y los 6.214 marcadores numerados en sus imágenes correspondientes |
| Editorial | 114 cabeceras, 12 ornamentos vacíos separados de las aleyas, 6.214 caracteres terminales codificados, 435 signos `U+06DE` y 14 signos `U+06E9` |
| Diferencias del corpus histórico | 58 aleyas en 36 páginas implicadas. Trece pasan una página hacia delante y 45 una hacia atrás |
| Pruebas | 45 aprobadas, incluidas siete específicas del dataset |

La verificación lee los archivos escritos y compara sus intervalos, textos, referencias, editorial y orden con las fuentes aprobadas. Además de recomponer cada aleya, coteja el censo de puntos de código y los bytes de cada fragmento. Los hashes del manifiesto se calculan sobre los archivos UTF-8 con saltos LF. La generación a partir de las mismas entradas produce los mismos bytes.

## Restauración histórica de la v1

La v1 se conserva como `dataset-textual-v1.zip` en el checkpoint privado de PAGE-TEXT-DATASET-01, con el mismo identificador de Drive que tenía al publicarse. Para reproducir esta entrega histórica, extraer el ZIP en el directorio indicado en `--dataset`. La colección operativa y su restauración figuran en el [informe de cierre](input-data-integrity-close-01.md).

- `pagination.json` es el mapa definitivo. Indexa las páginas en orden y sus fragmentos por ID global, intervalo y marcador.
- `pagination-differences.json` conserva la relación de las 58 diferencias con el valor original del campo `page`.
- `validation.json` es el informe de las comprobaciones y el censo Unicode.
- `manifest.json` fija las seis huellas de entrada y el tamaño y SHA-256 de los 608 archivos de contenido. El índice privado fija también la huella del propio manifiesto y del ZIP.
- `schema.json` es la copia canónica del contrato que permite validar los JSON extraídos.

Restaurar las imágenes y el manifiesto de PREPARE-IMAGES-01, `recognition.json` y `audit.json` del reconocimiento, `boundary-inventory.json` y `continuations.json` del checkpoint de continuidades y el corpus maestro en su ubicación oficial. El comando admite rutas alternativas para estas entradas.

```powershell
uv sync --locked --group ayah-markers
uv run --locked --group ayah-markers python -m unittest discover -s tests
uv run --locked --group ayah-markers python -m tools.page_text_dataset verify --dataset generated/page-text-dataset-01/history/dataset
uv run --locked --group ayah-markers python -m tools.page_text_dataset generate --dataset generated/page-text-dataset-01/history/reproducido
```

La generación escribe en un directorio temporal, comprueba los 604 JSON y publica el directorio completo en el destino indicado. El destino de generación debe ser nuevo. El comando `verify` comprueba la colección histórica indicada en `--dataset`.
