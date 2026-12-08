# ET-V4 — Imágenes preparadas y restauración

La versión operativa son los **604 PNG RGB del recorte rectangular aprobado**. La consolidación conserva sus 729.888.644 bytes y el manifiesto de geometría `0a4d568f6568441447e79ec94e1babf3fd0bf46c1a6f80d002fb7aaaa842f189`.

| Material | Ruta oficial |
| --- | --- |
| PNG rectangulares | Local `generated/prepare-images-01/result/prepared/`. Drive `E-TAJWEED V4 / Imágenes preparadas`, en ocho ZIP por intervalo de imágenes |
| Coordenadas y SHA-256 por imagen | `generated/prepare-images-01/result/manifest.json` y `manifest.json` en la carpeta oficial de Drive |
| Índice de restauración | `generated/prepare-images-01/checkpoint.json` y `checkpoint.json` en la carpeta oficial de Drive |
| Maestros y originales | `tajwid-warsh.pdf`, `warshData_v2-1.json`, `.local/sources/` y el paquete de `.local/continuidad/`. Sus copias privadas están en `E-TAJWEED V4 / Fuentes maestras` |
| Evidencia y mediciones | `generated/prepare-images-01/result/evidence/` y `evidencias.zip` en la carpeta oficial de Drive |
| Estado previo de QRD | `estado-privado-previo.zip` en la carpeta oficial de Drive. Conserva los 96 archivos del estado archivado y sus rutas de restauración |
| Código, pruebas e informes | Rama `codex/prepare-images-01-rectangular` de GitHub y `codigo.bundle` en la carpeta oficial de Drive |

El índice de Drive fija los enlaces, tamaños, SHA-256, revisiones y destinos de restauración. Sirve de catálogo para las cuentas con acceso autorizado. Los nombres de los ocho ZIP indican qué imágenes contiene cada paquete.

## JPEG bajo demanda

MASTER-606 contiene los 604 flujos JPEG originales. La verificación lee esos flujos directamente y coteja sus SHA-256 con el manifiesto. La extracción de prueba reprodujo los 604 JPEG byte por byte, por lo que las copias de JPEG en disco y en Drive se retiraron del almacenamiento operativo.

Para extraerlos cuando hagan falta, usa una carpeta de trabajo separada.

```powershell
uv run --locked python -m tools.prepare_images --extract-native generated/nativas-temporales
```

## Restauración

1. Recupera el commit del índice desde GitHub o desde `codigo.bundle`. Comprueba los tamaños y SHA-256 de los archivos de Drive contra el índice.
2. Coloca los maestros en las rutas de `sources/manifest.json`. Concatena `tajwid-warsh.pdf.part01` y `tajwid-warsh.pdf.part02` en ese orden para reconstruir `tajwid-warsh.pdf`. Comprueba su SHA-256 antes de continuar.
3. Extrae los ocho ZIP de PNG, `evidencias.zip` y `estado-privado-previo.zip` desde la raíz de la copia del repositorio. Coloca `manifest.json` en `generated/prepare-images-01/result/` y el índice en `generated/prepare-images-01/`. Extrae el paquete histórico en `.local/continuidad/paquete/` si vas a reproducir los experimentos previos.
4. Sincroniza el entorno y ejecuta las comprobaciones.

```powershell
uv sync --locked
uv run --locked python tools/verify_workspace.py
uv run --locked python -m unittest discover -s tests -v
uv run --locked python -m tools.prepare_images --output generated/prepare-images-01/result --verify
```

## Limpieza y trazabilidad

El paquete de estado previo se trasladó antes de retirar la carpeta anterior. Los 604 JPEG se recuperan del maestro. Los PNG con transparencia, los ZIP de JPEG y las copias temporales de generación y restauración se retiraron de las rutas activas. La evidencia conserva las comparativas del recorte aprobado, el atlas de franjas retiradas, las mediciones de límites y cinco registros históricos de la investigación del marco, incluido el manifiesto de la prueba con transparencia. Los informes y las decisiones anteriores siguen en el historial de Git.

El [informe de cierre de la preparación](input-data-integrity-close-01.md) enlaza la verificación final de estas imágenes y la colección textual que las utiliza.
