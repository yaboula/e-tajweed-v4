# ET-V4 · VISUAL-OPTIMIZATION-01

**E2 dio el mejor resultado en el lote de tamaños exactos. La muestra nueva no confirmó su ventaja.** En el lote exacto D alcanzó 46 de 76 aciertos conjuntos tras auditoría y el menor tiempo y consumo observados por acierto. En la página reservada C obtuvo 18 de 32, frente a 21 de 32 para E1 y para el paquete E3 de tres más uno. El error residual es demasiado alto para autorizar cualquiera de las cuatro configuraciones para producción.

## Protocolo

La unidad de evaluación es un componente gráfico localizado, vinculado a los puntos de código de una palabra y a un ID de la paleta. La referencia de 54 componentes cubre exhaustivamente 12 palabras objetivo de tres ventanas. Las imágenes incluyen renglones completos de contexto. El referente se cotejó por dos agentes antes del primer ensayo y quedó fijado por SHA-256 `b1ede28b2867fd3310fc39fd972a1ca1f1046a6e50d9ca43953b6371ad44f590`. La ubicación de cada palabra remite al ID y a un intervalo Unicode de la aleya original. Se evaluaron negro, gris, verde, azul oscuro y rosa en las palabras objetivo. La sensibilidad cromática admite también magenta oscuro en cuatro trazos rosa de B donde la respuesta de los píxeles a ambas clases se solapa. El criterio estricto mantiene la referencia original.

A y B usan dos ventanas de cuatro renglones de la página 003. A cubre una zona de separación regular y B incluye signos pequeños y una separación estrecha. C es el control reservado de la página 604 y tiene cuatro renglones de la misma sura. En esas ventanas E3 utiliza tres renglones y una imagen residual del cuarto. El lote D usa doce renglones consecutivos de la página 003 con las mismas ocho palabras objetivo de A y B. En D cada configuración cumple el tamaño exacto de imagen, con 12, 6, 4 y 3 imágenes. D sirve para controlar el tamaño residual, mientras que C aporta palabras nuevas. En cada ventana se conserva exactamente el mismo raster, orden y contenido textual para las cuatro configuraciones.

El caso de integridad 109 se evalúa aparte con los cortes del inventario histórico. E1 introduce las fronteras `737`, `835` y `925`, E2 introduce `835`, E3 deja `925` y E4 conserva el bloque entero. La primera frontera deja una kasra atribuida al renglón superior en la banda inferior. Dos de esas fronteras están clasificadas como problemáticas. Esta comprobación geométrica queda fuera de las métricas de extracción y evita imputar al agente una pérdida del recorte.

Las ejecuciones usaron Codex CLI 0.160.0, `gpt-6.1-terra`, esfuerzo `low`, mismo prompt de extracción, coordenadas e índices de las palabras y una sesión efímera nueva por pasada. La auditoría recibió el mismo material y la propuesta inicial de su propia ejecución. Las sesiones evaluadas recibieron imágenes y objetivos, con la referencia reservada en otro directorio. La herramienta de shell se desactivó y el prompt excluyó herramientas y ampliaciones. El tiempo es el tiempo transcurrido de la llamada CLI. El segundo pase mide auditoría y corrección conjuntamente. Los tokens de entrada, caché y salida proceden de `turn.completed`. Los píxeles de entrada se pueden contar. El desglose de tokens visuales y la facturación por llamada quedan fuera de la telemetría disponible.

Se emparejan unidades por proximidad espacial dentro de cada palabra, antes de comprobar Unicode o color. La distancia admite una tolerancia de hasta ocho píxeles desde el rectángulo de referencia. Los excedentes cercanos a un objeto ya emparejado se cuentan como duplicados. Se considera acierto completo la coincidencia conjunta de ubicación, índices y color. El error residual es la suma de unidades de referencia sin ese acierto y respuestas duplicadas o adicionales. Los eventos brutos permiten auditar estos criterios. Los componentes que permanecen dudosos por referencia cromática tienen además un resultado de sensibilidad.

## Resultados

En el lote exacto D se hicieron dos extracciones independientes y dos revisiones por configuración. Cada extracción contenía 38 componentes de referencia, de modo que cada configuración tiene 76 oportunidades acumuladas. `Detectados`, `Unicode` y `color` se cuentan por separado tras auditoría y pueden coincidir en una misma pieza.

| Configuración | Conjuntos antes → después | Detectados | Unicode | Color | Omitidos | Duplicados | Adicionales | Unicode erróneo | Color erróneo | Indeterminados | Errores residuales |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| E1 | 35 → 35 | 60 | 42 | 49 | 16 | 9 | 0 | 18 | 11 | 0 | 50 |
| E2 | 41 → 46 | 64 | 49 | 57 | 12 | 4 | 0 | 15 | 7 | 0 | 34 |
| E3 | 37 → 38 | 60 | 41 | 52 | 16 | 7 | 1 | 19 | 8 | 0 | 46 |
| E4 | 40 → 40 | 59 | 49 | 48 | 17 | 10 | 0 | 10 | 11 | 0 | 46 |

