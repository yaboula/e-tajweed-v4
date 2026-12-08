# ET-V4 · VISUAL-OPTIMIZATION-02

**E4 fue la configuración más eficiente en esta prueba. Las cuatro conservaron 48 de 59 aciertos completos tras auditoría.** En E4, 48 de las 51 observaciones aceptadas fueron correctas y el ciclo medido duró 391 s con reintentos. La cobertura final del 81,4 % deja la prueba por debajo de lo necesario para producción.

## Protocolo

La unidad medida es una pieza gráfica localizada que coincide en índices Unicode y color. El lote D reutiliza los 38 componentes auditados de ocho palabras de la página 003. El lote de confirmación N contiene 21 componentes de cuatro palabras nuevas de la página 022. El agente principal y un auditor independiente cotejaron los componentes, los colores y los intervalos en la colección textual v2 antes de sellar la referencia. Cada lote abarca 12 renglones. El checkpoint privado conserva la referencia sellada, el diseño, los intervalos absolutos y las evidencias del cotejo.

Cada formato procesa sus unidades sucesivamente, en orden de página, con sesiones nuevas y el mismo `gpt-6.1-terra`, esfuerzo `high`, y Codex CLI 0.160.0. Cada unidad tiene exactamente el tamaño E1, E2, E3 o E4 y conserva los píxeles RGB originales. Las unidades sin palabras evaluadas se omiten mediante la misma regla. La comparación mantiene constantes las 12 palabras y su resolución, pero el número de píxeles de contexto efectivamente enviados varía. Se realizó una pasada por lote y formato. Los cuatro formatos recibieron los mismos índices locales de palabra y la misma asistencia técnica. La confirmación de la página 022 aporta negro y verde, con diacríticos pequeños y un cuerpo que cambia de color. La variedad de tintas procede sobre todo del lote reutilizado.

Python aplica `Palette.classify_rgb` al recorte de cada objetivo y entrega los recuentos de color. El agente identifica las piezas, atribuye los índices y propone un punto dentro de cada pieza, en coordenadas de la unidad. Si pide ampliación se adjunta el recorte 3× por vecino más próximo con su origen en la unidad. La pasada ampliada expresa el punto en el mismo sistema local. Python lo lleva al espacio del PNG de página, valida los intervalos y examina la compatibilidad con la paleta en una vecindad de 7×7. Solo completa un color nulo si hay al menos cuatro votos y el primer color duplica al segundo. Si el color propuesto carece de respaldo local, queda señalado. Estas operaciones usan las herramientas del proyecto y se registran por separado de las llamadas nativas del modelo. El piloto con shell nativo produjo lecturas sin comprobación de píxeles. La ejecución comparativa integra esa comprobación en Python para aplicar el mismo procedimiento a todas las lecturas.

El auditor registra una lectura independiente con la misma asistencia antes de que el programa compare ambas propuestas. El cotejo admite un acuerdo cuando coinciden palabra, índices y color, distan como máximo 12 píxeles y al menos uno tiene respaldo cromático local. Se realiza una tercera lectura para las palabras con discrepancias y, como control común, para A1 y N3. Esa lectura dispone de ambas propuestas y puede añadir piezas cuya atribución y color apoya alguna de las lecturas independientes. Las demás discrepancias quedan sin resolver. El resultado después de auditoría representa las observaciones que se podrían aceptar con estos controles, y su cobertura se mide contra la referencia.

El emparejamiento con la referencia usa proximidad geométrica dentro de cada palabra, con tolerancia exterior de ocho píxeles, antes de examinar Unicode y color. Un acierto conjunto requiere las tres coincidencias. La precisión divide los aciertos conjuntos por las observaciones puntuadas. La cobertura divide esos mismos aciertos por los 59 componentes de referencia. Los puntos descartados antes de puntuar se contabilizan aparte. Los errores de Unicode y color pueden coincidir en un componente. La sensibilidad cromática también admite `magenta_dark` para cuatro trazos `pink` de D con solapamiento documentado en el ensayo anterior.

Las cajas de las palabras eran datos de entrada. El ensayo mide la lectura de las piezas y su auditoría con esos objetivos localizados. El coste de descubrir palabras, resolver cortes o revisar todo un renglón excede esta medición.

