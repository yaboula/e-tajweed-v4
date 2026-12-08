# ET-V4 · Auditoría independiente de los datos de entrada

[Informe ejecutivo](informe-ejecutivo.md) · [Informe técnico](informe-tecnico.md) · [Matriz de comprobaciones](matriz.md) · [Inventario de hallazgos](hallazgos.md)

Esta rama está basada en `4c981c3b6a9c95185bcc3a57e35a145c7c4d7610`. Ejecutar desde la raíz de la rama de auditoría. Los maestros, los resultados oficiales y los recortes de evidencia se obtienen del área de Drive del propietario. El checkpoint privado de esta auditoría identifica sus fuentes, las huellas leídas de vuelta y el ZIP de evidencias.

## Dependencias y ejecución

Se verificó con Python 3.14.2 y las dependencias del bloqueo vigente. `audit.py` y `visual.py` leen artefactos y escriben en la ruta de evidencia indicada. `restore.py` requiere un destino nuevo. `adversarial.py` ejecuta el verificador de producción en directorios temporales y modifica copias desechables o datos en memoria.

```powershell
uv sync --locked --group ayah-markers
$audit = 'docs/input-data-integrity-audit-01'
$remote = '.local/remote'
$restored = '.local/restored'
$evidence = '.local/evidence'
New-Item -ItemType Directory -Force $evidence
uv run --locked --group ayah-markers python "$audit/restore.py" --remote $remote --target $restored --output "$evidence/restoration.json"
uv run --locked --group ayah-markers python "$audit/audit.py" --source $restored --text-zip "$remote/textzip.zip" --output "$evidence/integrity-restored.json"
uv run --locked --group ayah-markers python "$audit/visual.py" --source $restored --output $evidence --observations "$evidence/visual-observations.json"
uv run --locked --group ayah-markers python "$audit/adversarial.py" --source $restored --text-zip "$remote/textzip.zip" --output "$evidence/adversarial.json"
uv run --locked --group ayah-markers python -m unittest discover -s tests
```

Extraer `visual-observations.json` del ZIP privado de auditoría para repetir el cotejo anotado. El barrido se puede repetir sin aportar esas transcripciones. Para obtener una lectura nueva, utilizar las páginas que genera `visual.py` sin superposiciones antes de abrir el reconocimiento.

## Nombres de entrada para la recuperación

Guardar los cinco índices en `.local/remote` con los nombres `imagescp.json`, `detectioncp.json`, `recognitioncp.json`, `continuationcp.json` y `cp.json`. El último es el índice de PAGE-TEXT-DATASET-01. Enlaza hacia el índice de preparación, el de reconocimiento y el de continuidad. El de reconocimiento enlaza al de detección.

- Del índice de preparación se usan `tajwid-warsh.pdf.part01`, `tajwid-warsh.pdf.part02`, `warshData_v2-1.json`, los ocho `preparadas-*.zip` y `manifest.json`. Conservar los nombres de Drive.
- De detección, reconocimiento y continuidad se usan `resultados.zip`, `evidencias.zip` y `codigo.bundle`. Anteponer `detection-`, `recognition-` o `continuation-` en la copia de trabajo.
- Del índice de texto se usan `dataset-textual.zip` y `codigo.bundle`. Guardarlos como `textzip.zip` y `text-codigo.bundle`.
- El script comprueba tamaño y SHA-256 de los ZIP, los bundles, los maestros y el manifiesto. El índice de la auditoría conserva los SHA-256 de los cinco índices descargados. Para comprobar los bundles en Git, ejecutar `git bundle verify` sobre cada archivo validado.

La salida de `audit.py` debe indicar 604 páginas, 795.846.766 píxeles cotejados, 6.214 aleyas recompuestas y 6.226 referencias geométricas. El barrido de basmala devuelve 113 coincidencias. Su relación con las cabeceras está en `basmala_to_headers`. En el experimento adversarial la colección de control se acepta, los dos mutantes escritos se rechazan y el caso de desplazamiento compartido en memoria pasa los validadores parciales. Los datos detallados y los recortes se conservan en Drive.
