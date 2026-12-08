# ET-V4 · INPUT-DATA-INTEGRITY-RESOLUTION-01

Este informe registra la entrega técnica de la candidatura. El [informe de cierre definitivo](input-data-integrity-close-01.md) registra su aceptación y las rutas vigentes. La base comparada en esta entrega es `4c981c3b6a9c95185bcc3a57e35a145c7c4d7610`. La revisión independiente de referencia es `b5c09cb1dbad784d5d2dbffd0ab2168fa75db53f`.

| Hallazgo | Tratamiento | Comprobación |
| --- | --- | --- |
| H01 · Basmala | Resuelto técnicamente en `et-v4-page-text/2` | 113 regiones editoriales en 97 páginas. Cada región tiene identificador estable por sura, página de cabecera y cajas en PNG y JPEG. 21 aperturas están en la página siguiente a su cabecera. La generación recupera la asociación del ZIP auditado y la verificación contrasta cada caja con la plantilla en el raster aprobado |
| H02 · Ordinal y Unicode | Resuelto técnicamente mediante el contrato de consumo | Se conserva el original. `ayah` decide el número impreso. El intervalo terminal se excluye de la correspondencia textual y el punto de código se conserva en `text`. Se verifican los 6.218 fragmentos contra el maestro y se rechazan transformaciones que alteren la secuencia |
| H03 · Recorte | Riesgo aceptado por el propietario | 006 y 461 conservan el contacto con la leyenda inferior según el rectángulo aprobado. Las notas marginales de 077 y 315 quedan fuera. MASTER-606 conserva las regiones nativas para cotejo |
| H04 · Cajas compartidas | Resuelto técnicamente para el caso demostrado | La validación relee 6.214 números, comprueba los 12 interiores vacíos y ajusta la forma de los 6.226 ornamentos en sus PNG. El desplazamiento compartido de 90 px de `p001-01` supera los controles estructurales originales y falla al contrastarlo con el raster |
| H05 · Ornamentos y signos | Trasladado a la correspondencia gráfica | Se conservan las 12 referencias de interiores vacíos, las 435 de U+06DE y las 14 de U+06E9. `validation.json` mantiene explícito que su identificación o equivalencia gráfica está pendiente |
| H06 · Esquina exterior 565 | Riesgo aceptado por el propietario | Se conserva la exclusión aprobada y la evidencia del JPEG físico 567. La identidad de la tinta exterior queda abierta |

[Contrato de consumo](page-text-consumption-v2.md) · [Esquema v2](../schemas/et-v4-page-text-v2.schema.json) · [Preparación rectangular y sus excepciones](prepare-images-01-rectangular.md) · [Hallazgos de la auditoría](https://github.com/yaboula/e-tajweed-v4/blob/b5c09cb1dbad784d5d2dbffd0ab2168fa75db53f/docs/input-data-integrity-audit-01/hallazgos.md)

## Comprobaciones de regresión

El comparador de entrega comprueba la huella del ZIP v1 oficial. Recorre sus 604 JSON frente a la v2, verifica que las diferencias se limitan a la versión de esquema y a la lista `opening_basmalas`, y coteja el índice de paginación con la nueva versión del esquema. La comparación histórica de paginación es idéntica por bytes. El verificador v2 comprueba los SHA-256 de los 604 PNG y reconstruye las 6.214 aleyas a partir de 6.218 fragmentos. Se preservan 737.012 puntos de código, 1.409.037 bytes UTF-8 y los cuatro cortes.

| Frontera | ID | Corte Unicode original |
| --- | ---: | ---: |
| 085–086 | 536 | 135 |
| 317–318 | 2434 | 162 |
| 354–355 | 2824 | 120 |
| 355–356 | 2830 | 324 |

La prueba adversarial mueve conjuntamente la caja y el centro de `p001-01` en la detección y el reconocimiento, y su caja en los datos de página. Los SHA-256 de las entradas finales protegen los archivos publicados. La prueba llama deliberadamente a los controles estructurales en memoria para medir por separado si la nueva comprobación de píxeles detecta el error con las coordenadas internas de acuerdo.

## Decisiones de implementación

- La localización de cada basmala se toma del barrido auditado. Las cajas de v2 añaden un margen horizontal de 12 px y vertical de 4 px a la coincidencia calculada a media resolución. Se expresan en coordenadas nativas y preparadas. La verificación exige similitud normalizada de al menos 0,70 en la ventana auditada. Por ejemplo, `basmala-s010` está en 208 y apunta a la cabecera de 207. La asociación de los caracteres dentro de la caja queda pendiente.
- Las cajas de ornamentos se comparan directamente con las plantillas oficiales de la forma y se vuelve a leer su inscripción en la caja declarada. Las bandas de cabecera se detectan de nuevo en el PNG. La tolerancia del ajuste permite la diferencia esperada entre el contorno localizado y la plantilla. Los checks comparten el banco original de formas y dígitos, por lo que su alcance es corroborar la posición y la inscripción declaradas. La enumeración independiente de ornamentos ausentes queda fuera de esta resolución.
- La rama muestra la colección candidata en `et-v4-page-text/2`. La rama de producción, el esquema v1 y el comando histórico mantienen su función. El manifiesto v2 identifica el commit anterior, su manifiesto y la evidencia auditada. La colección candidata se publica solo en su checkpoint privado. Tras la revisión y aprobación, el índice operativo debe apuntar a v2 y v1 conservarse como referencia histórica fuera de la colección activa.

## Restauración y ejecución

Restaurar las entradas fijadas en el índice de PAGE-TEXT-DATASET-01 según su [guía](page-text-dataset-01.md), incluidas las imágenes y sus manifiestos, el reconocimiento y la continuidad. Restaurar también `detections.json` del índice de AYAH-MARKER-DETECTION-01 en `generated/ayah-marker-detection-01/`. Colocar `evidencias-auditoria.zip` del checkpoint de la auditoría en `.local/continuidad/`. Para la prueba comparativa, descargar el ZIP original v1. El checkpoint privado de la candidatura conserva los enlaces y huellas.

```powershell
uv sync --locked --group ayah-markers
uv run --locked --group ayah-markers python -m unittest discover -s tests
uv run --locked --group ayah-markers python -m tools.page_text_dataset_v2 generate
uv run --locked --group ayah-markers python -m tools.page_text_dataset_v2 verify
uv run --locked --group ayah-markers python -m tools.audit_text_resolution --v1-zip .local/continuidad/dataset-textual-v1.zip --output .local/resolution-checks.json
```

Para restaurar la colección candidata en lugar de generarla, cotejar el tamaño y la huella de su ZIP registrados en el checkpoint, extraerlo en `generated/input-data-integrity-resolution-01/dataset/` y ejecutar `verify`. El comando comprueba el manifiesto, el esquema, el contrato de consumo incluido y todos los registros. Las rutas alternativas se indican mediante `--help`. La prueba comparativa y el verificador completo cubren comprobaciones diferentes.
