# ET-V4 · COLOR-PALETTE-01

La paleta `QRD-PALETTE` 1.0.0 confirma **nueve colores de escritura** en MASTER-606. Los identificadores del borrador se conservan. Los RGB se midieron en los PNG aprobados y representan la tinta muestreada tras la decodificación del JPEG maestro. El [catálogo operativo](../catalogs/palette.json) registra los umbrales, las coordenadas de las muestras y el tratamiento de la incertidumbre.

| ID | Color | RGB | HEX |
| --- | --- | --- | --- |
| `black` | Negro | 0, 0, 0 | `#000000` |
| `gray` | Gris | 159, 159, 159 | `#9F9F9F` |
| `blue_dark` | Azul oscuro | 2, 104, 144 | `#026890` |
| `blue_light` | Azul claro | 3, 165, 241 | `#03A5F1` |
| `green` | Verde | 12, 160, 57 | `#0CA039` |
| `orange` | Naranja | 239, 140, 28 | `#EF8C1C` |
| `yellow` | Amarillo | 197, 166, 26 | `#C5A61A` |
| `magenta_dark` | Magenta oscuro | 174, 0, 91 | `#AE005B` |
| `pink` | Rosa | 221, 0, 122 | `#DD007A` |

## Barrido y comprobación

Se leyeron **795.846.766 píxeles** de 604 PNG con SHA-256 cotejado. La geometría de `et-v4-page-text/2` permite separar las bandas de cabecera y las cajas de marcadores, ornamentos vacíos y basmalas, todas con un margen de seis píxeles. En el área restante se analizaron **740.907.606 píxeles** mediante histogramas RGB de paso 8 por canal. Se comparó el histograma completo con el de vecindades de baja variación local. Esto permite examinar tanto los núcleos cromáticos como los trazos finos y las transiciones.

Los nueve máximos cromáticos locales de baja variación que superaron el mínimo de nueve píxeles por celda correspondieron a siete tintas cromáticas. Tres máximos pertenecieron al amarillo, confirmado en trazos finos, y el resto correspondió a una tinta cada uno. El negro y el gris se examinaron en el eje neutro y se corroboraron en núcleos de trazos. De los 17 máximos cromáticos del histograma sin filtro espacial, once quedaron fuera de los umbrales. Se revisaron cuatro recortes por máximo. En ellos se observaron variaciones de tintas ya catalogadas, halos claros o mezclas de bordes, entre ellas naranja con negro y rosa con negro. Las coordenadas y recortes de esa revisión se conservan en las evidencias privadas.

La mediana por canal de tres muestras de calibración fija cada RGB. Otras tres muestras por color proceden de páginas múltiplos de cinco, excluidas de esa estimación. Pasaron **54 comprobaciones de tinta** y **10 controles** de fondo, bordes, halos o geometría editorial. Las muestras se eligieron para cubrir colores y casos de control. Las métricas describen la evidencia inspeccionada y los histogramas del corpus, con un alcance distinto al de una prueba de recuperación aleatoria por glifo.

La distancia de los puntos comprobados a su representante llegó a **10,0 ΔE76**. En las siete tintas cromáticas, la mediana de la corona de un píxel alrededor del núcleo identificado varió entre **13,7 y 29,2 ΔE76** según la tinta. La corona puede incluir papel o tinta adyacente. Estos datos cuantifican variación dentro de la imagen disponible. El original rasterizado incorpora tanto la compresión JPEG como las transiciones de borde, de modo que sus contribuciones individuales quedan indeterminadas. Las 54 pruebas automatizadas pasaron, y el piloto histórico de Al-Fātiḥah conserva su paleta y procedencia anteriores.

## Interpretación y uso

El reconocedor mide la distancia euclídea en CIELAB con OpenCV en coma flotante. Acepta una tinta cuando satisface el radio de su clase, queda a una ventaja mínima de **3,5 ΔE76** frente a la segunda opción y cuenta con apoyo local. Rosa y magenta oscuro son la pareja más próxima, a unos **16,8 ΔE76** entre representantes. En una región sin apoyo suficiente, el píxel queda `unresolved`. Los fondos claros compatibles y las regiones editoriales conocidas reciben estados propios. [Conversión RGB–CIELAB de OpenCV](https://legacy-docs.opencv.org/4.x/de/d25/imgproc_color_conversions.html)

El verde de las cabeceras puede coincidir con el verde textual y el dorado puede caer dentro del margen del amarillo. La separación depende de la geometría y del contexto. Las cajas de v2 cubren las cuatro familias editoriales conocidas por esta herramienta. Otros elementos editoriales requieren que el consumidor delimite la región textual, incluso si su color resulta compatible. El criterio cromático tampoco resuelve por sí solo los componentes de un glifo ni la interpretación de un حكم التجويد. En trazos delgados el resultado puede ser parcial por falta de píxeles interiores suficientes.

La herramienta admite una caja de una página y la API `Palette.classify_image(rgb, body)` admite un recorte y su máscara booleana. Devuelve índices de `Palette.ids` o los estados `UNKNOWN`, `BACKGROUND` y `EDITORIAL`. `Palette.classify_rgb` comprueba compatibilidad cromática aislada. Para reproducir el barrido y la hoja de muestras, restaure los PNG y la colección v2 según el [cierre de preparación](input-data-integrity-close-01.md) y ejecute estos comandos.

```powershell
uv sync --locked --group ayah-markers
New-Item -ItemType Directory -Force -Path generated/color-palette-01 | Out-Null
uv run --locked --group ayah-markers python -m tools.color_palette survey --output generated/color-palette-01/histograms.npz
uv run --locked --group ayah-markers python -m tools.color_palette verify --histograms generated/color-palette-01/histograms.npz --output generated/color-palette-01/validacion-palette.json --sheet generated/color-palette-01/muestras-palette.png
uv run --locked --group ayah-markers python -m tools.color_palette inspect --page 225 --box 574 224 605 251 --output generated/color-palette-01/consulta.json
uv run --locked --group ayah-markers python -m unittest discover -s tests
```

El checkpoint privado `E-TAJWEED V4 / Checkpoints / ET-V4 — COLOR-PALETTE-01` conserva `muestras-palette.png`, las mediciones y los recortes de validación, junto con las huellas y las rutas de restauración. La extracción cromática del dataset y la catalogación de equivalencias gráficas quedan pendientes de sus respectivas fases.
