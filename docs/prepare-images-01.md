# ET-V4 — PREPARE-IMAGES-01

Este informe conserva los hallazgos de la prueba con transparencia. La [guía de consolidación](consolidacion-imagenes.md) contiene las rutas y el procedimiento vigentes para el recorte rectangular aprobado.

MASTER-606 contiene una imagen JPEG RGB por página coránica. Se trabajó con las imágenes 001 a 604 de las páginas físicas 3 a 606. Cada JPEG se conserva con los mismos bytes del flujo `/DCTDecode` del PDF. El SHA-256 de MASTER-606 se comprueba antes y después de procesarlo.

## Geometría medida

Hay 602 imágenes nativas de 1000 × 1531 px y dos de 1000 × 1533 px, las 426 y 562. Las aperturas 001 y 002 comparten un marco ancho con un área interior rectangular. Se inspeccionaron ambas aperturas por separado. Su recorte `[184, 181, 817, 1349)` produce un PNG RGB de 633 × 1168 px.

Las 602 páginas normales tienen la cabecera dentro de la franja ornamental superior. Las dos cajas de la leyenda inferior y el número impreso también interrumpen el marco. Retirar esas franjas mediante un rectángulo único cortaría contenido. Se conserva la altura nativa y se retira el marco con un recorte lateral y un conjunto de rectángulos transparentes. Los paneles y elementos interiores mantienen su posición relativa y su color.

| Medición en páginas normales | Resultado |
| --- | --- |
| Remate lateral interior del marco, medido por la línea verde | Fin en `x = 28–29` a la izquierda e inicio en `x = 970–973` a la derecha |
| Panel izquierdo de cabecera | Inicio de `x = 105–110` y fin exclusivo de `x = 294–579` |
| Panel derecho de cabecera | Inicio de `x = 699–704` y fin exclusivo de `x = 889–894` |
| Últimas filas de la franja superior, fuera de los paneles | Se usa el límite exclusivo fijo `y = 48` y un margen de 2 px alrededor de los paneles |
| Inicio de la regla superior de la leyenda | `alto − 75` en 600 páginas, `alto − 77` en 003 y `alto − 74` en 583 |
| Ornamentación de la abertura central del pie | Banda medida de hasta 28 filas desde la regla. El corte incluye un margen hasta la fila exclusiva `regla + 30` |
| Cuatro líneas verticales de las leyendas | Se midieron los trazos y sus bordes claros en las 602 páginas. Cada línea queda dentro de un margen de 2 px alrededor de su trazo principal |

| Imagen o grupo | Tratamiento |
| --- | --- |
| 001 y 002 | Recorte rectangular en los dos marcos de apertura |
| 426 y 562 | Conservación de la altura de 1533 px |
| 003 y 583 | Ajuste según la posición medida de la leyenda |
| 070 | La leyenda derecha llega a `x = 975` en sus píxeles de borde. Su recorte conserva hasta `x = 976` inclusive |
| 587, 591, 595–604 | Panel izquierdo ampliado para cabeceras contiguas |
| 077 y 315 | Preservación de las notas visibles hasta el límite derecho del JPEG. Las filas nativas `[227, 307)` incluyen un pequeño margen de seguridad alrededor de las notas |
| 565 | Preservación de una marca incompleta en el extremo superior derecho, dentro de `[986, 0, 1000, 17)`. Su identidad queda abierta |

El ancho preparado es de 953 px en las páginas normales y de 976 px en 077, 315 y 565. Las páginas conservan su escala nativa. Los píxeles transparentes tienen alfa 0 y los píxeles conservados tienen alfa 255. En las aperturas se usa RGB. El origen nativo es la esquina superior izquierda y los límites derecho e inferior son exclusivos. Para un píxel conservado, `x_preparado = x_nativo − x0` y `y_preparado = y_nativo − y0`, con `(x0, y0)` tomado del rectángulo de esa imagen. Los rectángulos transparentes se registran también en coordenadas nativas.

## Verificación y evidencia

El `manifest.json` registra para cada imagen la página física y el identificador de su imagen en el PDF, las dimensiones, el recorte, las zonas transparentes, los límites de las leyendas, las excepciones, los SHA-256 del JPEG y del PNG y el SHA-256 del RGB conservado en orden de lectura por filas. La verificación vuelve a leer los JPEG desde MASTER-606 y exige igualdad de bytes. Decodifica cada PNG y exige coincidencia RGB de cada píxel conservado y coincidencia exacta de la máscara.