### Eficiencia del ciclo en el lote D

| Configuración | Imágenes por pasada | Extracción, s | Auditoría y corrección, s | Tokens entrada | Tokens salida | Entrada en caché | Segundos por acierto final | Tokens totales por acierto final |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| E1 | 12 | 38,79 | 44,04 | 158.028 | 3.183 | 139.776 | 2,37 | 4.606 |
| E2 | 6 | 39,43 | 38,94 | 156.092 | 3.032 | 139.776 | 1,70 | 3.459 |
| E3 | 4 | 38,79 | 44,80 | 155.498 | 3.220 | 139.776 | 2,20 | 4.177 |
| E4 | 3 | 38,96 | 42,51 | 156.165 | 3.162 | 140.800 | 2,04 | 3.983 |

Los tiempos y tokens de esta tabla son sumas de dos ciclos completos y excluyen reintentos de arranque sin telemetría de turno terminado. Se archivaron nueve intentos fallidos en toda la prueba. Las 64 llamadas exitosas de extracción o auditoría registraron cero llamadas a herramientas y cero ampliaciones. El auditor E2 sustituyó seis registros en una de las dos repeticiones de D. Su segundo pase produjo cinco aciertos conjuntos adicionales y redujo los errores residuales de 45 a 34. En E1 el mismo segundo pase añadió un duplicado. El coste de la corrección está incluido en la pasada de auditoría. El coste de rectificar los errores que permanecieron se desconoce.

En D cada pasada envió 1.046.220 píxeles originales en cualquiera de los formatos. El menor número de adjuntos no implica menor coste del ciclo. El coste por acierto en la tabla usa tokens brutos y tiempo medido como indicadores de recursos. La caché reduce de forma desigual los tokens no recuperados y puede alterar la comparación de coste facturado.

### Comparación con otras ventanas

| Configuración | A + B, aciertos auditados / 76 | C, aciertos auditados / 32 | C, segundos por acierto | C, tokens totales por acierto |
| --- | ---: | ---: | ---: | ---: |
| E1 | 37 | 21 | 2,61 | 7.219 |
| E2 | 44 | 18 | 3,29 | 8.404 |
| E3 | 48 | 21 | 2,86 | 7.209 |
| E4 | 36 | 12 | 4,58 | 12.551 |

La sensibilidad de rosa y magenta deja el orden de D en E2, E4, E1/E3, con 48, 44, 40 y 40 aciertos. En A y B una extracción E1 devolvió coordenadas relativas al recorte para todos los objetivos de B y perdió todos los emparejamientos espaciales de esa ejecución. La auditoría recuperó diez aciertos. La dispersión también aparece en D. En E2 se observaron 27 y 19 aciertos después de la auditoría. A y B comparten componentes con D y sus resultados sirven para estudiar el efecto del tamaño residual. C aporta refuerzo en una muestra diferente, con la salvedad de que E3 incluye un adjunto de un renglón. Tratar las repeticiones de un mismo componente como observaciones independientes daría una impresión excesiva de certeza.

## Decisión

E2 es el candidato inicial para repetir la investigación con ventanas de 12 renglones y referencia ampliada. La prueba ya muestra que E4 empeora en la página reservada y que revisar una propuesta con otra sesión del mismo modelo no garantiza corregirla. En un nuevo ensayo conviene validar primero que las coordenadas estén dentro de la palabra objetivo, seguir evaluando los tres criterios conjuntos y pedir al auditor el contexto vecino cuando haya conflicto de atribución. En casos como 109, la integridad del recorte es una condición previa. La evidencia disponible no demuestra una ventaja universal de E1, E2 o E3 ni una política adaptativa validada. Esta misión termina sin seleccionar un formato de producción.

## Reproducción

Restaurar el diseño y la referencia privados en el directorio de trabajo que contiene el checkpoint. Adjuntar las imágenes oficiales usando sus rutas restauradas. Ejecutar mediante una sesión autenticada de Codex con el modelo registrado. Usar `--continue-missing` para repetir solo etapas que fallaron al arrancar o quedaron incompletas.

```powershell
uv sync --locked --group ayah-markers
uv run --locked --group ayah-markers python -m tools.visual_optimization generated/visual-optimization-01 --group A B C D --jobs 2
uv run --locked --group ayah-markers python -m tools.visual_optimization generated/visual-optimization-01 --score
```

Se verificaron los píxeles de los 32 paquetes contra los PNG oficiales, el uso de 64 sesiones distintas y el registro de tokens de cada sesión. Pasaron 59 pruebas del repositorio. El checkpoint privado `E-TAJWEED V4 / Checkpoints / ET-V4 — VISUAL-OPTIMIZATION-01` conserva los prompts, respuestas, telemetría, referencia, imágenes y huellas SHA-256.
