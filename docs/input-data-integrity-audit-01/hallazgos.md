# Inventario de hallazgos

Los nombres de archivo de evidencia corresponden al ZIP privado del checkpoint de la auditoría.

| ID | Impacto | Hallazgo y alcance |
| --- | --- | --- |
| H01 | Bloqueante | La basmala editorial impresa carece de un registro en el JSON. 113 indicios de alta similitud emparejados, con 21 aperturas en página distinta de la cabecera |
| H02 | Bloqueante | El contrato de consumo no resuelve la diferencia entre ordinales heredados y ligaduras Unicode. Los 6.214 marcadores terminales y los offsets están expuestos a esa interpretación |
| H03 | Relevante | Dos contactos de trazos con la leyenda inferior y notas fuera del rectángulo. Casos 006, 461, 077 y 315 |
| H04 | Relevante | Los validadores estructurales aceptan un desplazamiento compartido en memoria. Los dos métodos de detección pueden omitir una misma figura |
| H05 | Relevante | Identidad editorial abierta para 12 ornamentos y correspondencia pendiente entre signos textuales y su presentación impresa |
| H06 | Menor | Tinta exterior de identidad indeterminada en la esquina de 565. La exclusión es visible y queda fuera de los límites acordados |

## H01 · Basmala sin registro

El raster de 208 empieza por la fórmula. El encabezado de la sura 10 está al pie de 207 y su primera aleya está en 208. Los objetos editoriales de las dos páginas solo admiten cabeceras y ornamentos vacíos. En 001 el piloto tipográfico ya conserva una basmala como observación editorial separada. La causa es el alcance del esquema y su generador. Las 113 coincidencias se obtienen directamente de píxeles, sin consultar textos ni posiciones de cabeceras durante la búsqueda. La asociación con cabeceras se calculó después, con verificación visual focal y control en 187. Evidencia en `visual.json`, `basmala-samples.png` y `boundary-samples.png`. [Esquema de página](../../schemas/et-v4-page-text-v1.schema.json) · [Esquema del piloto](../../schemas/qrd-page-pilot.schema.json)

La correspondencia gráfica necesita poder asignar o excluir esa tinta por una regla explícita. Registrar por separado la basmala de apertura con página, región y sura asociada preservaría los IDs y bytes de las aleyas. Las 21 aperturas transpaginales deben probarse como casos propios.

## H02 · Ordinales heredados y normalización

El intervalo U+FC00–U+FD1C tiene 285 valores usados como ordinales terminales del maestro. En el estándar esos puntos de código tienen semántica de ligaduras árabes. El ejemplo U+FC00 pasa a U+0626 U+062C en NFKC. El informe de ejecución muestra los 6.214 textos afectados por NFKC, los 5.676 afectados por NFC y sus cambios de longitud. El experimento adversarial confirma que el verificador de producción rechaza una mutación NFC de una página incluso con su huella actualizada. La persistencia exacta del maestro está verificada y el riesgo surge al interpretar esos puntos de código como texto Unicode portable. Evidencia en `integrity-restored.json` y `adversarial.json`. [Tabla Unicode](https://www.unicode.org/charts/PDF/UFB50.pdf) · [UAX #15](https://www.unicode.org/reports/tr15/)

Fijar un contrato que preserve el campo de origen, represente el ordinal por su valor y haga explícita su separación del texto que se indexará o renderizará fuera de la fuente de proyecto. Si se publica una vista Unicode transformada, acompañarla de un mapa a los puntos de código originales y probarlo en los cuatro cortes, las marcas combinantes, los espacios especiales y los controles bidi.

## H03 · Contactos y marginalia

En 006 y 461, el rectángulo `[30,48,970,1455)` corta donde el descendente negro entra en la regla verde de la leyenda. El extremo fundido queda fuera. La posición y el hecho de que los píxeles conservados sean exactos se verifican directamente con el original. En 077 y 315, el recorte excluye anotaciones impresas del margen derecho. Se trata de exclusiones documentadas por la misión previa. El riesgo es convertir una decisión editorial del recorte en una afirmación de cobertura de todo el impreso. Evidencia en `crop-samples.png`. [Preparación rectangular](../prepare-images-01-rectangular.md)

Conservar los avisos geométricos de ambos contactos para la revisión de las formas completas. Definir explícitamente si las dos notas marginales entran en el QRD. El PDF nativo queda disponible para cotejo cuando se requiera incluir ese contenido.

## H04 · Dependencias y prueba de caja desplazada

El desplazamiento horizontal de 90 px de `p001-01` compartido entre detector y reconocedor conserva posición relativa de centros, traducción nativa, números y recuentos. La verificación geométrica y secuencial en memoria lo acepta. La asociación de caja con píxeles se pierde en ese contrafactual. Los puntos de entrada con SHA-256 fijo rechazarían la alteración de los artefactos publicados. No se observó un desplazamiento comparable en la muestra independiente ni se demostró que la salida oficial tenga ese defecto. Evidencia en `adversarial.json`.

Como condición para certificar localizaciones para alineación, añadir un contraste de presencia visual de la inscripción y de la caja candidata sobre el raster con una muestra que no provenga de una lista de detecciones, y conservar la prueba de desacuerdo de geometría compartida. Los recuentos y números dentro de cada sura pueden seguir como controles adicionales.

## H05 · Ornamentos y signos pendientes de clasificación

Los 12 recortes muestran un contorno ornamental de cámara despejada sin número visible. La revisión de los parches confirma la observación, mientras que su función editorial queda abierta. Las 435 etiquetas U+06DE y las 14 U+06E9 aciertan en el índice textual del maestro. La edición puede representar esos valores con convenciones gráficas diferentes. Todavía falta un cotejo signo por signo y el contrato actual expresa posiciones textuales. Evidencia en `number-exceptions-blind.png`, `visual-observations.json` e `integrity-restored.json`.

Mantener explícito el estado de clasificación de los vacíos y verificar las correspondencias gráficas al incorporar estos signos al QRD. La etiqueta de texto por sí sola no debe utilizarse para asignar píxeles.

## H06 · Fragmento exterior de 565

La ampliación del JPEG físico 567 muestra tinta oscura en la esquina superior derecha, fuera del rectángulo. La falta de contexto impide atribuirla. La exclusión es coherente con el recorte aprobado. La evidencia disponible no muestra impacto sobre la lectura interior. Evidencia en `crop-samples.png`. [Preparación rectangular](../prepare-images-01-rectangular.md)
