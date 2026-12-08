# ET-V4 · LINE-SEGMENTATION-03 · Agrupación B2

La variante B2 reproduce las cuatro cifras del propietario. Conserva los 6.343 cortes `safe` del inventario de LINE-SEGMENTATION-02 y elimina 974 `doubtful` y 1.125 `problematic`. Cada bloque abarca el ancho completo del PNG y une bandas consecutivas. Las coordenadas conservan la cobertura de 795.846.766 píxeles en las 604 páginas, sin espacios ni solapamientos. Se verificaron los hashes del inventario de entrada y sus referencias a los PNG. Únicamente se abrieron los PNG de las diez páginas de la muestra.

| Renglones textuales por bloque | Bloques |
| --- | ---: |
| 1 | 5.334 |
| 2 | 1.074 |
| 3 | 269 |
| Más de 3 | 118 |
| **Con texto** | **6.795** |
| Exclusivamente editoriales | 152 |
| **Total** | **6.947** |

El recuento por tamaño usa solo bandas `text`. Hay 51 bloques mixtos con texto y elementos editoriales. Los 118 bloques grandes se distribuyen en 82 de cuatro renglones, 22 de cinco, 10 de seis, uno de siete, dos de ocho y uno de nueve.

## Prueba visual con IA

Se examinaron 11 PNG de una muestra dirigida a escala original. Incluyen tres bloques de un renglón, tres de dos, tres de tres, uno exclusivamente editorial y el mayor bloque textual. En cada imagen se siguió la lectura por renglones y se comprobaron signos pequeños, colores distinguibles, elementos editoriales y focos cercanos a un corte retirado. Las valoraciones se refieren a los casos inspeccionados y los colores son descripciones visuales. Los PNG se cotejaron por bytes RGB con las bandas originales. La revisión de IA se apoya en una muestra dirigida y carece de anotación exhaustiva independiente por glifo.

| Bloque | Renglones | Hallazgo de la inspección |
| --- | ---: | --- |
| 001/B03 | 1 | Se distinguen el signo amarillo fino, la tinta azul y el naranja. El oro del marcador pertenece al ornamento. |
| 003/B02 | 1 | Los signos pequeños próximos al marcador se leen en una sola pasada. Se distinguen el azul, el naranja y el rosa. |
| 006/B09 | 1 | El signo enmarcado, el gris claro y el amarillo se distinguen en el último renglón, incluido su margen inferior. |
| 196/B05 | 2 | El signo que activó un aviso por proximidad se entiende con el trazo del renglón inferior. El contexto permite evitar su atribución al superior. |
| 455/B09 | 2 | El descendente verde antes atravesado se ve continuo. El signo negro y la caja pequeña inmediatamente inferiores siguen separables por forma y posición. |
| 604/B02 | 2 + basmala | La fórmula centrada se distingue de los dos renglones y sus marcadores. Gris claro y azul claro se ven. El límite visual más próximo requiere seguir la línea de base. |
| 006/B03 | 3 | El descendente negro que atravesaba C03 es visible de extremo a extremo. El signo enmarcado y las marcas de color se mantienen a escala legible. |
| 109/B08 | 3 | La kasra `[668,737,686,747]` sigue muy próxima al espacio entre renglones. El bloque permite atribuirla al renglón superior al ver ambos juntos. |
| 119/B02 | 3 | El signo pequeño antes atravesado y sus vecinos quedan completos en la misma imagen. Los signos grises próximos a otros trazos requieren una segunda comprobación. |
| 305/B01 | 0 + cabecera y basmala | Se ve entero el borde antes atravesado en C01. El verde y el dorado del marco se distinguen de la escritura de la basmala por su ubicación. |
| 340/B02 | 9 | En el PNG nativo se distinguen signos grises, amarillos y enmarcados. Seguir nueve renglones requiere un recorrido explícito. Una sola mirada aumenta el riesgo de saltarse signos o confundir dos zonas contiguas. |

Los bloques de uno y dos renglones se pudieron revisar sin buscar contexto fuera de la imagen. En los de tres, la pertenencia de signos grises o aislados se benefició de una comprobación separada de cada renglón. En el bloque de nueve conviene fijar un orden de revisión claro. El tamaño adicional afecta al esfuerzo de inspección y al riesgo de omisión, aunque el PNG conserve el detalle a escala original.

## Eficiencia y recomendación

B2 entrega 6.947 unidades de imagen en lugar de las 9.046 bandas de origen, una reducción del **23,20 %** para un flujo que solicite una revisión por imagen. La muestra reúne 30 bandas previas en 11 imágenes. El área total de cada página sigue siendo la misma. Esta es una reducción de unidades de revisión. La prueba visual no ofrece una medición controlada de latencia, gasto ni precisión. **6.677 de los 6.795 bloques con texto (98,26 %) tienen entre uno y tres renglones.**

La evidencia favorece usar B2 como unidad visual para bloques de hasta tres renglones si el propietario aprueba el paso siguiente. Conviene mantener la revisión por renglones dentro de cada bloque y verificar expresamente pertenencia y elementos editoriales antes de aceptar una observación. Los 118 bloques de mayor tamaño permanecen en el inventario como grupo pendiente de evaluación posterior.

## Reproducción

Usar `inventario-y-validacion.zip` de [LINE-SEGMENTATION-02](line-segmentation-02.md) y un directorio de salida nuevo. `--samples` es opcional y lee solo los PNG seleccionados. Las ejecuciones con y sin las muestras produjeron el mismo inventario B2 por SHA-256 (`0b67b27695c20fb2672a5214872a9dac8d009313fb3aff016854408077ad6e69`). Una segunda ejecución con muestras reprodujo los 14 archivos, incluidos los 11 PNG. Pasaron 59 pruebas automatizadas.

```powershell
uv sync --locked --group ayah-markers
uv run --locked --group ayah-markers python -m tools.line_blocks --inventory generated/line-segmentation-02/publish/inventario-y-validacion.zip --samples --output generated/line-segmentation-03/result
```

El checkpoint privado `E-TAJWEED V4 / Checkpoints / ET-V4 — LINE-SEGMENTATION-03` contiene la comparativa, los 11 PNG a escala original, sus coordenadas y el inventario de bloques. El trabajo queda en prueba para evaluación del propietario.
