"""Experimental successive visual extraction and blind cross-review for E1–E4."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
from time import perf_counter, sleep

import numpy as np
from PIL import Image

from tools.ayah_markers import PREPARED, load_manifest
from tools.color_palette import Palette
from tools.visual_optimization import MODEL, load, score, write


EFFORT = "high"
REFERENCE_SHA256 = "ea0edfe62583676ce3b10a3cdbc7ee06cdeeef8948f9bc73433e745cebe7cff9"
DESIGN_SHA256 = "4efee61509ae2f03cb24ef70ddcd8e3ad990e7a485eb05fe913fdeac4f313901"
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["observations", "zoom_targets"], "properties": {
    "zoom_targets": {"type": "array", "items": {"type": "string"}},
    "observations": {"type": "array", "items": {"type": "object", "additionalProperties": False,
        "required": ["target", "x", "y", "indices", "color"], "properties": {
            "target": {"type": "string"}, "x": {"type": "integer"}, "y": {"type": "integer"},
            "indices": {"type": "array", "items": {"type": "integer"}}, "color": {"type": ["string", "null"]}}}}}}
TASK = """Examina la unidad visual adjunta de MASTER-606. Identifica cada pieza visible de las palabras objetivo y asóciala a los índices Unicode indicados. Usa coordenadas x,y de píxel base 0 locales a unit.png. Python se encarga de llevarlas al PNG de página. Devuelve un punto de tinta dentro de cada pieza, sus índices y el ID cromático. Separa cuerpos, puntos, hamza y cada marca gráfica visible. Agrupa el par de puntos de qaf como una unidad para esta prueba. Un cuerpo conectado de un solo color se registra una sola vez con todos sus índices. Si cambia claramente de tinta, separa las regiones cromáticas. Un punto de letra apunta al índice de la letra. Conserva el orden Unicode indicado, incluso si difiere del orden gráfico. Omite restos de otras palabras y halos JPEG. Si la atribución es indeterminada, usa []; si el color es incierto, usa null.
Se incluye el resultado de la comprobación Python contra la paleta oficial por palabra; los conteos de color carecen de interpretación gráfica. Una comprobación Python adicional cotejará los puntos que propongas contra la paleta. Para pedir una ampliación de una palabra, devuelve su ID en zoom_targets. La herramienta entregará el recorte 3x y su origen dentro de la unidad. Si la imagen es legible, usa zoom_targets vacío. Trabaja únicamente con las imágenes y el texto adjuntos. Devuelve exclusivamente el objeto JSON estructurado.
"""


def invoke(directory, role, image, target_info, previous=None, zooms=()):
    work = directory / (role if not zooms else role+"-zoom")
    work.mkdir(exist_ok=True)
    record_path = work / "response.json"
    if record_path.is_file():
        return load(record_path)
    unit = work / "unit.png"
    shutil.copyfile(image, unit)
    write(work / "schema.json", SCHEMA)
    palette = Palette()
    details = []
    with Image.open(unit) as source:
        for item in target_info:
            box = item["rectangulo"]
            patch = source.crop(box)
            counts = palette.counts(palette.classify_rgb(np.asarray(patch)))
            item["palette_pixels"] = {key: counts[key] for key in palette.ids if counts[key]}
            if item["id"] in zooms:
                path = work/f"zoom-{item['id']}.png"
                patch.resize((patch.width*3, patch.height*3), Image.Resampling.NEAREST).save(path)
                details.append((path, item["id"], box))
    tools = "\nLos recuentos se calcularon sobre la imagen original. " + (
        "Después de la unidad se adjuntan ampliaciones a escala 3, con el origen indicado. Convierte el punto al espacio de la unidad: "
        + json.dumps([(i, b[:2]) for _, i, b in details]) + ". Devuelve zoom_targets vacío en esta pasada." if details else "")
    instruction = "\nRealiza tu propia lectura a partir de la imagen."
    if previous is not None:
        scope = "solo el objetivo indicado" if len(target_info) == 1 else "solo los objetivos indicados"
        instruction = f"\nResuelve {scope}. Compara estas dos lecturas independientes y regresa tu versión completa para ese objetivo. Los puntos de ambas propuestas ya están en coordenadas locales. " + json.dumps(previous, ensure_ascii=False)
    prompt = TASK + tools + instruction + "\n" + json.dumps(target_info, ensure_ascii=False)
    (work / "prompt.txt").write_text(prompt, encoding="utf-8")
    command = [shutil.which("codex.cmd") or "codex", "exec", "--ignore-user-config", "--ephemeral", "--skip-git-repo-check",
               "-s", "read-only", "--disable", "shell_tool", "-m", MODEL, "-c", f'model_reasoning_effort="{EFFORT}"',
               "-c", "mcp_servers={}", "--output-schema", str(work/"schema.json"), "--json", "-C", str(work), "--image", str(unit)]
    for path, _, _ in details:
        command.extend(("--image", str(path)))
    command.append("-")
    for retry in range(8):
        if retry:
            sleep(min(retry, 5))
        attempt = len(list(work.glob("attempt-*.jsonl"))) + 1
        output = work / f"attempt-{attempt:02}.jsonl"
        clock = perf_counter()
        with output.open("wb") as stream, (work / f"attempt-{attempt:02}.stderr").open("wb") as errors:
            try:
                process = subprocess.run(command, input=prompt.encode(), stdout=stream, stderr=errors, timeout=150)
                status = process.returncode
            except subprocess.TimeoutExpired:
                status = "timeout"
        runtime = round(perf_counter()-clock, 3)
        lines = output.read_bytes().splitlines()
        try:
            events = [json.loads(line) for line in lines]
        except ValueError:
            events = []
        completed = next((e["usage"] for e in events if e["type"] == "turn.completed"), None)
        trace = work / f"attempt-{attempt:02}-meta.json"
        write(trace, {"seconds": runtime, "exit": status, "usage": completed})
        items = [e["item"] for e in events if e["type"] == "item.completed"]
        answer = [e["text"] for e in items if e["type"] == "agent_message"]
        if not completed or not answer:
            continue
        calls = [e for e in items if e["type"].endswith(("_call", "execution"))]
        text = answer[-1].strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()
        try:
            proposal = json.loads(text)
            observations = proposal["observations"]
        except (ValueError, KeyError):
            continue
        ids = {x["id"] for x in target_info}
        requested = sorted(set(proposal["zoom_targets"]) & ids)
        data = {"observations": observations, "seconds": runtime, "usage": completed,
                "calls": len(calls), "palette_calls": len(target_info), "zooms": len(details),
                "thread_ids": [next(e["thread_id"] for e in events if e["type"] == "thread.started")]}
        if requested and not zooms:
            follow = invoke(directory, role, image, target_info, previous, requested)
            data.update(observations=follow["observations"], seconds=round(runtime+follow["seconds"], 3),
                        usage={k: v+follow["usage"].get(k, 0) for k,v in completed.items()},
                        calls=len(calls)+follow["calls"], palette_calls=len(target_info)+follow["palette_calls"],
                        zooms=follow["zooms"], thread_ids=data["thread_ids"]+follow["thread_ids"])
        write(record_path, data)
        return data
    raise RuntimeError(f"Eight attempts failed for {work}")


def normalize(observations, targets, top, rgb, palette):
    expected = {t["id"]: t for t in targets}
    checked, problems = [], Counter()
    for obs in observations:
        if obs["target"] not in expected:
            problems["unknown_target"] += 1
            continue
        x, y = obs["x"], obs["y"]
        x0, y0, x1, y1 = expected[obs["target"]]["rectangulo"]
        if not (x0 <= x < x1 and y0 <= y+top < y1 and 0 <= y < len(rgb)):
            problems["outside_target"] += 1
            continue
        idx = obs["indices"]
        if len(set(idx)) != len(idx) or any(not 0 <= i < len(expected[obs["target"]]["palabra"]) for i in idx):
            problems["invalid_indices"] += 1
            continue
        patch = rgb[max(0, y-3):y+4, max(0, x-3):x+4]
        problems["point_palette_checks"] += 1
        classes = palette.counts(palette.classify_rgb(patch))
        color = obs["color"]
        votes = sorted([(classes[k], k) for k in palette.ids], reverse=True)
        if color is None and votes[0][0] >= 4 and votes[0][0] >= 2*votes[1][0]:
            color = votes[0][1]
            problems["color_completed_by_palette"] += 1
        supported = color in palette.ids and classes[color] >= 1
        if not supported:
            problems["color_without_local_support"] += 1
        checked.append({**obs, "y": y+top, "indices": sorted(idx), "color": color, "palette_compatible": supported})
    return checked, dict(problems)


def consensus(extraction, audit):
    agree, used = [], set()
    for v in extraction:
        alternatives = [(j, w) for j, w in enumerate(audit) if j not in used
                        and all(w[k] == v[k] for k in ("target", "indices", "color"))
                        and (w["x"]-v["x"])**2+(w["y"]-v["y"])**2 <= 12**2 and v["indices"]
                        and (v["palette_compatible"] or w["palette_compatible"])]
        if alternatives:
            j, w = min(alternatives, key=lambda a: (a[1]["x"]-v["x"])**2+(a[1]["y"]-v["y"])**2)
            used.add(j)
            agree.append(v if v["palette_compatible"] else w)
    return agree


def remove_duplicate_points(observations):
    kept = []
    for item in observations:
        duplicate = any(all(item[k] == old[k] for k in ("target", "indices", "color"))
                        and (item["x"]-old["x"])**2+(item["y"]-old["y"])**2 <= 5**2 for old in kept)
        if not duplicate:
            kept.append(item)
    return kept


def units(root, sample, mode, source, *, prepare=False):
    edges = sample["edges"]
    if (len(edges)-1) % mode:
        raise ValueError("Unequal visual unit size")
    with Image.open(source) as image:
        for i in range(0, len(edges)-1, mode):
            top, bottom = edges[i], edges[i+mode]
            targets = [t for t in sample["targets"] if top <= t["rectangulo"][1] < bottom]
            if not targets:
                continue
            d = root/"runs"/f"{sample['id']}-E{mode}"/f"unit-{i//mode+1:02}"
            d.mkdir(parents=True, exist_ok=True)
            patch = image.crop((0, top, image.width, bottom))
            path = d/"original.png"
            if prepare:
                if path.exists():
                    with Image.open(path) as cached:
                        if cached.mode != patch.mode or cached.size != patch.size or cached.tobytes() != patch.tobytes():
                            raise ValueError(f"Unit differs from approved source: {path}")
                else:
                    patch.save(path)
            yield d, path, top, targets, patch


def phase(root, sample, mode, source, role):
    for d, path, top, targets, _ in units(root, sample, mode, source):
        info = [{**t, "rectangulo": [v-top if j%2 else v for j,v in enumerate(t["rectangulo"])]} for t in targets]
        invoke(d, role, path, info)
        print(f"{sample['id']}/E{mode}/{d.name}/{role}", flush=True)


def compare(root, sample, mode, source):
    palette = Palette()
    result = []
    for d, path, top, targets, patch in units(root, sample, mode, source):
        a, b = [load(d/role/"response.json") for role in ("extract", "audit")]
        pixels = np.asarray(patch)
        clock = perf_counter()
        va, err_a = normalize(a["observations"], targets, top, pixels, palette)
        vb, err_b = normalize(b["observations"], targets, top, pixels, palette)
        accepted = consensus(va, vb)
        initial = Counter(obs["target"] for obs in accepted)
        before = [Counter(obs["target"] for obs in phase["observations"]) for phase in (a, b)]
        seconds = perf_counter()-clock
        anchor = sample["reconcile_target"]
        other = [t["id"] for t in targets if t["id"] != anchor
                 and (initial[t["id"]] != before[0][t["id"]] or initial[t["id"]] != before[1][t["id"]]
                      or initial[t["id"]] == 0)]
        review, err_c = [], Counter()
        for stage, selected in (("reconcile", [anchor]), ("reconcile-disputed", other)):
            info = [{**t, "rectangulo": [v-top if j%2 else v for j,v in enumerate(t["rectangulo"])]}
                    for t in targets if t["id"] in selected]
            if not info:
                continue
            raw = [[obs for obs in row["observations"] if obs["target"] in selected] for row in (a, b)]
            c = invoke(d, stage, path, info, raw)
            review.append(c)
            clock = perf_counter()
            corrected, problems = normalize(c["observations"], [t for t in targets if t["id"] in selected], top, pixels, palette)
            err_c.update(problems)
            kept = consensus(corrected, va+vb)
            accepted.extend(kept)
            seconds += perf_counter()-clock
        accepted = remove_duplicate_points(accepted)
        result.append({"unit": d.name, "origin_y": top, "pixels": patch.width*patch.height, "targets": [t["id"] for t in targets],
                       "extract": a, "audit": b, "reconcile": review, "mechanical_seconds": seconds,
                       "extract_checked": va, "audit_checked": vb, "accepted": accepted,
                       "checks": {"extract": err_a, "audit": err_b, "reconcile": err_c}})
    write(root/"runs"/f"{sample['id']}-E{mode}"/"comparison.json", result)
    print(f"{sample['id']}/E{mode}/comparison", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("phase", choices=("read", "compare", "score"))
    p.add_argument("--sample", nargs="+")
    p.add_argument("--roles", nargs="+", default=["extract", "audit"], choices=("extract", "audit"))
    p.add_argument("--modes", type=int, nargs="+", default=[1, 2, 3, 4], choices=range(1, 5))
    p.add_argument("--jobs", type=int, default=3)
    args = p.parse_args()
    root = args.root.resolve()
    if sha256((root/"reference.json").read_bytes()).hexdigest() != REFERENCE_SHA256:
        raise ValueError("The sealed reference has changed")
    if sha256((root/"design.json").read_bytes()).hexdigest() != DESIGN_SHA256:
        raise ValueError("The sealed design has changed")
    samples = [s for s in load(root/"design.json") if not args.sample or s["id"] in args.sample]
    manifest = load_manifest(PREPARED/"manifest.json")
    sources = {s["page"]: PREPARED/"prepared"/f"{s['page']:03}.png" for s in samples}
    for number, path in sources.items():
        if sha256(path.read_bytes()).hexdigest() != manifest[number]["prepared_sha256"]:
            raise ValueError(f"Wrong approved PNG: {path}")
    plan = [(s, m, sources[s["page"]]) for m in args.modes for s in samples]
    if args.phase == "score":
        reference = load(root/"reference.json")
        scores = []
        for sample, mode, _ in plan:
            rows = load(root/"runs"/f"{sample['id']}-E{mode}"/"comparison.json")
            truth = reference[sample["id"]]
            meas = {r: score(truth, [a for row in rows for a in row[r]])
                    for r in ("extract_checked", "audit_checked", "accepted")}
            sensitivity = {r: score(truth, [a for row in rows for a in row[r]], pink_family=True)["joint_correct"]
                           for r in meas}
            scores.append({"sample": sample["id"], "mode": mode, "expected":len(truth), "units": len(rows),
                           "measurements": meas, "pink_family_joint_correct": sensitivity, "runs": rows})
        write(root/"scores.json", scores)
        return
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        if args.phase == "read":
            for sample, mode, source in plan:
                for _ in units(root, sample, mode, source, prepare=True):
                    pass
            futures = [pool.submit(phase, root, s, m, source, r) for s,m,source in plan for r in args.roles]
        else:
            futures = [pool.submit(compare, root, s, m, source) for s,m,source in plan]
        for f in futures:
            f.result()


if __name__ == "__main__":
    main()
