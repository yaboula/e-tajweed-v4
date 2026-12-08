"""Run and score the bounded E1–E4 pilot; all image and reference files stay private."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
from time import perf_counter

from PIL import Image

from tools.ayah_markers import PREPARED, load_manifest


MODEL = "gpt-6.1-terra"
MODES = (1, 2, 3, 4)
FROZEN_REFERENCE = "b1ede28b2867fd3310fc39fd972a1ca1f1046a6e50d9ca43953b6371ad44f590"
PROMPT = """Examina únicamente las palabras objetivo de las imágenes adjuntas. Las imágenes están en orden y conservan la escala del PNG. Cada palabra está especificada por su rectángulo en coordenadas del PNG oficial y por sus caracteres Unicode numerados desde cero. El origen y las filas de cada imagen se indican a continuación. Ignora los trazos de palabras contiguas aunque asomen en el rectángulo.
Registra solo las piezas que puedas observar. Registra cada cuerpo de letra, punto de letra, hamza, vocal o signo visible. Un cuerpo conectado de un solo color se registra una vez, con todos los índices que representa. Separa un cambio claro y deliberado de tinta dentro de un cuerpo. Agrupa los dos puntos que forman el signo de qaf como una unidad. Los puntos de una letra llevan el índice de esa letra. Distingue las marcas de vocal separadas. Devuelve cada pieza una vez con un punto aproximado (x,y) dentro de la pieza en coordenadas del PNG completo, índices Unicode de la palabra, y color de la lista black, gray, blue_dark, blue_light, green, orange, yellow, magenta_dark, pink. Si dudas del color, usa null. Si dudas de la atribución, usa una lista vacía. No uses herramientas ni referencias externas. Devuelve JSON con {"observations":[{"target":"...","x":0,"y":0,"indices":[0],"color":"black"}]}. No añadas prosa.
"""


def load(path):
    return json.loads(path.read_bytes())


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def packets(group, mode, image_path, directory):
    n = len(group["edges"])-1
    sizes = [min(mode, n-start) for start in range(0, n, mode)]
    images, coordinates = [], []
    with Image.open(image_path) as image:
        cursor = 0
        for i, size in enumerate(sizes, 1):
            top, bottom = group["edges"][cursor], group["edges"][cursor+size]
            patch = image.crop((0, top, image.width, bottom))
            path = directory / f"input-{i}.png"
            patch.save(path)
            coordinates.append({"imagen": i, "y_primera_fila": top, "y_fin_exclusivo": bottom})
            images.append(path)
            cursor += size
    return images, coordinates


def execute(prompt, images, directory, name):
    cmd = [shutil.which("codex.cmd") or "codex", "exec", "--ignore-user-config", "--ephemeral",
           "--skip-git-repo-check", "-s", "read-only", "--disable", "shell_tool", "-c", "mcp_servers={}",
           "-m", MODEL, "-c", 'model_reasoning_effort="low"', "--json", "-C", str(directory)]
    for image in images:
        cmd += ["--image", str(image)]
    events_path = directory/f"{name}-events.jsonl"
    if events_path.exists():
        attempt = len(list(directory.glob(f"{name}-failed-*.jsonl"))) + 1
        events_path.rename(directory/f"{name}-failed-{attempt:02}.jsonl")
    with events_path.open("wb") as raw:
        start = perf_counter()
        process = subprocess.run([*cmd, "-"], input=prompt.encode(), stdout=raw,
                                 stderr=subprocess.DEVNULL, timeout=180, check=False)
    elapsed = round(perf_counter()-start, 3)
    events = [json.loads(line) for line in (directory/f"{name}-events.jsonl").read_bytes().splitlines()]
    items = [e["item"] for e in events if e["type"] == "item.completed"]
    usage = next((e["usage"] for e in events if e["type"] == "turn.completed"), None)
    messages = [i["text"] for i in items if i["type"] == "agent_message"]
    calls = [e for e in events if e.get("item", {}).get("type", "").endswith(("_call", "execution"))
             and e["type"] == "item.completed"]
    if process.returncode not in (0, 1) or usage is None or not messages:
        raise RuntimeError(f"Failed isolated Codex run {directory.name}/{name}: {process.returncode}")
    response = messages[-1].strip()
    if response.startswith("```"):
        response = response.split("\n", 1)[1].rsplit("```", 1)[0].strip()
    result = json.loads(response)
    observations = result["observations"]
    if not isinstance(observations, list):
        raise ValueError(f"Invalid observations in {directory.name}/{name}")
    record = {"seconds": elapsed, "usage": usage, "tool_calls": len(calls), "observations": observations}
    write(directory/f"{name}.json", record)
    return record


def run_case(root, group, mode, repeat, source, resume):
    directory = root / "runs" / f"{group['id']}-E{mode}-r{repeat}"
    directory.mkdir(parents=True, exist_ok=resume)
    if resume and (directory/"audit.json").exists():
        return
    images, coords = packets(group, mode, source, directory)
    text = json.dumps({"imagenes": coords, "objetivos": group["targets"]}, ensure_ascii=False)
    prompt = PROMPT + text
    (directory/"prompt.txt").write_text(prompt, encoding="utf-8")
    raw_path = directory/"extract.json"
    raw = load(raw_path) if resume and raw_path.exists() else execute(prompt, images, directory, "extract")
    audit = prompt + "\nAuditoría independiente. Revisa esta propuesta frente al PNG, incluyendo omisiones y duplicados. Devuelve el JSON corregido completo. Propuesta:\n" + json.dumps(raw["observations"], ensure_ascii=False)
    (directory/"audit-prompt.txt").write_text(audit, encoding="utf-8")
    execute(audit, images, directory, "audit")
    print(directory.name, flush=True)


def score(reference, actual, *, pink_family=False):
    # Match spatially first; never use the labels being evaluated in the matching cost.
    pairs = []
    for i, want in enumerate(reference):
        x0, y0, x1, y1 = want["box"]
        for j, got in enumerate(actual):
            if got.get("target") != want["target"]:
                continue
            x, y = got.get("x"), got.get("y")
            if type(x) is not int or type(y) is not int:
                continue
            outside = max(0, x0-x, x-x1)**2 + max(0, y0-y, y-y1)**2
            center = ((x-(x0+x1)/2)**2 + (y-(y0+y1)/2)**2) / max(16, (x1-x0)**2 + (y1-y0)**2)
            if outside <= 64:
                pairs.append((outside+center, i, j))
    measured = Counter({key: 0 for key in ("detected", "unicode_correct", "color_correct", "joint_correct",
                                           "omitted", "extra", "duplicate", "wrong_unicode", "wrong_color", "indeterminate")})
    matched, used = set(), set()
    for _, i, j in sorted(pairs):
        if i in matched or j in used:
            continue
        matched.add(i)
        used.add(j)
        want, got = reference[i], actual[j]
        idx = got.get("indices") or []
        c = got.get("color")
        unicode_ok = sorted(set(idx)) == want["indices"]
        color_ok = c == want["color"] or (pink_family and c == "magenta_dark" and want["color"] == "pink")
        measured.update(["detected"])
        measured["unicode_correct"] += unicode_ok
        measured["color_correct"] += color_ok
        measured["joint_correct"] += unicode_ok and color_ok
        measured["wrong_unicode"] += bool(idx) and not unicode_ok
        measured["wrong_color"] += c is not None and not color_ok
        measured["indeterminate"] += not idx or c is None
    measured["omitted"] = len(reference)-len(matched)
    candidates = {j for _, i, j in pairs if i in matched}
    measured["duplicate"] = len(candidates-used)
    measured["extra"] = len(actual)-len(used)-measured["duplicate"]
    measured["joint_errors"] = len(reference)-measured["joint_correct"] + measured["duplicate"] + measured["extra"]
    return dict(measured)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--group", nargs="+")
    parser.add_argument("--images", type=Path, default=PREPARED / "prepared")
    parser.add_argument("--modes", type=int, nargs="+", default=list(MODES), choices=MODES)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--continue-missing", action="store_true", help="repeat failed stages in new sessions")
    parser.add_argument("--score", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    groups = load(root/"design.json")
    reference_path = root/"reference.json"
    if sha256(reference_path.read_bytes()).hexdigest() != FROZEN_REFERENCE:
        raise ValueError("The sealed benchmark reference has changed")
    if args.score:
        reference = load(reference_path)
        reference["D"] = reference["A"] + reference["B"]
        names = {g["id"] for g in groups if not args.group or g["id"] in args.group}
        results = []
        for directory in sorted((root/"runs").iterdir()):
            group, mode, repeat = directory.name.split("-")
            if group not in names or int(mode[1:]) not in args.modes:
                continue
            item = {"group": group, "mode": mode, "repeat": repeat, "reference": len(reference[group])}
            observations = {}
            for stage in ("extract", "audit"):
                row = load(directory/f"{stage}.json")
                observations[stage] = Counter(json.dumps(o, sort_keys=True) for o in row["observations"])
                item[stage] = {**{k: row[k] for k in ("usage", "seconds", "tool_calls")},
                               **score(reference[group], row["observations"]),
                               "joint_correct_pink_family": score(reference[group], row["observations"],
                                                                  pink_family=True)["joint_correct"]}
            item["audit_changes"] = {"removed_or_modified": (observations["extract"]-observations["audit"]).total(),
                                     "added_or_modified": (observations["audit"]-observations["extract"]).total()}
            results.append(item)
        write(root/"scores.json", results)
    else:
        selected = [g for g in groups if not args.group or g["id"] in args.group]
        manifest = load_manifest(PREPARED / "manifest.json")
        inputs = {g["page"]: (args.images / f"{g['page']:03}.png").resolve() for g in selected}
        for number, path in inputs.items():
            if sha256(path.read_bytes()).hexdigest() != manifest[number]["prepared_sha256"]:
                raise ValueError(f"Unexpected source PNG: {path}")
        with ThreadPoolExecutor(args.jobs) as pool:
            futures = [pool.submit(run_case, root, group, mode, repeat, inputs[group["page"]], args.continue_missing)
                       for group in selected for repeat in (1, 2) for mode in args.modes]
            for future in futures:
                future.result()


if __name__ == "__main__":
    main()
