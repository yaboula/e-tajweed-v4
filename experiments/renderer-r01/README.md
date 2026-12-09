# Sondas de ET-V4-RENDERER-R01

Estas tres sondas registran observaciones de investigación. El [informe técnico](../../docs/et-v4-renderer-r01.md) documenta el método y el alcance de cada resultado.

Desde la raíz del repositorio, usar Python 3.14 y las dependencias de uv.lock. Las rutas de los ejemplos apuntan a recursos privados proporcionados localmente. El directorio de resultados debe quedar fuera del control de versiones.

~~~powershell
uv sync --locked
uv run --locked python experiments/renderer-r01/censo_mapeo_legado.py --pages 'privado/dataset-v2/pages' --font 'privado/E-Tajweed-Warsh-Naskh-0.005.ttf' --out 'privado/r01/censo-mapeo-legado.json'
uv run --locked python experiments/renderer-r01/sonda_vectorial.py --font 'privado/E-Tajweed-Warsh-Naskh-0.005.ttf' --out 'privado/r01/vector'
uv run --locked python experiments/renderer-r01/geometria_006.py --checkpoint 'privado/qrd-006-candidata-y-evidencias.zip' --out 'privado/r01/geometria-006.json'
~~~

- **Censo.** Compara HarfBuzz directo con las correspondencias del piloto Fātiḥah en la misma tokenización diagnóstica. La huella combinada de las 604 páginas aprobadas debe ser «1eae4518ae171cd6a61af284ab2dfb32b72596d349d4a974cef25216dc5dfa4b». El tiempo local varía entre ejecuciones.
- **Sonda vectorial.** Pinta tres glifos de la fuente exacta y compara cobertura alfa e intersección de las partes a tres escalas. Los SVG y PNG de 512 px/em son muestras inspeccionables. La agrupación manual de tāʾ marbūṭa se aplica únicamente al glifo de prueba.
- **Geometría.** Lee las transformaciones del SVG de 006 directamente del ZIP, comprueba la huella del paquete y devuelve las 138 razones de escala por intervalo. La lectura del SVG se hace con Python estándar.

El [paquete privado de resultados](https://drive.google.com/file/d/1LEm0ykLn5Z2OBN12Y4WIZv4nerYt6gDn/view?usp=drivesdk) incluye el inventario de fuentes y archivos.
