# Matriz de comprobaciones

| ID | Misión y comprobación | Cobertura | Resultado | Evidencia |
| --- | --- | --- | --- | --- |
| C01 | Identidad de fuentes y restauración | Exhaustiva para insumos operativos | 5 índices y 23 archivos comprobados. PDF reconstruido y 604 PNG restaurados | `restore.py`, `restoration.json` |
| C02 | Preparación · PDF → JPEG → PNG | Exhaustiva | 604 páginas físicas consecutivas y flujos DCT fijos. 795.846.766 píxeles retenidos, cero diferencias | `audit.py`, `integrity-restored.json` |
| C03 | Límites y zona descartada | Cinco regiones dirigidas | Dos contactos con la leyenda, dos notas marginales y un fragmento exterior | `visual.py`, `crop-samples.png` |
| C04 | Detección · IDs, cajas y traslación | Exhaustiva para las referencias registradas | 6.226 coincidencias entre los artefactos. Cajas dentro del raster | `audit.py`, `integrity-restored.json` |
| C05 | Detección · morfología y exhaustividad física | Seis páginas sorteadas. Evidencia previa adicional para propuestas alternativas y cajas ajustadas | 53 centros, sin extra ni omisión observados. Distancia máxima 6,58 px | `visual.py`, `visual.json`, `visual-observations.json` |
| C06 | Reconocimiento · orden y número registrado | Exhaustiva para identidad de archivo y secuencia | 6.214 terminaciones y orden sin discrepancias. La comprobación reutiliza el reconocimiento conservado | `audit.py` |
| C07 | Reconocimiento · lectura por píxeles | Seis páginas sorteadas y todos los 35 casos focales | 53 números en las páginas sorteadas. 23 números y 12 vacíos de la muestra focal coincidieron | `visual.py`, `number-exceptions-blind.png` |
| C08 | Mutante geométrico compartido | Un caso adversarial | Subvalidadores aceptan el desplazamiento aunque cambie la posición de la caja sobre el raster | `adversarial.py`, `adversarial.json` |
| C09 | Continuidad · inventario y recomposición | Exhaustiva | 603 fronteras consecutivas y cuatro cortes documentados. Intervalos y espacios de corte exactos | `audit.py`, `integrity-restored.json` |
| C10 | Continuidad · tinta cerca del final y testigos | Barrido de 603 colas con tres umbrales. Lectura de las cuatro transiciones positivas, las 20 colas con mayor señal en 210 y los controles 508 y 531 | Las mismas cuatro continuidades lideran. Las otras 16 colas de mayor señal tienen cabeceras al pie. Los cuatro testigos coinciden con el corpus | `visual.py`, `visual.json`, `boundary-samples.png`, `tail-ranked.png` |
| C11 | Mutante de baja densidad | Un caso sintético | 24 píxeles añadidos resultan en `no_continuation`. Sensibilidad acotada frente a residuos pequeños | `adversarial.py`, `adversarial.json` |
| C12 | Dataset · JSON, ZIP, esquema y manifiesto | Exhaustiva | 604 parejas, 609 miembros del ZIP y 608 entradas del manifiesto. UTF-8 estricto, sin claves duplicadas | `audit.py`, `integrity-restored.json` |
| C13 | Dataset · intervalos, bytes, censo y paginación | Exhaustiva | 6.214 aleyas reconstruidas, 737.012 puntos de código, 1.409.037 bytes y 58 diferencias históricas | `audit.py`, `integrity-restored.json` |
| C14 | Dataset · mutación y errores compensados | Dos casos adversariales | El verificador completo rechaza NFC y el intercambio de fragmentos después de actualizar las huellas | `adversarial.py`, `adversarial.json` |
| C15 | Editorial · basmala | Barrido de 604 PNG con dos plantillas. Inspección visual por muestras | 113 coincidencias en 97 páginas, 21 con cabecera en página anterior y cero registros explícitos en el esquema | `visual.py`, `visual.json`, `basmala-samples.png` |
| C16 | Unicode · terminales y normalización | Exhaustiva | 6.214 ordinales heredados en posiciones asignadas a ligaduras. NFC afecta 5.676 aleyas, NFKC afecta 6.214 | `audit.py`, `integrity-restored.json` |
| C17 | Texto impreso frente al digital | Muestra lexical de cuatro cortes y consulta de diseños editoriales | Palabras vecinas verificadas para los cuatro cortes. Equivalencia de grafemas y signos de todo el cuerpo pendiente | `boundary-samples.png`, `visual.json` |
| C18 | Suite oficial y recuperación Git | 45 pruebas. Cuatro bundles de las misiones posteriores a la preparación | 45 pruebas pasaron y Git verificó los cuatro bundles con su historial completo | `official-suite.txt`, `bundle-verify.txt` |
