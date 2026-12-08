# ET-V4 · Verificación y cierre de la preparación global

**8 de diciembre de 2026. Aprobada `et-v4-page-text/2` como única colección textual operativa de MASTER-606.** La fase de preparación global queda cerrada conforme a las seis decisiones del propietario. El paquete promovido conserva exactamente los bytes de la candidatura `a3c92b79164c1b7fb89d9965cbb4fcf36ab89d92`. La promoción se registra aparte en el [manifiesto operativo](../sources/page-text-release.json).

## Estado de los hallazgos

| Hallazgo | Estado | Evidencia de cierre |
| --- | --- | --- |
| H01 · Basmalas | Conforme | 113 fórmulas independientes en 97 páginas, con 21 en la página siguiente a su cabecera. La búsqueda a resolución completa de los PNG usa ejemplos alternativos de las páginas 002 y 604 y ventanas derivadas de la cabecera y el primer marcador de cada sura. Las 113 coincidencias caen dentro de sus cajas declaradas. Similitud mínima de 0,738748. La sura 9 carece de registro y su control de píxeles obtuvo 0,153095. |
| H02 · Unicode y ordinales | Conforme | 6.218 fragmentos cotejados con el maestro. Los 6.214 ordinales heredados permanecen en el original y quedan fuera de los intervalos de correspondencia textual. El número impreso se obtiene de `ayah`. Las pruebas rechazaron todas las normalizaciones que modificaban un fragmento, con 5.680 casos NFC, 5.897 NFD, 6.218 NFKC y 6.218 NFKD. |
| H03 · Recorte | Excepción aceptada y preservada | Los PNG y el manifiesto son idénticos a los aprobados. Se conservan documentados el contacto con la leyenda en 006 y 461 y las notas marginales en 077 y 315. [Informe del recorte](prepare-images-01-rectangular.md) |
| H04 · Geometría | Conforme | La comprobación de píxeles valida 6.214 marcadores numerados, 12 interiores vacíos, 114 bandas y 113 basmalas. El desplazamiento compartido de 90 px de `p001-01` superó la validación estructural y falló contra el PNG. Se rechazaron otros seis desplazamientos geométricamente coherentes, tres de elementos numerados y tres de interiores vacíos. |
| H05 · Equivalencia gráfica | Trasladada por decisión del propietario | Conservadas las 12 referencias de interiores vacíos, las 435 de `U+06DE` y las 14 de `U+06E9`. La identificación gráfica queda registrada como pendiente en `validation.json`. |
| H06 · Marca exterior de 565 | Excepción aceptada y preservada | Se conserva el recorte aprobado y la referencia a la evidencia en el JPEG físico 567. La identidad de la tinta exterior permanece abierta. [Informe del recorte](prepare-images-01-rectangular.md) |

## Preservación y regresión

| Comprobación | Resultado |
| --- | ---: |
| Archivos de página y PNG con SHA-256 cotejado | 604 |
| Aleyas recompuestas con igualdad exacta frente al maestro | 6.214 |
| Registros de fragmento | 6.218 |
| Puntos de código y bytes UTF-8 conservados | 737.012 y 1.409.037 |
| Fronteras de página cotejadas con el inventario aprobado | 603 |
| Pruebas automatizadas aprobadas | 49 |

En los 604 JSON, las únicas diferencias respecto a v1 fueron el identificador de esquema y `editorial.opening_basmalas`. El índice conserva sus asignaciones y la comparación histórica de paginación es idéntica por bytes. El comando histórico verificó también la v1. Los cuatro cortes conservan sus posiciones sobre el original y los separadores de las primeras páginas.

| Frontera | ID de aleya | Corte Unicode |
| --- | ---: | ---: |
| 085–086 | 536 | 135 |
| 317–318 | 2434 | 162 |
| 354–355 | 2824 | 120 |
| 355–356 | 2830 | 324 |

El verificador completo ejecutado sobre el ZIP recuperado de Drive terminó en 106,215 segundos. La regeneración desde los insumos fijados produjo los mismos 610 archivos por SHA-256. El contraste adicional de las aperturas se hizo por código con recortes alternativos y una muestra visual de las evidencias ya publicadas. El control geométrico corrobora cada referencia declarada con el raster. El barrido que inventarió los ornamentos corresponde a la misión de detección ya aprobada.

## Restauración y continuidad

1. Recuperar la rama `codex/input-data-integrity-close-01` de GitHub o el `codigo.bundle` del checkpoint privado. El checkpoint identifica el commit de cierre y los índices de preparación, detección, reconocimiento, continuidades y auditoría.
2. Leer el [manifiesto operativo](../sources/page-text-release.json). Cotejar tamaño y SHA-256 de `dataset-textual-v2.zip` en `E-TAJWEED V4 / Corpus textual por páginas`. Extraerlo en `generated/input-data-integrity-resolution-01/dataset/`.
3. Restaurar los maestros y los 604 PNG mediante la [guía de imágenes](consolidacion-imagenes.md), y los resultados de detección, reconocimiento y continuidades desde sus checkpoints. Restaurar el ZIP de evidencia de la auditoría como `.local/continuidad/evidencias-auditoria.zip`. Para el cotejo histórico, recuperar el ZIP v1 desde el checkpoint de PAGE-TEXT-DATASET-01.
4. Ejecutar el verificador y las comprobaciones de aceptación desde la raíz del repositorio.

```powershell
uv sync --locked --group ayah-markers
uv run --locked --group ayah-markers python -m unittest discover -s tests
uv run --locked --group ayah-markers python -m tools.page_text_dataset_v2 verify
uv run --locked --group ayah-markers python -m tools.audit_text_closure --output .local/cierre-independiente.json
uv run --locked --group ayah-markers python -m tools.audit_text_resolution --v1-zip .local/continuidad/dataset-textual-v1.zip --output .local/cierre-regresion.json
```

El [contrato de consumo](page-text-consumption-v2.md) y el [esquema v2](../schemas/et-v4-page-text-v2.schema.json) rigen el uso de los archivos. `checkpoint-cierre.json` y `evidencias-cierre.zip` se conservan en `E-TAJWEED V4 / Checkpoints / ET-V4 — INPUT-DATA-INTEGRITY-AUDIT-01 — CIERRE`, junto con la referencia al informe de [resolución técnica](input-data-integrity-resolution-01.md). La correspondencia gráfica y la extracción cromática quedan pendientes de la fase correspondiente.
