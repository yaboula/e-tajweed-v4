# ET-V4-RENDERER-R01 — Investigación técnica del renderizador coránico

**9 de diciembre de 2026 · Propuesta para aprobación del propietario**

## 1. Decisión propuesta

Conservar **HarfBuzz, E-Tajweed Warsh Naskh 0.005 con cv62=1, FontTools y SVG** como base de desarrollo. Componer primero cada tramo árabe y aplicar después la tinta sobre el glifo entero o sobre regiones verificadas de su contorno. Un **catálogo versionado por fuente y perfil** debe indicar qué regiones representan cada componente. Un registro trazable debe indicar qué parte de cada observación QRD se pudo representar y con qué evidencia.

**Auditoría** conserva referencias a MASTER-606 y puede rebajar la precisión del cotejo a renglón o bloque si faltan anclas fiables. **Lectura** conserva las proporciones naturales y ajusta los saltos y la altura de renglón al espacio disponible. Los dos modos comparten composición y decisiones de tinta. Los conflictos dejan la zona afectada en tinta neutra y se registran como pendientes localizables. Una candidata en estado *draft* conserva ese estado al renderizarla.

## 2. Diagnóstico de los pilotos

| Origen | Hallazgo | Consecuencia |
| --- | --- | --- |
| Mapeo del renderizador | «source_indices» se apoya en cmap, prefijos de nombre y seis reglas para Fātiḥah. Una sustitución puede consumir varios índices, desdoblar uno o introducir un glifo sin propietario Unicode independiente. | Un glifo existente puede provocar un fallo de mapeo. El valor de cluster no identifica por sí solo todos los componentes de tinta. |
| Pintura del renderizador | «word_paths» exige un solo relleno por glifo y omite el contorno si la tinta resuelta es nula. El adaptador de 006 simplifica por índice y extiende el primer color no negro a ligaduras conflictivas. | Cuerpo, puntos, hamza y trazos compartidos pueden necesitar decisiones distintas aunque compartan un glifo o índice. Varias observaciones también pueden referirse a una sola superficie. |
| Fuente y perfil | U+06D6, varias formas de sukūn, signos pequeños y puntos de yāʾ difieren de la referencia. «لِأٓدَمَ» produce lām-alif y hamza separada con el mismo U+0623 como dueño semántico de componentes de ambos. «absAutoKashida» tiene contorno y ocupa 210 unidades de avance. | Comprobar si cada defecto se reproduce en el glifo aislado y en el tramo compuesto. Eliminar tinta generada por la fuente y conservar su avance puede abrir una unión. |
| Presentación | «word_paths» escala el eje x para ajustar cada palabra a su caja observada y el eje y en función del tamaño nominal. La composición presupone basmala y dibuja ordinales mediante círculos y texto de Georgia. | Cambian proporciones y espacios. Un problema de disposición o de asset editorial puede parecer un defecto de anclaje OpenType. |
| Entrada QRD | 004 y 006 parten del esquema de Fātiḥah con adaptaciones, entre ellas basmala ausente e IDs de cuatro cifras. 005 conserva un formato manual con negro por defecto condicionado a su cobertura. En 006 coexisten «assigned» y «unresolved» en once observaciones. | Validar por formato fuente y preservar su declaración de cobertura, presencia, alineación y revisión. Una asignación provisional puede tener color declarado. |

