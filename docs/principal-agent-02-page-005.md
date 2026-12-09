# ET-V4 · PRINCIPAL-AGENT-02 · página 005

**Estado: draft — pendiente de auditoría independiente.**

La candidata QRD de la página 005 de سورة البقرة (2:24–28) conserva la extracción visual inicial de 125 palabras en cuatro bloques E4 y quince renglones. Se parte del commit `c5d17f5ab6c35ac7b7d03956e880e4eb3ab2e735` de `codex/principal-agent-01-page-004`, sin modificar las ramas preexistentes.

[Checkpoint privado de Drive](https://drive.google.com/drive/folders/11vtZ6Ah1HBCxZOTyhv45tHEJVi5oX9Dm) · [Paquete íntegro de revisión](https://drive.google.com/file/d/1makQbPmBwfRgknRuM1tguLqY74yRXG7T/view) · [Candidata revisada](https://drive.google.com/file/d/1Xd96KsJSyE3Pk9TQjnoPBaCYYmNiXjKr/view).

## Evidencia y cobertura

| Control | Resultado |
| --- | ---: |
| Bloques / renglones / palabras | 4 / 15 / 125 |
| Puntos de código de fragmentos / palabras fieles al corpus | 1138 / 1006 |
| Índices con color no negro / registros de componentes | 260 / 300 |
| Glifos proyectados / no negros | 973 / 237 |
| Reasignaciones cromáticas o de índice confirmadas | 0 |
| Incidencias de proyección individualizadas | 42 |
| Marcos añadidos aproximadamente / medallones corregidos cromáticamente | 9 / 5 |
| Pruebas del repositorio | 64 superadas, 5 omitidas |

Se cotejaron las cuatro huellas PNG y RGB, las listas de palabras de los contextos E4, seis fragmentos del corpus y el catálogo de color oficial. La fuente experimental 0.005 se reconstruyó desde las fuentes maestras y la receta de continuidad privada, con coincidencia exacta del SHA-256 `18b3516609807a12a1e74c790678c9ad2b976e90d5626aaaacb28b447d0ed490`. Se reutilizó `renderer/fatiha.py` (blob `00a334d26d52b2ff3a66bfff06fde2c999721d04`) sin modificarlo. El adaptador compone mediante `Shaper`, `word_paths` y `marker_svg` existentes. Se añadieron cinco correspondencias de sustitución tipográfica exacta, un enlace mínimo a HarfBuzz nativo y la proyección editorial opcional. No se repitió la extracción ni se creó un motor nuevo.

## Resultado de autoauditoría

La revisión de originales y ambas reconstrucciones no confirmó ningún cambio de clase cromática o índice. Se conservaron las 300 correspondencias; tres pares de marcas rosas se mantienen provisionales ante compatibilidad de píxeles con magenta oscuro. La yāʾ de `35:95-109`, índice 102, tiene cuerpo gris en la fuente impresa sin par de puntos grises separado; el glifo 0.005 añade dichos puntos. Se registra esta divergencia de proyección y no se atribuye tinta a puntos no observados. El marco de los puntos de tāʾ marbūṭa `31:280` queda sin proyección por falta de separación del glifo. Los 16 signos U+06D6 y varios sukūn presentan formas distintas de las impresas. En la segunda reconstrucción se corrigió el color de los cinco medallones (negro/blanco) y se aproximaron nueve marcos, sin alterar los glifos del texto.

U+06DE `32:0` no se localiza como signo independiente en E02. El medallón precedente 24 presenta relleno negro; se registra como hipótesis de asociación, no como hecho confirmado.

## Límites

- La candidata sigue usando el esquema manual original, no el contrato de página del piloto Fātiḥah; el adaptador consume directamente sus correspondencias. Las cajas de palabra y líneas base son aproximaciones para comparación, no geometría certificada de WORD-MAPPING.
- El entorno de ejecución no permite instalar la versión bloqueada de `uharfbuzz`; se utilizó HarfBuzz C 10.2.0 y Python 3.13.5/FontTools 4.63.0. Las cinco pruebas omitidas necesitan imágenes y detecciones oficiales del checkpoint de marcadores. Las formas, los trazos compartidos y la geometría de los recuadros requieren revisión independiente.
- Los maestros y productos privados permanecen en Drive, de acuerdo con la organización del proyecto. El archivo ZIP conserva la candidata inicial sin modificación, la revisada, el registro de 42 incidencias de proyección y cuatro incertidumbres individualizadas, las ocho láminas de comparación, SVG/PNG, proyección por glifo, verificación y código de reproducción. No incluye binarios tipográficos.

## Huellas de entrega

| Archivo | SHA-256 |
| --- | --- |
| Candidata inicial JSON | `a1c86da0b7b6c2c9c26e24bb7e4d3ebdb8650d4207abefb50615756c06b63588` |
| Candidata revisada JSON | `56f76733aa2316e4a926a0e586f8f02f4610047fbcc111ede63ebfa4067ed937` |
| Registro de auditoría JSON | `a6e3f18093b1b8dcc5fcdf7913ee0da4b7275d01fb29b28b3de86045aabd323a` |
| QRD-005-entrega.zip (7.102.170 bytes) | `12624241c96c8d889285bebadcd14834ed6890b2643250ae85e2efaddf148366` |

Los tiempos de ejecución medidos fueron 1,703 s para la reconstrucción inicial, 1,812 s para la revisada y 1,273 s para las pruebas. No se cronometró por separado la revisión visual. **No se declara aprobada la candidata.**