| Comprobación | Resultado |
| --- | --- |
| Extracción nativa | 604 JPEG distintos, 169.540.878 bytes en total y cero diferencias con sus flujos en el PDF |
| Entrega preparada | 604 PNG, 785.985.474 bytes en total |
| Igualdad de color | 850.930.133 píxeles conservados con cero diferencias RGB |
| Área retirada | 73.797.867 píxeles de marco y margen exterior |
| Ejecución completa de extracción, preparación y comprobación | 137,287 segundos en el equipo de trabajo |
| Pruebas automatizadas | 7 aprobadas |

La geometría se cotejó en las 602 páginas normales mediante las dos cabeceras y la leyenda. El atlas privado muestra las zonas retiradas de todas ellas. El control de color detuvo la primera pasada en la imagen 565 y la inspección confirmó una marca incompleta en el original. La entrega conserva esa marca. La revisión visual de la leyenda de la 070 motivó la medición de sus cuatro bordes en todas las páginas normales. El ajuste conserva 130.423 píxeles adicionales en torno a las leyendas de todo el conjunto.

Se revisaron las 157 ampliaciones correspondientes a los 160 puntos de color u oscuridad que señaló el filtro en 128 imágenes. Todos esos puntos aparecen dentro de los motivos ornamentales. En las dos aperturas también se revisaron las cuatro esquinas y se comparó el perímetro excluido, con una diferencia máxima de 9 niveles por canal entre los dos originales. Las comparativas visuales incluyen las aperturas, las cabeceras ampliadas, ambas alturas, las excepciones de margen y los contornos de la leyenda.

El SHA-256 de `manifest.json` es `3efe3a6fdabb995d163cd3739dc97a3c955fe69d471bc0a87b422438660d2238`.

Desde la raíz del repositorio se puede reproducir un conjunto nuevo o verificar la entrega existente con el entorno fijado por `uv.lock`.

```powershell
uv sync --locked
uv run --locked python -m unittest discover -s tests -v
uv run --locked python -m tools.prepare_images --output generated/prepare-images-01/result --verify
```

Para generar la entrega en otra ruta, usa `--output` con una carpeta vacía y omite `--verify`. El modo de verificación lee las imágenes y el manifiesto sin escribirlos.

## Continuidad en GitHub y Drive

GitHub conserva el código, pruebas, documentación, decisiones e historial de cada misión en su rama de trabajo. El checkpoint privado de Google Drive conserva los maestros autorizados, los resultados y las evidencias. Los archivos con material del proyecto se mantienen en el área privada que controla el propietario. Antes de dar por cerrada cada misión se coteja la referencia publicada de GitHub con el commit local y se leen de vuelta los tamaños, SHA-256 y permisos en Drive.

La ruta en Drive es `E-TAJWEED V4 / Checkpoints / ET-V4 — PREPARE-IMAGES-01`. Su `checkpoint.json` identifica la rama, el commit y los archivos con sus enlaces, tamaños, hashes y destinos de restauración. Los maestros se guardan bajo `E-TAJWEED V4 / Fuentes maestras`. La restauración se puede hacer desde un equipo nuevo con el commit de GitHub o desde el archivo Git del checkpoint.

1. Obtén el `checkpoint.json` de Drive desde una cuenta autorizada. Recupera el commit que indica. Descarga los originales y los paquetes del checkpoint y coteja sus tamaños y SHA-256 con el índice.
2. Coloca los originales en los destinos especificados en el índice. Reconstruye `tajwid-warsh.pdf` concatenando `tajwid-warsh.pdf.part01` y `tajwid-warsh.pdf.part02` en ese orden. Conserva los 170.337.614 bytes y verifica el SHA-256 `49d1eb9d9fc4eec031c43abc125ee7767059f6309d4d683b88374d166fa93b44` antes de usarlo. La división en dos respeta el límite de 100 MiB por carga del conector de Drive.
3. Extrae los ZIP de datos, evidencias y estado previo desde la raíz restaurada. Copia `manifest.json` al destino indicado. El paquete histórico se extrae en `.local/continuidad/paquete/`. Ejecuta la verificación con el comando anterior y coteja el manifiesto recuperado.

La aceptación de los recortes corresponde a la revisión con el propietario. La investigación de marcadores continúa suspendida.
