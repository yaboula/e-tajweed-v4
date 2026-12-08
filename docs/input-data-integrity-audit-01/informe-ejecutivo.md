# Informe ejecutivo · ET-V4 INPUT-DATA-INTEGRITY-AUDIT-01

**El conjunto de entrada es no conforme para certificar la correspondencia gráfica con Unicode y construir el Quran Reference Dataset.** Auditoría independiente del 8 de diciembre de 2026 sobre `4c981c3b6a9c95185bcc3a57e35a145c7c4d7610`.

La edición de referencia y el corpus digital se recuperaron de Drive. En las **604 parejas**, los **795.846.766 píxeles RGB retenidos** coinciden con el área recortada del JPEG del PDF y los **6.214 textos de aleya** se recomponen byte por byte a partir de sus fragmentos. La identidad de página, las **6.226 referencias a ornamentos** y los índices se comprobaron exhaustivamente. Esta evidencia acredita la integridad del área retenida y de la copia digital.

Dos hallazgos impiden certificar la correspondencia integral.

1. **Basmala impresa sin representación en los JSON.** Un barrido de las 604 imágenes localizó 113 aperturas y las emparejó geométricamente con las cabeceras de las suras correspondientes. En 21 casos, la basmala y la cabecera quedan en páginas distintas. La revisión de muestras confirmó, entre otros, el límite 207–208. El contrato de página carece de campo para esta región editorial. Sin una referencia explícita, la tinta de esa región queda sin contraparte para la asociación gráfica.
2. **Códigos terminales heredados con semántica distinta en Unicode estándar.** El maestro codifica los números de aleya en posiciones asignadas a ligaduras árabes por Unicode. Se preservaron los 6.214 valores y se etiquetaron en el JSON. Un consumidor que normalice con NFKC modifica las 6.214 aleyas. NFC ya modifica 5.676 y cambia la longitud de 2.219, lo que afecta al uso de intervalos de origen sobre texto transformado. La promoción a texto de referencia requiere definir cómo se interpretan los códigos heredados y cómo se conservan los intervalos de la fuente. [Unicode Arabic Presentation Forms-A](https://www.unicode.org/charts/PDF/UFB50.pdf) · [UAX #15](https://www.unicode.org/reports/tr15/)

La revisión focal verificó las cuatro continuidades, los 53 marcadores de seis páginas sorteadas y las 35 excepciones del reconocedor, incluidos los 12 interiores vacíos. El método independiente para buscar tinta al final de página situó las cuatro continuidades en los cuatro primeros lugares en tres umbrales. Persiste incertidumbre sobre la correspondencia de todos los grafemas impresos con el maestro digital y la identidad editorial de los 12 ornamentos vacíos.

El propietario puede decidir la representación de la basmala y el contrato para los ordinales heredados antes de certificar el insumo integral. Los contactos de dos trazos con la leyenda inferior y la exclusión de notas marginales también deben quedar explícitos en el alcance que llegue al QRD. La auditoría preservó las fuentes oficiales y ejecutó sus experimentos en una rama independiente.

[Informe técnico](informe-tecnico.md) · [Matriz de comprobaciones](matriz.md) · [Hallazgos](hallazgos.md) · [Reproducción](README.md)
