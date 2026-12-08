# ET-V4 · WORD-MAPPING-01

El piloto localizó **16 de 16 palabras** en los cuatro renglones de `001/E02`, con recuentos de 4, 4, 5 y 3. La lectura del bloque y la revisión posterior de la imagen anotada las pusieron en correspondencia con los intervalos Unicode originales. Los cuatro marcadores de aleya se mantuvieron separados. La validación no registró omisiones, duplicados, alteraciones textuales ni avisos geométricos en ese bloque.

## Inventario aprobado y fuentes

El propietario aprobó definitivamente E4 en esta misión. El inventario vigente es el publicado en LINE-SEGMENTATION-04. El cargador comprueba el SHA-256 del JSONL y, cuando se suministra el ZIP oficial, también el SHA-256 del archivo. El inventario B2 sigue siendo la referencia geométrica. `prepare`, `record` y `verify` comprueban además el manifiesto activo de `et-v4-page-text/2`, el archivo textual de la página solicitada y el corpus original. `prepare` coteja el PNG y sus píxeles antes de recortarlo. Las huellas de procedencia quedan en los registros. [Índice E4](../sources/line-segmentation-e4.json) · [Colección textual v2](../sources/page-text-release.json).

## Uso

1. `prepare` entrega `block.png` a escala original y `context.json`. El contexto aporta los fragmentos de **una página**, sus marcadores, los elementos editoriales y las palabras candidatas con intervalos semiabiertos de puntos de código absolutos dentro de `aya_text`.
2. La IA visual identifica la primera y última palabra del bloque. Después declara el renglón y la caja de cada palabra mediante un archivo con `block_id`, `first_word`, `last_word` y `words`. Cada elemento de `words` contiene el `id` textual, `row` desde 1 y `box_block` en píxeles locales con origen superior izquierdo. La propuesta admite una `note` por palabra.
3. `crop` extrae una caja del PNG entregado. Un factor entero mayor de uno repite los píxeles por vecino más próximo. La salida comunica el recorte original, su escala y su huella RGB.
4. `record` guarda el texto exacto, su identidad, las cajas locales y las coordenadas del PNG preparado y del JPEG nativo. `verify` vuelve a cargar las fuentes aprobadas y comprueba el registro reconstruido. El archivo se puede entregar al agente principal o al auditor para su revisión visual.

```powershell
uv sync --locked --group ayah-markers
uv run --locked --group ayah-markers python -m tools.word_mapping prepare --inventory inventario-e4.zip --id 001/E02 --output piloto
uv run --locked --group ayah-markers python -m tools.word_mapping crop --image piloto/block.png --box 185 338 404 425 --scale 3 --output ampliacion.png
uv run --locked --group ayah-markers python -m tools.word_mapping record --inventory inventario-e4.zip --proposal proposal.json --output mapping.json
uv run --locked --group ayah-markers python -m tools.word_mapping verify --inventory inventario-e4.zip --mapping mapping.json
```

La herramienta consulta el texto con el [contrato Unicode v2](page-text-consumption-v2.md). Las palabras candidatas se obtienen de intervalos textuales separados por espacios o signos editoriales explícitos. Las palabras conservan el orden y las marcas combinantes del original. Los espacios, controles aislados y ordinales heredados permanecen en los fragmentos exactos de la página. Las basmalas editoriales y las cabeceras se muestran como elementos separados, con sus referencias de v2. La correspondencia de una basmala editorial requiere una fuente textual autorizada con índices propios. El piloto carece de esas aperturas impresas y de aleyas transpaginales.

## Comprobación y tiempos

El verificador detecta huecos o repeticiones dentro del intervalo declarado, texto alterado, cajas repetidas o fuera del bloque y orden incorrecto entre palabras o renglones. Los solapamientos entre cajas o con marcadores y bandas editoriales se comunican como avisos para revisión. La validez de los dos extremos y la correspondencia física de cada caja se comprueban visualmente. El resultado del piloto corresponde a un único lector visual y a un único bloque. La revisión de la imagen anotada confirmó que cada caja contiene la forma de su palabra y que los marcadores permanecen fuera. La prueba se hizo a nivel de palabra.

Las aleyas 4–7 se recompusieron con palabras registradas y separadores originales. El resultado fue idéntico en UTF-8 para sus 183 puntos de código, incluidos espacios no separables y ordinales heredados. Se verificó el PNG del bloque contra el recorte oficial y la ampliación contra la región fuente. Pasaron 69 pruebas del repositorio.

| Operación | Tiempo medido |
| --- | ---: |
| Lectura visual inicial y registro de las cajas | 25,3 s |
| Revisión posterior de la superposición | 19,7 s |
| Preparar PNG y contexto | 0,56 s |
| Generar ampliación | 0,42 s |
| Guardar correspondencias | 0,52 s |
| Verificar correspondencias | 0,51 s |

Los tiempos corresponden a una ejecución y las operaciones CLI incluyen el arranque. La consulta por ID y la traducción de coordenadas permitieron que el lector introdujera únicamente el identificador de palabra, el renglón y la caja. La rejilla de coordenadas y la superposición numerada facilitaron revisar los límites. El ZIP privado conserva el PNG, el contexto, la propuesta, el registro, la ampliación, la imagen anotada y los resultados de validación. El piloto queda pendiente de evaluación del propietario. [Carpeta privada de continuidad](https://drive.google.com/drive/folders/1AxmaPCJQmDF3t8Skas4wsIAcFAsHYMwl).