## Resultados

### Precisión y cobertura

El numerador de precisión exige localización, Unicode y color correctos. Los cuatro formatos se puntúan sobre los mismos 59 componentes. La auditoría ciega por sí sola obtuvo 56, 52, 56 y 56 aciertos para E1 a E4, respectivamente. La columna «después» incorpora el cotejo y la reconciliación.

| Configuración | Unidades activas | Precisión antes | Precisión después | Cobertura antes → después | D auditado / 38 | N auditado / 21 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| E1 | 12 | 56/59 · 94,9 % | 48/53 · 90,6 % | 94,9 % → 81,4 % | 33 | 15 |
| E2 | 9 | 55/59 · 93,2 % | 48/55 · 87,3 % | 93,2 % → 81,4 % | 33 | 15 |
| E3 | 8 | 51/59 · 86,4 % | 48/53 · 90,6 % | 86,4 % → 81,4 % | 33 | 15 |
| E4 | 6 | 56/59 · 94,9 % | 48/51 · 94,1 % | 94,9 % → 81,4 % | 32 | 16 |

| Configuración | Omisiones | Duplicados | Atribuciones Unicode incorrectas | Errores de color | Indeterminados | Errores residuales |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| E1 | 0 → 8 | 0 → 2 | 0 → 0 | 2 → 3 | 1 → 0 | 3 → 13 |
| E2 | 1 → 8 | 1 → 4 | 1 → 1 | 2 → 3 | 0 → 0 | 5 → 15 |
| E3 | 1 → 8 | 1 → 2 | 2 → 0 | 5 → 3 | 0 → 0 | 9 → 13 |
| E4 | 0 → 8 | 0 → 0 | 0 → 0 | 3 → 3 | 0 → 0 | 3 → 11 |

Las flechas comparan la extracción inicial comprobada por Python con la salida auditada. Los errores residuales suman los componentes sin acierto completo y los duplicados. No hubo observaciones adicionales fuera de los duplicados. Con la sensibilidad rosa/magenta, E1 y E3 alcanzan 51/59 y E2 y E4 alcanzan 50/59. En la muestra nueva E1 y E4 obtuvieron 21/21 en la lectura inicial. Tras auditoría, E4 retuvo un acierto más que las otras configuraciones. Una pieza de diferencia en 21 y una pasada por formato no permiten establecer que cuatro renglones sean más precisos en general.

### Tiempo, tokens y herramientas

| Configuración | Extracción, s | Auditoría ciega, s | Reconciliación, s | Total con reintentos, s | Tokens entrada | Tokens salida | Entrada en caché | Recortes ampliados | Consultas por palabra / por punto |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| E1 | 246,61 | 241,51 | 56,92 | 630,40 | 2.060.281 | 12.392 | 1.915.264 | 22 | 52 / 153 |
| E2 | 196,11 | 197,92 | 73,26 | 528,87 | 1.624.523 | 11.034 | 1.463.680 | 25 | 55 / 154 |
| E3 | 158,64 | 177,61 | 80,78 | 463,51 | 1.446.027 | 9.982 | 1.369.600 | 24 | 54 / 154 |
| E4 | 152,13 | 146,63 | 63,25 | 391,13 | 1.116.549 | 8.785 | 1.017.088 | 25 | 55 / 153 |

Las tres columnas por etapa suman las llamadas que produjeron las lecturas puntuadas. El total acumula el tiempo medido de las llamadas, incluidos los reintentos, y los tokens incluyen todos los turnos que emitieron telemetría. Hubo 146 intentos sin telemetría de turno terminado, en su mayoría por fallos de memoria del proceso CLI en Windows. El tiempo con reintentos incorpora esos intentos. El tiempo se suma por llamada porque las configuraciones se ejecutaron en paralelo durante parte de la prueba. El procesamiento de preparación y el trabajo humano quedan fuera de ese tiempo. El cotejo local de Python registró menos de 0,02 s por formato.

Se registraron 163 sesiones finales distintas, 96 recortes ampliados y cero llamadas nativas del modelo. Los recortes se produjeron por solicitud estructurada. Las consultas de la tabla son operaciones ejecutadas por Python, no estimaciones. Los 96 recortes y las 163 imágenes base adjuntas se cotejaron con los píxeles de los dos PNG oficiales. El piloto excluido produjo 19 respuestas con 96 colores nulos en 108 observaciones y cero llamadas nativas.

