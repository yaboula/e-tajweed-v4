# Informe técnico · ET-V4 INPUT-DATA-INTEGRITY-AUDIT-01

## Base y criterio de evaluación

Se auditó la cadena de cinco misiones hasta `4c981c3b6a9c95185bcc3a57e35a145c7c4d7610`. La autoridad visual fue MASTER-606 y la digital, `warshData_v2-1.json`. El maestro se trató como fuente de esta edición y se comprobó su identidad por SHA-256. El veredicto evalúa si la pareja PNG–JSON contiene información suficiente para identificar lo que se asignará posteriormente a grafemas y al QRD. Se mantuvo la definición editorial del proyecto para las aleyas, incluida la separación de la basmala de apertura.

Se revisaron las decisiones, formatos, código, documentación y pruebas de las misiones de [preparación](../prepare-images-01-rectangular.md), [consolidación](../consolidacion-imagenes.md), [detección](../ayah-marker-detection-01.md), [reconocimiento](../ayah-marker-number-recognition-01.md), [continuidades](../ayah-page-continuation-01.md) y [dataset por páginas](../page-text-dataset-01.md).

## Preparación y consolidación de imágenes

El programa independiente recorre la página física `n+2` para cada imagen `n`. Busca la única colocación de imagen, comprueba el identificador de objeto, que la transformación mantenga el sentido de los ejes, que el JPEG carezca de máscara declarada y que la página carezca de texto extraíble, gráficos vectoriales detectados y anotaciones. Lee cada flujo DCT directamente. Verifica los 604 flujos, encabezados IHDR RGB de 8 bits, dimensiones, ausencia de transparencia, SHA-256 y **795.846.766 comparaciones RGB exactas**. Usa PyMuPDF y Pillow, dependencias que también usa la preparación oficial. El recorrido, la selección de objetos y la comparación se implementaron de nuevo.

La igualdad de los píxeles retenidos comprueba la ejecución del rectángulo. La conveniencia de los límites requiere evidencia distinta. Se inspeccionaron cinco regiones del original sin redibujar el recorte. En 006 y 461 se ven los trazos al entrar en la regla que empieza en la fila nativa 1455. En 077 y 315 se confirman las notas fuera del borde derecho. En 565 hay tinta fuera del borde superior derecho cuya identidad sigue abierta. El impacto se detalla en [H03 y H06](hallazgos.md).

## Detección, lectura y correspondencia

El cotejo independiente enlazó las 6.226 cajas de detección con reconocimiento y registros de página, verificó origen, límites semiabiertos, centros, traslación al JPEG, unicidad y uso. La numeración registrada, los IDs y el orden observado en los archivos se comprobaron para las 6.214 terminaciones. Esta comprobación usa como dato de partida las lecturas aprobadas. El reconocimiento por píxeles y el contraste de secuencias por sura aportan señales complementarias. El algoritmo de componentes y el de proyección parten de las mismas cajas y del mismo banco de glifos.

En seis páginas sorteadas con semilla 60604 se leyó el raster antes de comparar con la salida. Los 53 marcadores numerados coinciden, no quedaron ornamentos extra o ausentes en esas páginas y la diferencia máxima respecto del centro aproximado anotado fue 6,58 px. La revisión focal de 35 parches de lectura discrepante o vacía confirmó 23 números y 12 vacíos. La clasificación semántica de los vacíos sigue abierta. Los tres candidatos descartados del detector y el atlas de 55 recuadros ajustados se sustentan en la evidencia previa. Las muestras previas de detección y OCR aportan respaldo adicional, con la cobertura que declaran sus informes.

El control adversarial conserva IDs, números, centros relativos y el orden original, pero desplaza la caja y el centro de `p001-01` 90 px a la derecha en detección y reconocimiento. Con ambas representaciones de acuerdo, los verificadores geométrico y secuencial en memoria aceptan la caja, aunque el ornamento permanece en los píxeles de la posición original. Los hashes fijados por el comando completo protegen los artefactos publicados ante sustitución. La prueba delimita lo que verifican las comprobaciones semánticas si en una futura preparación se fija una revisión incorrecta. [H04](hallazgos.md)

## Continuidades

Se comprobaron los 603 pares físicos, los IDs y recuadros de las anclas de final e inicio por página, y la concordancia entre inventario, catálogo y textos. El barrido independiente volvió a examinar todas las colas con ventanas ligadas a la caja y con umbrales de luminancia 180, 210 y 230. Usó cantidad de tinta y extensión como señales de ordenación. Reutiliza cajas y bandas reconocidas, por lo que un error en estas anclas puede afectar a los dos barridos. Las páginas 355, 317, 354 y 085 encabezan los tres rankings. A umbral 210, la cuarta tiene 12.509 píxeles de señal y la quinta 5.454. Se revisaron las 20 colas con mayor señal en ese ajuste. Las posiciones 5–20 tienen cabeceras al pie. También se revisaron las colas de 508 y 531.

