# ET-V4 · LINE-SEGMENTATION-04 · Agrupación E4

E4 obtiene **1.683 unidades de cuatro renglones** al agrupar bloques consecutivos del inventario B2 aprobado. El total pasa de **6.947 a 2.526 unidades**, una reducción del **63,64 %**. La agrupación conserva los 8.819 renglones textuales y las 227 bandas editoriales en las 604 páginas.

## Criterio y resultado

La optimización se hace por página con programación dinámica. Primero maximiza las unidades de exactamente cuatro renglones textuales. Entre soluciones con el mismo máximo, minimiza el total de unidades y luego favorece un reparto equilibrado de los bloques restantes al minimizar la suma de las diferencias cuadráticas respecto a cuatro. Los empates finales se resuelven eligiendo el primer final de bloque en orden de página. Una unidad de más de cuatro renglones contiene un solo bloque B2 con texto. Puede incorporar una banda editorial contigua sin sumar renglones textuales. Las cabeceras y las basmalas conservan su tipo, número de banda y cajas originales en ambos sistemas de coordenadas.

| Renglones textuales por unidad | B2 | E4 |
| --- | ---: | ---: |
| 0, solo editorial | 152 | 0 |
| 1 | 5.334 | 173 |
| 2 | 1.074 | 190 |
| 3 | 269 | 444 |
| 4 | 82 | 1.683 |
| 5 | 22 | 22 |
| 6 | 10 | 10 |
| 7 | 1 | 1 |
| 8 | 2 | 2 |
| 9 | 1 | 1 |
| **Total** | **6.947** | **2.526** |
| **Proporción de cuatro renglones sobre el total** | **1,18 %** | **66,63 %** |

Los 807 bloques con uno a tres renglones son los remanentes del agrupamiento. Las 36 unidades de cinco a nueve renglones provienen de bloques B2 indivisibles. En `342/E01`, la unidad de cinco renglones incorpora una basmala contigua, con su caja original registrada por separado. Los otros 35 bloques largos conservan su caja B2 completa. `340/E02` contiene nueve renglones. El total de unidades mixtas pasa de 51 a 133. La reducción medida corresponde al número de imágenes que se entregarían al agente. El tiempo, los tokens y la precisión visual no se volvieron a medir.

## Verificación

- Se comprobaron las 604 particiones contra B2 y el manifiesto oficial. Cada página conserva su ancho completo y sus intervalos verticales son contiguos, sin huecos ni solapamientos. Se cubren exactamente las **795.846.766 posiciones de píxel** originales. Las cajas nativas corresponden a la traslación documentada del recorte oficial.
- Los 1.922 cortes internos de E4 son un subconjunto de los 6.343 cortes seguros de B2. Se retiraron 4.421. Los 974 cortes dudosos y 1.125 problemáticos excluidos por B2 siguen ausentes. Se conserva el orden de cada banda, incluidas las **114 cabeceras** y **113 basmalas**.
- Una comprobación independiente enumeró 1.070.424 particiones permitidas en total, por página, y confirmó el objetivo óptimo en las 604 páginas. Una segunda construcción reprodujo el inventario y las estadísticas byte por byte. Pasaron 63 pruebas del repositorio.
- Una comprobación RGB independiente recompuso las páginas 001, 003, 305, 340, 342 y 604 sin alterar un byte de píxel y cotejó seis recortes generados bajo demanda. La conservación global se demuestra por la partición de coordenadas. La comprobación de píxeles decodificados se limita a estas seis páginas. Las cajas editoriales describen las bandas del inventario B2, con la misma precisión de origen.

## Reproducción y recorte bajo demanda

Restaurar el manifiesto y los PNG oficiales según la [guía de consolidación](consolidacion-imagenes.md). La construcción y la comprobación global leen el ZIP privado de B2 y el manifiesto. Solo `crop` abre la imagen solicitada. Acepta el ZIP E4 o su `bloques.jsonl`, verifica la identidad del PNG y deja un PNG RGB a resolución original. También devuelve por salida estándar sus coordenadas, su procedencia y el hash de píxeles del recorte. Cada ID usa el patrón `PPP/ENN`, con página y posición en orden vertical dentro de la página.

```powershell
uv sync --locked --group ayah-markers
uv run --locked --group ayah-markers python -m tools.line_blocks_e4 build --b2 inventario-b2.zip --output generated/line-segmentation-04/restaurado
uv run --locked --group ayah-markers python -m tools.line_blocks_e4 verify --b2 inventario-b2.zip --inventory inventario-e4.zip
uv run --locked --group ayah-markers python -m tools.line_blocks_e4 crop --inventory inventario-e4.zip --id 305/E01 --output p305-e01.png
```

El inventario, las estadísticas y la evidencia automática se conservan en Drive privado. Los bloques pueden regenerarse desde sus coordenadas. El [índice de restauración](../sources/line-segmentation-e4.json) localiza el inventario y el checkpoint y recoge la aprobación definitiva de E4 registrada en [WORD-MAPPING-01](word-mapping-01.md).
