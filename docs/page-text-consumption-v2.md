# Contrato de consumo de et-v4-page-text/2

## Fuente y coordenadas

Cada fragmento conserva un intervalo semiabierto `[inicio, fin)` de puntos de código Unicode con origen cero sobre el `aya_text` de la aleya completa. `text` contiene exactamente ese intervalo. La identidad de la aleya viene de `id`, `sura` y `ayah`. La identidad y el SHA-256 de la imagen están en `image`. Las cajas gráficas siguen el convenio `[x0, y0, x1, y1)` con origen arriba a la izquierda.

Está prohibido normalizar el texto de referencia o sus fragmentos a NFC, NFD, NFKC o NFKD. También deben preservarse el orden de las marcas combinantes, los controles bidi, los espacios normales y no separables, y los separadores que quedaron en la primera página de cada corte. Comprobar la igualdad exacta frente al `aya_text` original antes de utilizar coordenadas. Las coordenadas se interpretan sobre puntos de código, con independencia de los índices UTF-16, los bytes UTF-8 y el orden visual.

## Referencia textual y número de aleya

El carácter señalado por `encoded_signs.kind = "encoded_verse_end"` permanece en `text`. Su intervalo se excluye al seleccionar los puntos de código que entran en la correspondencia cromática textual. El número visible se toma del entero `ayah` y su región de `numbered_marker`. La numeración se aplica a los fragmentos `complete` y `final`. El fragmento `initial` carece de marcador y sus coordenadas pertenecen íntegramente al fragmento.

En Python, `tools.page_text_contract.correspondence_spans(fragment, original_ayah)` comprueba la igualdad con la fuente y devuelve los intervalos absolutos elegibles, sin crear una variante de texto. `printed_ayah_number(fragment)` devuelve el entero `ayah` cuando hay marcador. El verificador v2 comprueba estos contratos en los 6.218 fragmentos. Los consumidores que implementen el contrato en otro lenguaje deben aplicar la misma igualdad y los mismos intervalos. Cualquier proceso de visualización puede conservar su estado propio de diseño, con los intervalos referidos siempre al original.

## Editorial

`editorial.opening_basmalas` contiene las fórmulas impresas de apertura. Cada elemento identifica la apertura como `basmala-sNNN`, da su sura y `header_page`, y delimita una región en la imagen de su propio archivo de página. Cuando `header_page` es la página anterior, la caja sigue perteneciendo a la página del registro. La lista se ordena de arriba abajo. La región delimita la fórmula, con margen de búsqueda. La correspondencia de palabras y grafemas queda para una fase posterior. La sura 9 carece de una fórmula de apertura en esta edición. Una fórmula que ya pertenece a un `aya_text` continúa tratándose según los índices de esa aleya.

`editorial.empty_ornaments` conserva los doce ornamentos de interior vacío. `encoded_signs` conserva las referencias textuales de U+06DE y U+06E9. Hasta que se demuestre la equivalencia gráfica, su identificación o asociación visual sigue pendiente. Los metadatos de validación registran ese estado explícitamente.