Las cuatro transiciones positivas se comprobaron leyendo las palabras vecinas en los PNG, con recortes de ambos lados y comparación con el maestro digital. Los intervalos son semiabiertos en puntos de código. La página anterior conserva dos espacios U+0020 en cada transición.

| Límite | Sura y aleya | ID | Corte |
| --- | --- | ---: | ---: |
| 085–086 | 4:44 | 536 | 135 |
| 317–318 | 20:86 | 2434 | 162 |
| 354–355 | 24:36 | 2824 | 120 |
| 355–356 | 24:42 | 2830 | 324 |

Una figura sintética de 24 píxeles queda por debajo de los criterios de componentes, proyección y residuo del método oficial. El estado resultante es `no_continuation` incluso con presencia de tinta en la cabecera de la página siguiente. El caso delimita la sensibilidad para residuos breves. Es un caso sintético y el barrido independiente no identificó un quinto corte.

## Texto, editorial y Unicode

Se verificaron los 609 miembros del ZIP y los 608 hashes de contenido del manifiesto. El analizador exige UTF-8 estricto, claves JSON únicas y constantes JSON válidas. Las 604 páginas satisfacen el esquema fijado en Git. La reconstrucción obtuvo 6.210 fragmentos completos, cuatro iniciales y cuatro finales, 737.012 puntos de código y 1.409.037 bytes UTF-8 originales. Las 58 aleyas cuya paginación histórica difiere se identificaron de nuevo. Dos mutantes fueron rechazados por el verificador de producción incluso tras actualizar las huellas de las páginas cambiadas. Uno aplica NFC al texto de una aleya y otro intercambia dos aleyas de páginas vecinas manteniendo el número de registros y el conjunto de textos.

El esquema conserva 114 cabeceras y los 12 ornamentos vacíos. El barrido de basmala se hizo con dos plantillas de luminancia, para las dos aperturas y para la maqueta ordinaria. La búsqueda recorrió la altura de las 604 páginas y una ventana centrada horizontalmente. Produjo 113 detecciones por encima de 0,70 en 97 páginas, con un mínimo aceptado de 0,73545. El emparejamiento posterior con las cabeceras impresas, excluida la sura 9, dio correspondencia uno a uno. En 21 casos la cabecera queda al pie de una página y la fórmula aparece al inicio de la siguiente. Los ejemplos visuales de 001, 002, 106, 208 y 604 confirman la fórmula. La página 187, primera de la sura 9, sirve de control negativo. La detección es exhaustiva para esas dos plantillas. El cotejo semántico ocular se hizo por muestras. [H01](hallazgos.md)

Se verificó la convención terminal `0xFC00 + aya_no - 1` en los 6.214 casos. El rango contiene 285 valores distintos y no aparece dentro del cuerpo. En Unicode, U+FC00 es una ligadura cuya descomposición NFKC produce U+0626 y U+062C. La semántica de ordinal procede de la fuente heredada y de su tipografía. El esquema preserva valores, offsets y la etiqueta `encoded_verse_end`. Los 435 U+06DE y los 14 U+06E9 están etiquetados con su posición textual. La etiqueta de un signo no demuestra su identidad gráfica en la edición impresa. Se preservaron además 6.648 U+00A0 y 14 U+200F. Las medidas de normalización se obtuvieron con UCD 16.0.0. [H02 y H05](hallazgos.md) · [Tabla de caracteres Unicode](https://www.unicode.org/charts/PDF/UFB50.pdf) · [Normalización Unicode](https://www.unicode.org/reports/tr15/)

## Restauración y alcance residual

Se descargaron los cinco índices y 23 archivos de Drive, se cotejaron tamaños y SHA-256 y se restauró la cadena operativa en un directorio vacío. Esto incluyó las dos partes del PDF, el JSON maestro, el manifiesto geométrico, los ocho ZIP de PNG, los artefactos operativos de detección, reconocimiento y continuidades, las evidencias de las tres misiones intermedias, el ZIP textual y los cuatro bundles descargados. Se comprobó que los bundles contienen las referencias documentadas y que Git considera válidos sus historiales completos. El segundo pase independiente sobre la restauración produjo el mismo resultado que sobre la copia local. La batería oficial de la referencia pasó 45 pruebas. El paquete tipográfico y el estado privado histórico quedan fuera del ensayo de recuperación de los insumos de las cinco misiones.

La auditoría da cobertura exhaustiva a la fidelidad del recorte, los bytes textuales y la consistencia de las referencias. La lectura independiente de números, el examen de bordes y la validación visual de las plantillas son muestrales. No se estimó una tasa de error global a partir de muestras dirigidas. La equivalencia de todos los grafemas impresos, signos de recitación y diacríticos frente a las cadenas del maestro sigue sin certificación visual independiente. Las páginas con cambios de la paginación heredada quedan priorizadas para un control comparativo cuando se resuelvan los bloqueantes.