[Código del piloto](https://github.com/yaboula/e-tajweed-v4/blob/d8716cdf62748164b42a94e88a971171b9a378ad/renderer/fatiha.py#L57) · [Esquema QRD](../schemas/qrd-page-pilot.schema.json) · [Adaptador 005](https://github.com/yaboula/e-tajweed-v4/tree/df1448054f5184555e18b4f9cd4a7c1789157526/experiments/principal-agent-02-page-005) · [Clusters de HarfBuzz](https://harfbuzz.github.io/working-with-harfbuzz-clusters.html)

- **004, 2:16–23.** La revisión 02 individualizó 448 índices y adjudicó 149 mediante grupos o trazos compartidos. Conservó 11 incertidumbres rosa/magenta y propuso correspondencias para 11 marcos. La lámina de marcos muestra por qué se deben enlazar por separado el borde y la tinta interior. La asociación de U+06DE con el medallón relleno de 2:15 vincula un índice de 004 con una región de 003 y sigue siendo una hipótesis. Se examinó la candidata y las láminas locales de revisión 02. Ese ZIP carece de una reconstrucción tipográfica equivalente a las de 005 y 006. [Informe de revisión 02](https://github.com/yaboula/e-tajweed-v4/blob/c5d17f5ab6c35ac7b7d03956e880e4eb3ab2e735/docs/principal-agent-01-page-004-revision-02.md)
- **005, 2:24–28.** El registro privado acredita 42 incidencias de proyección y cero reasignaciones cromáticas o de índice confirmadas. La yāʾ de «35:95–109», índice 102, muestra cuerpo gris en la impresión y la fuente añade dos puntos. El marco de los puntos de tāʾ marbūṭa en «31:280» quedó pendiente. La lámina E01 revisada muestra el medallón negro y blanco corregido, aproximaciones de marcos y la diferencia entre las formas de pausa. El adaptador añadió cinco correspondencias exactas y usó HarfBuzz C 10.2.0. [Informe 005](https://github.com/yaboula/e-tajweed-v4/blob/df1448054f5184555e18b4f9cd4a7c1789157526/docs/principal-agent-02-page-005.md)
- **006, 2:29–36.** La autoauditoría distingue cambios de lectura de la fuente impresa, como siete astas grises trasladadas de alif a lām, de problemas de representación. En el renglón 10 corregido, la reconstrucción colorea todo lām-alif donde la edición deja lām negra y una diagonal naranja o rosa. La hamza negra de «لِأٓدَمَ» se conserva por una excepción local. Las dos tintas verdes enmarcadas atribuidas a U+0657 y la asociación de U+06DE siguen como hipótesis. Hay diez observaciones rosa/magenta provisionales. [Informe 006](https://github.com/yaboula/e-tajweed-v4/blob/55583ee31f867a204db49706a19539dd74943067/docs/principal-agent-03-page-006.md)

Los estudios anteriores ya establecieron la receta exacta de 0.005, la elección de cv62 en la base Scheherazade, el papel de DigitalKhatt como donante, el contrato de offsets y la paleta. R01 reutilizó esas decisiones. Las pruebas nuevas miden correspondencia y geometría, dos propiedades que la cobertura Unicode de la fuente por sí sola no acredita. [Perfil tipográfico](../typography/profile.json) · [Contrato V2](page-text-consumption-v2.md) · [Paleta QRD](../catalogs/palette.json)

## 3. Evidencia experimental

### Censo del mapa legado sobre V2

Las 604 páginas utilizadas coinciden byte a byte con la publicación V2 de Drive. En cada uno de los 6.218 fragmentos se sustituyeron por espacios, solo en una copia diagnóstica, los intervalos registrados de 6.214 ordinales, 435 signos U+06DE y 14 signos U+06E9. Se dividió el resto por espacio y se conservaron los índices absolutos de entrada. Esta tokenización mide el piloto legado. El tratamiento editorial y la segmentación definitiva se validarán aparte.

| Comprobación | Resultado |
| --- | ---: |
| Unidades diagnósticas / secuencias distintas | 77.425 / 22.483 |
| Glifos emitidos por HarfBuzz directo / IDs distintos / GID 0 | 637.199 / 154 / 0 |
| Unidades donde falta algún valor de cluster de entrada | 27.074 |
| Unidades con algún valor de cluster repetido en la salida | 14.524 |
| Unidades que el mapa legado resolvió / rechazó | 68.519 / 8.906 |
| Páginas con al menos un rechazo | 603/604 |
| Rechazos en 004, 005 y 006 | 10/134, 12/125 y 20/138 |

Los 154 IDs acotan un primer inventario operativo bajo este perfil y esta segmentación. El catálogo deberá distinguir firmas y roles cuando se reutilice el mismo ID. El primer rechazo por unidad se concentró en «absAutoKashida» (2.299), «uni0651064F» (2.149), «uni06440627» (1.264), «uni0627.fina» (1.047), «uni0654064F» (675) y «uni06440627.fina» (594). Los índices de cluster ausentes o repetidos son señales para enumerar casos de prueba. La composición puede ser correcta en ambos casos. [Código y reproducción](../experiments/renderer-r01/README.md)

### Separación vectorial con 0.005

Se extrajeron contornos de tres glifos emitidos por HarfBuzz 15.0.0 con cv62=1. Para tāʾ marbūṭa se agrupó el hueco con el cuerpo antes de pintar el par de puntos. Para shadda y fatḥa, y para lām-alif, se usaron las referencias y transformaciones nativas de la tabla glyf. Se dibujó la misma geometría como contorno monocromo y como dos capas. MuPDF 1.27.1 rasterizó ambas versiones a 32, 128 y 512 px/em.

| Muestra | Cambio de alfa a 32 / 128 / 512 px/em | Intersección opaca a 512 | Efecto de invertir las capas a 512 |
| --- | ---: | ---: | ---: |
| Tāʾ marbūṭa, cuerpo con hueco y puntos | 0 / 0 / 0 | 0 px | 0 px |
| Shadda con fatḥa, «uni0651064E» | 0 / 0 / 0 | 0 px | 0 px |
| Lām-alif, «uni06440627» | 11 / 16 / 33 px | 2.754 px | 3.096 px |

En lām-alif se añadió un píxel por encima del umbral alfa 128 a 512 px/em frente al monocromo. A 32 y 128 px/em no hubo cambio al mismo umbral. La intersección opaca demuestra que esas capas **se superponen**. Pintarlas en orden fijo da una prioridad visual reproducible, pero la prioridad necesita adjudicación. Para colores incompatibles se propone conservar una unión neutra hasta que haya una partición aprobada del trazo. La muestra demuestra viabilidad para capas disjuntas y detecta un fallo de la superposición ingenua. Los colores de prueba son instrumentales y la sonda no certifica el resto de los glifos. [Especificación glyf](https://learn.microsoft.com/en-us/typography/opentype/spec/glyf) · [Código y reproducción](../experiments/renderer-r01/README.md)

### Deformación en el SVG corregido de 006

La sonda lee la escala efectiva de los 138 grupos de palabra del SVG sellado. La razón horizontal/vertical va de **0,7329 a 1,5049**, con mediana **1,0243** y **33 palabras** fuera del intervalo diagnóstico **[0,8, 1,2]**. La causa es el ajuste independiente a las cajas observadas. El intervalo cuantifica el efecto del piloto. Para la primera validación se propone exigir escala isotrópica en ambos modos. [Código y reproducción](../experiments/renderer-r01/README.md)

## 4. Alternativas evaluadas

| Opción | Ventaja | Limitación y riesgo | Decisión |
| --- | --- | --- | --- |
| Un relleno por glifo tras componer | Sencillo, portable y fiel cuando la región entera tiene una tinta adjudicada. | Extiende color a puntos, a otra letra o a un trazo compartido si el alcance observado es menor. | Usar como caso directo con cobertura demostrada del glifo. |
| Texto web con tramos por color o composición por carácter | Selección nativa y poca infraestructura cuando el estilo se aplica a tramos tipográficos completos. | La pintura distingue caracteres o fragmentos, mientras el QRD distingue componentes. Forzar límites de composición puede cambiar GSUB, ligaduras, anclajes y kerning. | Conservar el texto original en la capa accesible y proyectar el color sobre la geometría ya compuesta. |
| Componentes TrueType, contornos agrupados y particiones vectoriales | Mantiene los avances y anclajes. Permite pintar por ocurrencia y reutilizar el conocimiento. | Un hueco puede confundirse con otra parte. Las intersecciones necesitan prioridad adjudicada o partición. Una nueva huella invalida selectores previos hasta su reevaluación. | Base recomendada. Priorizar glifo directo y componentes nativos. Revisar agrupamientos y particiones. |
| COLR/CPAL con capas fijas | Formato OpenType para trasladar representaciones multicapa a motores compatibles. | La relación entre capas y entradas de paleta pertenece a la fuente. Habría que agregar una asignación de colores por ocurrencia, gestionar variantes o implementar pintura propia. La superposición y la adjudicación siguen pendientes. | Evaluar como optimización posterior si un cliente justifica distribuir una fuente de color. |
| Cambios en contornos, sustituciones o anclajes de la fuente | Corrige un signo funcionalmente ilegible o una colisión reproducible aun con buena composición. | Afecta el corpus, los hashes y el catálogo. Cada contorno nuevo requiere procedencia y revisión de licencia. Desactivar funciones para separar piezas cambia la composición. | Reservar para defectos tipográficos comprobados o componentes imposibles de proyectar con fidelidad. |
| Segmentar la imagen de MASTER-606 y reutilizarla como representación | Excelente referencia para cotejar color y posición observados. | Mezcla tinta, rasterización y decisiones gráficas de otra fuente. Carece de correspondencia reutilizable y de reflujo. | Usar como evidencia en auditoría. El catálogo deriva sus regiones de la fuente de salida. |

[Desarrollo OpenType para escritura árabe](https://learn.microsoft.com/en-us/typography/script-development/arabic) · [COLR](https://learn.microsoft.com/en-us/typography/opentype/spec/colr) · [CPAL](https://learn.microsoft.com/en-us/typography/opentype/spec/cpal)

## 5. Arquitectura y contratos

~~~mermaid
flowchart LR
  V["Warsh V2.1 y contrato textual V2"] --> I["Validación de texto y referencias"]
  Q["Candidata QRD y paleta oficial"] --> I
  I --> H["Composición HarfBuzz con perfil fijado"]
  F["Fuente y perfil OpenType"] --> H
  H --> P["Proyección de tinta por región"]
  I --> P
  C["Catálogo de componentes"] --> P
  P --> A["Auditoría con anclas y láminas"]
  P --> L["Lectura con reflujo y escala uniforme"]
  P --> M["Registro por observación y diagnóstico"]
~~~

### Entradas y composición

1. **Adaptación por formato.** Aceptar el QRD piloto y el formato manual de 005 mediante adaptadores distintos, probados con candidatas reales. Validar claves e intervalos sobre Warsh V2.1 y el manifiesto activo de V2. Registrar el ID de origen, los IDs de aleya y los intervalos absolutos semiabiertos en puntos de código. Una observación puede tener varias referencias y una referencia puede tener varias partes. El ID de observación se trata como opaco. El adaptador devuelve errores localizados y la cobertura declarada para distinguir fondo negro de tinta sin evidencia.
2. **Proyección textual reversible.** Conservar todo el Unicode en orden lógico, incluidos espacios, controles, marcas y ordinales heredados. Evitar la normalización de la fuente de datos. Mapear cada posición del buffer de composición a su offset de origen. Consumir los ordinales verificados en la proyección editorial usando el entero de aleya y su ancla. Conservar U+06DE y U+06E9 como signos registrados y resolver su capa visual según la relación documentada. Cada ocurrencia se representa una sola vez cuando hay equivalencia validada.
3. **Composición contextual.** Pasar tramos cohesivos en orden lógico con dirección, script, idioma, nivel de cluster, funciones y parámetros fijados. Usar HarfBuzz para GSUB y GPOS y conservar los índices, las banderas, los avances y los desplazamientos. Un tramo de árabe puede contener varias palabras. Aplicar UAX #9 cuando convivan direcciones y respetar los límites que HarfBuzz marca como sensibles al corte. Determinar los saltos y recomponer con el contexto correcto al cambiar el ancho. Fijar primero el perfil exacto del entorno de referencia, incluido el comportamiento del piloto con idioma no fijado, y validar la equivalencia antes de adoptar un valor explícito como «ar». [Alcance de HarfBuzz](https://harfbuzz.github.io/what-harfbuzz-doesnt-do.html) · [Banderas del buffer](https://harfbuzz.github.io/harfbuzz-hb-buffer.html) · [UAX #9](https://www.unicode.org/reports/tr9/)

### Catálogo de componentes y pintura

La clave combina **SHA-256 de fuente, versión de HarfBuzz y perfil, ID de glifo y firma de entrada/contexto relativo** cuando el ID por sí solo resulte ambiguo. Guardar la firma de contorno y las transformaciones, además de revisar etiquetas como cuerpo, punto, marca, letra pequeña, pieza de ligadura y unión. Así una entrada puede aplicarse en cualquier página. Una observación se vincula por referencia de origen y parte, mientras la región se define en el espacio de diseño del glifo. La caja de MASTER-606 permanece en el sistema de coordenadas de la imagen a la que pertenece.

Aplicar en orden de preferencia el glifo completo, los componentes nativos disjuntos, los contornos agrupados conservando sus huecos y las regiones revisadas de un trazo continuo. Para una región recortada o una unión aprobada, preservar la silueta fuente mediante recorte y asignar cada zona a su dueño o a un grupo revisado. Una unión con un único color confirmado puede pintarse como grupo. Una unión con colores incompatibles se mantiene neutra hasta tener un límite o una prioridad aprobada. «absAutoKashida» y comparables se conservan dentro del resultado compuesto y se adjudican a una relación de unión, sin crear un punto de código ni copiar el color de su cluster.

El registro de salida conserva en campos independientes el **estado de la evidencia** y el **resultado de proyección**. Los estados de proyección propuestos son «directa», «equivalente validada», «compartida», «pendiente» y «sin trazo observado». Registrar por separado controles sin dibujo, signos editoriales y cobertura de fondo declarada. Cada pendiente incluye motivo, observaciones afectadas, referencias Unicode, ancla de inspección y huella del perfil. Mostrar en auditoría un indicador seleccionable de pendiente separado de la tinta. En lectura, reservar un tratamiento neutro y un acceso a detalle que preserve la legibilidad. El color neutro es una convención de interfaz y no una decisión atribuida al QRD. Si la fuente añade un componente necesario para su propia escritura, como los puntos de una yāʾ, registrar la divergencia y preservar la integridad tipográfica. No usar la observación del cuerpo para decidir la tinta de esos puntos.

### Disposición de auditoría y lectura

- **Auditoría.** Tomar las bandas B2, los bloques E4 y los anclajes disponibles. Los 8.819 renglones y las 227 bandas editoriales ofrecen una referencia de página. WORD-MAPPING se validó por palabra en un piloto. Cuando falte el enlace de renglón o palabra, comparar por la unidad cuya asociación esté acreditada e indicar la precisión. Colocar la línea con avances naturales y escala uniforme. Si la composición difiere en ancho, ofrecer láminas lado a lado o una referencia a la caja, dejando visible cualquier desajuste. Reservar espacio para basmalas, cabeceras, marcadores de aleya, marcos, ornamentos y signos de pausa. Dibujar los elementos editoriales con geometría versionada y con dígitos fijados, sin depender de las fuentes instaladas. Asociar el contenido de un marco a la parte textual o editorial correspondiente. [Inventario E4](line-segmentation-04.md) · [Alcance de WORD-MAPPING](word-mapping-01.md)
- **Lectura.** Usar avances de la fuente, márgenes y escalas isotrópicas. Comenzar alineando a la derecha y distribuir el espacio entre palabras dentro de límites acordados si la justificación es necesaria. Hacer reflujo o ajustar tamaño cuando se agote el margen. La extensión caligráfica de las uniones, si se adopta, exige funciones tipográficas revisadas y estabilidad de la proyección. Conservar el Unicode fuente sin insertar tatweel. Calcular el interlineado con la tinta superior e inferior real y reservar espacio entre bandas. Mantener selección y foco por palabra o aleya con texto lógico accesible, idioma árabe y controles que identifiquen la aleya. Evitar reanunciar la misma palabra desde el SVG y la capa accesible. [Requisitos de disposición árabe](https://www.w3.org/TR/alreq/#justification)
- **Atribución de defectos.** Comparar primero salidas GID/avance/offset, después contorno aislado (incluida la marca con su base), luego colocación natural y finalmente vista con tinta y editoriales. Una marca desplazada ya en la salida OpenType remite al perfil o a los anclajes de la fuente. Si aparece después de encajar o recortar, remite a la presentación. Registrar colisiones con el componente vecino y su contexto, preservando los contactos previstos entre piezas.

### Integración y autonomía

Proponer una sola CLI de referencia en Python, reutilizando el lock y los validadores existentes. La entrada mínima incluye candidata, modo y un manifiesto con corpus, publicación textual, fuente, perfil, catálogo, paleta y, en auditoría, inventario de geometría con imagen opcional. Resolver los recursos por identificador y SHA-256 en un área de trabajo autorizada, con entradas explícitas. La CLI devuelve SVG autónomo, PNG con rasterizador fijado para auditoría y JSON con composición, estados, coordenadas y huellas. Los datos se serializan de forma determinista. Un error de integridad impide emitir una vista válida. Un pendiente de representación produce una vista parcial identificada y un código de salida distinguible si se solicita validación estricta.

La ejecución local puede comenzar en Codex con el entorno bloqueado. ChatGPT u otros clientes usan el mismo servicio de renderizado de referencia o un ejecutor con dependencias equivalentes, con capacidades y acceso a Drive verificados en el entorno de despliegue. Una versión diferente de HarfBuzz, como el enlace 10.2.0 de 005, requiere una prueba comparativa y queda identificada en la salida. El cliente de lectura puede consumir SVG y registro desde un servicio o desde paquetes generados previamente. Evaluar WebAssembly si se requiere reflujo local u operación sin conexión. El navegador puede presentar la misma geometría de auditoría usando los contornos ya resueltos.

Cachear composición y geometría por texto exacto, límites de contexto y huella del perfil. Mantener decisiones de tinta y estilo en capas separadas. Medir tiempos en frío y caliente, P50/P95, memoria y bytes de SVG/PNG por página, en Windows y Linux y en los dispositivos de lectura elegidos. El localizador de entradas y los tiempos del censo aún no miden el rendimiento de esa CLI.

## 6. Cambios propuestos

| Superficie | Cambio |
| --- | --- |
| Fuente | Fijar la huella exacta de 0.005 como base experimental. Conservar su receta, avisos y procedencia. Priorizar defectos reproducibles de signos, perfiles o anclajes antes de editar el binario. Toda versión nueva obliga a comparar GSUB, GPOS, métricas y contornos, y a revalidar el catálogo. Resolver licencias y avisos antes de distribuir una derivada. |
| Renderizador | Separar composición, disposición y pintura. Incorporar un catálogo tipográfico versionado y un registro por observación. Sustituir excepciones de página por reglas verificadas por firma. Conservar los pilotos como controles de regresión. |
| Datos | Reutilizar corpus, V2, paleta y QRD fuente. Introducir inicialmente un adaptador y un contrato derivado de proyección con IDs opacos, partes semánticas, espacios de coordenadas y motivos de pendiente. Cambiar el QRD fuente solo si casos reproducibles muestran que una relación necesaria no puede expresarse sin pérdida. |

## 7. Validación del corpus y criterios de aceptación

1. **Inventario previo.** Componer 604 páginas con los límites de contexto definitivos. Enumerar glifos efectivos, firmas de agrupación, caracteres desdoblados y marcas por posición. Incluir los 6.218 fragmentos, cuatro cortes transpaginales, las 113 aperturas editoriales, las cabeceras, 12 ornamentos vacíos y el caso del ordinal con U+06D6 precedente en 16:123. Separar conteos de instancias y firmas. Las frecuencias dan prioridad a la revisión y las familias raras reciben casos propios.
2. **Catálogo comprobado.** Reutilizar las equivalencias de continuidad y los datos de 004–006. Generar candidatos de catálogo desde GSUB/glyf y las salidas efectivas. Validar por familia las regiones y sus dueños sobre un conjunto de casos separado, con páginas de distintas suras y posiciones inicial, medial, final y aislada. Reservar casos de signos, lām-alif multicolor, letras con varios puntos, huecos, trazos continuos, negro explícito y evidencia rosa/magenta provisional. La ausencia de una candidata QRD auditada en una página permite validar composición y registro de cobertura. La fidelidad cromática se certifica únicamente donde exista evidencia revisada.
3. **Control tipográfico y visual.** Medir tinta contra límites de línea y de página. Detectar recortes y colisiones entre elementos independientes, manteniendo una lista revisada de uniones y contactos legítimos. Revisar en pantallas pequeñas y grandes con dos tamaños o más. Como primera matriz, proponer anchuras de 320, 390, 768 y 1.280 CSS px, tamaño nominal y zoom al 200 %, y calibrarla con lectores Warsh. Comparar primero la versión monocroma y después la proyección cromática. En auditoría, medir por región y cotejar láminas con su resolución de origen. Una comparación de píxeles de fuentes distintas sirve para localizar diferencias, mientras la equivalencia requiere revisar el componente correspondiente.
4. **Repetición.** Ejecutar dos veces con las mismas entradas y repetir en los entornos de referencia. Comparar hashes de resultados canónicos y el mapa GID/avance/desplazamiento de la fase de composición. Para comparar PNG bit a bit fijar rasterizador, versión, perfil de color y parámetros. Una comparación entre rasterizadores exige una tolerancia explícita y una revisión con zonas opacas y bordes por separado.

| Dimensión | Criterio propuesto |
| --- | --- |
| Integridad | Igualdad exacta con el Unicode de V2 en el 100 % de fragmentos. Cero GID 0 para texto que deba producir tinta. Cada intervalo de origen tiene disposición textual, editorial, de control o un motivo de pendiente explícito. |
| Trazabilidad cromática | El 100 % de las observaciones tiene estado y referencia a la salida o a su pendiente. Cero aplicaciones de un color confirmado a una región sin adjudicación. Los rellenos confirmados usan valores sRGB de la paleta oficial. Medir por separado contaminación en zona opaca y discrepancias de antialias en bordes. |
| Invariancia geométrica al recolorear | Mismos GID, coordenadas y avances. Unión geométrica de las regiones de tinta igual al contorno base en casos en que solo cambia el color. Cero alteraciones de píxeles de núcleo fuera de la región adjudicada en el rasterizador fijado. Medir discrepancias de alfa de borde antes de fijar tolerancias. |
| Proporciones y espacio | Escala uniforme por tramo en la primera versión. Cero recortes de contenido y cero colisiones involuntarias confirmadas en las salidas completas. Medir distancia de tinta entre renglones y distribución de espacios en em, reportando mínimos y percentiles. Fijar el intervalo aceptable tras calibrarlo contra la fuente y el corpus. |
| Elementos editoriales e interacción | Cada ordinal requerido aparece una sola vez con su entero correcto. Cada signo, basmala, cabecera o marco tiene ubicación, relación y estado verificable. Orden lógico y selección de palabra preservados tras el reflujo. |
| Cobertura y rendimiento | Informar porcentajes y denominadores de proyección directa, equivalente, compartida y pendiente, por ocurrencia, firma, página y familia. Publicar métricas P50/P95 y de memoria del entorno fijado. Los umbrales de aprobación requieren una medición de referencia y decisión del propietario. |

## 8. Fases posteriores y decisiones del propietario

| Fase propuesta | Resultado que permitiría pasar a la siguiente |
| --- | --- |
| 1. Perfil y contratos | CLI de referencia con validación de entradas, registro reversible de Unicode y composición monocroma reproducida en los pilotos. Prueba de equivalencia de runtimes e idioma. |
| 2. Catálogo y pintura | Inventario firmado por perfil, catálogo inicial con casos representativos y tratamiento comprobado de ligaduras, puntos, huecos y uniones. Los fallos de adjudicación quedan pendientes de forma verificable. |
| 3. Disposición de los dos modos | Auditoría por anclas con precisión declarada y lectura con reflujo isotrópico. Validación independiente de signos editoriales, pausas, tamaños, accesibilidad y geometría. |
| 4. Validación integral y empaquetado | Barrido de las 604 páginas, inspección de la muestra reservada, informe de calidad y rendimiento y decisión sobre despliegue y distribución de fuentes. |

Requieren aprobación explícita del propietario:

1. Adoptar la arquitectura híbrida y autorizar el inicio de la siguiente misión.
2. Aprobar la convención visual para una zona sin adjudicar y el nivel mínimo de cobertura demostrada por modo. Una evidencia provisional debe permanecer identificable incluso si se ofrece una vista exploratoria.
3. Seleccionar quién valida equivalencias y fronteras gráficas en uniones ambiguas, y quién aprueba la forma editorial de signos, marcos y medallones. Llevar a revisión los casos U+06DE y U+0657 citados antes de consolidarlos como reglas.
4. Autorizar cualquier versión nueva o distribución de la fuente y cualquier evolución del formato QRD de origen que resulte necesaria.
5. Aprobar la matriz de dispositivos, tolerancias de rasterización, límites de espaciado y presupuesto de rendimiento una vez obtenida una línea base de la CLI propuesta.

## 9. Custodia y reproducción

La rama de investigación se creó desde «d8716cdf62748164b42a94e88a971171b9a378ad», base común de los tres pilotos. El código de las tres sondas se puede ejecutar con el entorno bloqueado del repositorio. La rama contiene el informe, decisiones propuestas, instrucciones y código experimental. [Instrucciones de reproducción](../experiments/renderer-r01/README.md)

El ZIP privado de R01 contiene resultados, SVG/PNG de las sondas, recortes de los pilotos e inventario con huellas. Drive devolvió **589.215 bytes** y SHA-256 **860c1e46c2c11682598258fd48015e11980d4fc9ad60f377dfa3d682c793bd8c**, coincidentes con la copia local. La carpeta y el ZIP tienen permiso de propietario únicamente. [Evidencias R01 en Drive](https://drive.google.com/file/d/1LEm0ykLn5Z2OBN12Y4WIZv4nerYt6gDn/view?usp=drivesdk)

Se cotejaron las huellas remotas de V2, 005 y 006 con sus copias utilizadas. En 004, Drive confirmó el paquete de revisión inicial. La subcarpeta histórica «Revisión 02» apareció listada en su carpeta padre pero devolvió HTTP 404 al consultarla directamente con la conexión disponible. Se usó el paquete local de revisión 02, que pasó la comprobación CRC y coincide con su checkpoint local. Su candidata y recortes quedan identificados por huella en el inventario privado de R01.

La repetición de las tres sondas produjo los mismos datos, con la excepción esperada del tiempo local del censo, y los mismos SVG/PNG. Las 69 pruebas existentes pasaron en el checkout con fixtures oficiales, cuyo código de pruebas, herramientas y renderizador coincide con la base de R01. En el worktree limpio de R01 pasaron 64 y se omitieron las cinco que requieren esos fixtures.