E4 consumió 8,15 s y 23.444 tokens brutos por acierto auditado, frente a 13,13 s y 43.181 tokens para E1. También tuvo el menor tiempo acumulado de las llamadas puntuadas, 362 s. E3 registró el menor volumen de entrada fuera de caché más salida, con 86.409 tokens frente a 108.246 en E4. La facturación y el desglose de tokens visuales son desconocidos. Las reconciliaciones por formato consumieron de 57 a 81 s de llamadas puntuadas. Las piezas que seguían en conflicto se consignaron en el inventario de resultados.

### Causas y decisión

- **Segmentación.** Las 35 unidades se verificaron píxel a píxel y ningún corte atravesó un componente de la referencia. La prueba cubre dos ventanas y el resultado se limita a ese material.
- **Coordenadas.** Ningún registro quedó fuera de su caja de palabra ni usó índices inválidos. En E3, las dos lecturas identificaron correctamente la misma región de N2, pero los puntos propuestos distaban más de 12 píxeles y el cotejo los dejó pendientes. En otros casos, un punto dentro de la caja podía quedar sobre papel o junto a un borde.
- **Interpretación y color.** Se observaron asignaciones de índices equivocadas, piezas duplicadas y desacuerdos entre rosa y magenta oscuro. El diagnóstico geométrico complementario halló seis piezas en E4 con etiquetas correctas en ambas lecturas y sin respaldo local de la paleta. Aparecen ejemplos en A1, N1, N2 y N4. En E1 y E2 se observaron ocho casos de ese tipo y en E3, seis. El diagnóstico admite candidatos cercanos para identificar la causa. Sus conteos pueden diferir del emparejamiento exclusivo usado en la puntuación.
- **Método de auditoría.** El filtro redujo la cobertura en los cuatro formatos. En E4 pasó de 56 a 48 aciertos conjuntos y dejó ocho piezas sin equivalente aceptado. La prueba apunta a corroborar la tinta en el área de la pieza cuando dos lecturas coinciden, manteniendo explícita la incertidumbre cromática en trazos pequeños. Los duplicados que sobrevivieron en E1–E3 también muestran el límite de comparar un solo punto por pieza.

Para el agente principal, E4 es la configuración de referencia si las cuatro líneas se conservan íntegras. Para el auditor, conviene una lectura independiente del mismo bloque y ampliaciones focalizadas cuando falle la comprobación de una pieza. E4 ofrece el mejor equilibrio observado por tiempo, precisión estricta y ausencia de duplicados. La igualdad de cobertura, el cambio de orden bajo la sensibilidad cromática y el tamaño de la muestra impiden aprobar una configuración de producción.

## Reproducción

Recuperar los PNG aprobados y el manifiesto mediante la [guía de consolidación](consolidacion-imagenes.md). Extraer los resultados privados en `generated/visual-optimization-02/`. El programa verifica las huellas SHA-256 del diseño, la referencia y los PNG de origen. `score` recalcula las puntuaciones sobre las lecturas archivadas. Para obtener pasadas nuevas, copiar únicamente `design.json` y `reference.json` a un directorio vacío y usar ese directorio en los tres comandos. `read` y `compare` conservan una respuesta ya terminada al reanudar, y archivan cada intento del CLI.

```powershell
uv sync --locked --group ayah-markers
uv run --locked --group ayah-markers python -m tools.visual_workflow_trial generated/visual-optimization-02 read --jobs 3
uv run --locked --group ayah-markers python -m tools.visual_workflow_trial generated/visual-optimization-02 compare --jobs 3
uv run --locked --group ayah-markers python -m tools.visual_workflow_trial generated/visual-optimization-02 score
```

Los eventos `turn.completed` contienen los tokens totales de entrada, salida, razonamiento y caché que informa el CLI. El desglose visual y el importe facturado no están disponibles. El ZIP de resultados retiene los prompts, eventos, respuestas, comprobaciones y puntuaciones. El ZIP visual contiene los dos bloques a resolución original. Cualquier recorte puede regenerarse con los bordes del diseño y las coordenadas del prompt.
