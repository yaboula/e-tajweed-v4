# ET-V4 — PREPARE-IMAGES-01 — Recorte rectangular

La revisión genera 604 PNG RGB a partir de los flujos JPEG nativos de MASTER-606. El recorte excluye el marco, la cabecera superior exterior, la leyenda inferior y la numeración exterior presente en las páginas normales. Conserva el contenido interior a escala nativa, incluidas las basmalas, los marcadores de aleyas y las cabeceras internas de suras.

## Geometría comprobada

Las coordenadas se expresan como `[x0, y0, x1, y1)` en el JPEG nativo, con origen arriba a la izquierda y límites derecho e inferior exclusivos. El píxel `(x, y)` del PNG corresponde a `(x + x0, y + y0)` en el JPEG decodificado.

| Imágenes | Rectángulo nativo | Tamaño | Motivo |
| --- | --- | --- | --- |
| 001 y 002 | `[184, 181, 817, 1232)` | 633 × 1051 px | Aperturas con marcos anchos. Se corta antes de la leyenda |
| 591 páginas normales | `[30, 48, 970, 1452)` | 940 × 1404 px | Rectángulo común |
| 187 y 250 | `[30, 49, 970, 1452)` | 940 × 1403 px | La cabecera exterior llega a la fila 48 |
| 422, 553 y 556 | `[30, 48, 970, 1454)` | 940 × 1406 px | Trazos interiores más bajos |
| 006, 026, 461, 462, 509 y 560 | `[30, 48, 970, 1455)` | 940 × 1407 px | Trazos interiores más bajos |

El rectángulo común sirve también para las imágenes 426 y 562, cuyos originales miden 1000 × 1533 px, y para las imágenes 003 y 583, donde se desplaza la leyenda. El límite derecho de las 602 páginas normales conserva el trazo próximo al marco de la imagen 264. En 151 y 177 se verificó la separación entre el marco superior y las cabeceras internas que empiezan cerca del límite del recorte.

## Elementos marginales y contactos

| Imagen | Región del original | Observación |
| --- | --- | --- |
| 077 y 315 | `[970, 227, 1000, 307)` | Notas marginales a la derecha del rectángulo. Son visibles en los JPEG originales |
| 565 | `[986, 0, 1000, 17)` | Fragmento incompleto exterior en la esquina superior derecha. Su identidad queda abierta |
| 006 | `[100, 1455, 106, 1457)` | Zona de contacto de un trazo con la línea superior de la leyenda |
| 461 | `[351, 1455, 357, 1458)` | Zona de contacto de un trazo con la línea superior de la leyenda |

En 006 y 461 el recorte conserva el trazo hasta la fila 1454 inclusive. Los píxeles desde la fila 1455 donde el trazo se funde con la línea de la leyenda quedan fuera. Las ampliaciones muestran ese límite en las coordenadas nativas. Las transiciones de color tenues que queden por encima de la línea visible conservan los valores originales del JPEG.

## Verificación

El manifiesto de formato 3 identifica cada imagen, su rectángulo, el modo RGB, las medidas del pie comprobadas en las páginas normales, las exclusiones y los SHA-256 del JPEG, el PNG y el RGB conservado. La verificación compara los bytes del JPEG con su flujo directamente en el PDF y el RGB decodificado del PNG con la matriz recortada del JPEG. El verificador rechaza un canal alfa, una clave de transparencia y cualquier diferencia de tamaño o color.

| Comprobación | Resultado |
| --- | --- |
| JPEG nativos | 604 idénticos a los del checkpoint anterior y a los flujos de MASTER-606. Total de 169.540.878 bytes |
| Entrega rectangular | 604 PNG RGB y 729.888.644 bytes en total |
| Píxeles conservados | 795.846.766 con cero diferencias RGB |
| Límites comprobados | 602 páginas normales, 9 casos de trazos bajos y las 2 aperturas |
| Pruebas automatizadas | 8 aprobadas |
| Extracción, recorte y verificación | 83,054 segundos en el equipo de trabajo |

SHA-256 de `manifest.json` igual a `0a4d568f6568441447e79ec94e1babf3fd0bf46c1a6f80d002fb7aaaa842f189`.

Las evidencias privadas incluyen comparativas de las aperturas y páginas normales, ampliaciones de los 11 ajustes, detalles marginales y un atlas de franjas retiradas de las 602 páginas normales. Las dos aperturas tienen comparativas completas. Los registros de geometría conservan las mediciones de límites y la inspección de los trazos más próximos a la leyenda.

En la copia de trabajo consolidada, la verificación lee las imágenes aprobadas directamente en la ruta oficial.

```powershell
uv sync --locked
uv run --locked python -m unittest discover -s tests -v
uv run --locked python -m tools.prepare_images --output generated/prepare-images-01/result --verify
```

## Ruta oficial

La [guía de consolidación](consolidacion-imagenes.md) fija la carpeta oficial `E-TAJWEED V4 / Imágenes preparadas` y el procedimiento de restauración. El manifiesto de geometría y los 604 PNG de este informe conservan los mismos SHA-256. El índice del checkpoint enlaza los archivos de datos con el commit vigente.

La investigación de marcadores sigue suspendida.
