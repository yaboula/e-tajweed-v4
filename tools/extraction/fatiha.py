"""Cotejar y proyectar el primer piloto QRD en el entorno local."""

import base64
from collections import defaultdict
import hashlib
import io
import json
from pathlib import Path
import re

from jsonschema import Draft202012Validator, ValidationError
import numpy as np
from PIL import Image
import pymupdf

from renderer.fatiha import render_page
from tools.verify_workspace import verify_file


ROOT = Path(__file__).resolve().parents[2]
QURAN_PAGE = 1
PDF_PAGE = 3


def load_json(path):
    return json.loads((ROOT / path).read_bytes())


def digest(path):
    with (ROOT / path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def native_image(page, pdf_path):
    if (page["page"], page["pdf_page"]) != (QURAN_PAGE, PDF_PAGE):
        raise ValueError("La paginación cotejada del piloto es coránica 1 y física 3")
    metadata = page["image"]
    with pymupdf.open(pdf_path) as document:
        images = document[PDF_PAGE - 1].get_images(full=True)
        if len(images) != 1 or images[0][0] != metadata["xref"]:
            raise ValueError("La referencia nativa de la página física no coincide")
        raw = document.extract_image(metadata["xref"])["image"]
    if hashlib.sha256(raw).hexdigest() != metadata["sha256"]:
        raise ValueError("La huella del JPEG nativo no coincide")
    with Image.open(io.BytesIO(raw)) as embedded:
        image = embedded.convert("RGB")
    if list(image.size) != metadata["size"]:
        raise ValueError("El tamaño del JPEG nativo no coincide")
    return image


def check_region(box, image_size):
    x0, y0, x1, y1 = box
    width, height = image_size
    if not (0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height):
        raise ValueError(f"Región fuera de la imagen nativa: {box}")


def check_observations(page, rows, palette):
    expected = [{"ayah": ayah, "span": [0, len(row["aya_text"])]} for ayah, row in rows.items()]
    if not expected or page["fragments"] != expected:
        raise ValueError("Los fragmentos deben cubrir las aleyas exactas de la página")

    observations = {}
    markers = {}
    claims = defaultdict(list)
    for observation in page["observations"]:
        oid = observation["id"]
        refs = observation["refs"]
        color, color_state, presence = (observation[k] for k in ("color", "color_state", "presence"))
        if oid in observations:
            raise ValueError(f"ID de observación duplicado: {oid}")
        observations[oid] = observation
        if (observation["role"] == "text") != bool(refs):
            raise ValueError(f"Referencias textuales inválidas: {oid}")
        if (color is not None) != (color_state == "assigned") or (
            color is not None and (color not in palette or presence != "present")
        ):
            raise ValueError(f"Estado cromático incompatible: {oid}")
        if presence in {"present", "no_trace"} and not observation["regions"]:
            raise ValueError(f"Falta la región de evidencia: {oid}")
        if presence == "no_trace" and color_state != "not_applicable":
            raise ValueError(f"La ausencia observada requiere color no aplicable: {oid}")
        for box in observation["regions"]:
            check_region(box, page["image"]["size"])

        for ref in refs:
            ayah, (start, end) = ref["ayah"], ref["span"]
            if ayah not in rows or not 0 <= start < end <= len(rows[ayah]["aya_text"]):
                raise ValueError(f"Intervalo fuera del corpus de la página: {oid}")
            text = rows[ayah]["aya_text"]
            if any(char.isspace() for char in text[start:end]):
                raise ValueError(f"La observación reclama un espacio como tinta: {oid}")
            if observation["part"] == "ayah_marker":
                if ayah in markers or not (
                    len(refs) == 1 and start == len(text) - 1 and
                    ord(text[start]) == 0xFC00 + rows[ayah]["aya_no"] - 1 and
                    presence == "present" and color is None
                ):
                    raise ValueError(f"Marcador editorial inválido: {oid}")
                markers[ayah] = observation
            elif end == len(text):
                raise ValueError(f"El último carácter de la aleya es un marcador: {oid}")
            for index in range(start, end):
                claims[ayah, index].append(observation)

    if markers.keys() != rows.keys():
        raise ValueError("Cada aleya requiere su marcador editorial")
    eligible = {(ayah, index) for ayah, row in rows.items()
                for index, char in enumerate(row["aya_text"]) if not char.isspace()}
    if claims.keys() != eligible:
        raise ValueError(f"Cobertura textual incompleta: {sorted(eligible - claims.keys())}")
    return observations, claims, markers


def check_layout(page, rows, observations, markers, palette):
    layout = page["layout"]
    x, y, width, height = layout["view_box"]
    check_region((x, y, x + width, y + height), page["image"]["size"])
    basmala = layout["basmala"]
    editorial = observations.get(basmala["observation"])
    if not editorial or editorial["role"] != "editorial" or editorial["part"] != "basmala":
        raise ValueError("Falta la observación editorial de la basmala")
    check_reading_order([w["x"] for w in basmala["words"]], x, x + width)
    for word in basmala["words"]:
        cursor = 0
        for run in word["runs"]:
            start, end = run["span"]
            if start != cursor or not start < end <= len(word["text"]) or run["color"] not in palette:
                raise ValueError("Componente editorial de la basmala inválido")
            check_region(run["region"], page["image"]["size"])
            cursor = end
        if cursor != len(word["text"]):
            raise ValueError("Palabra editorial sin cobertura de componentes")

    lines = layout["lines"]
    if [line["number"] for line in lines] != list(range(2, 8)):
        raise ValueError("La imagen observada contiene seis líneas de aleyas tras la basmala")
    positions = [basmala["baseline"], *(line["baseline"] for line in lines)]
    if not y < positions[0] or not positions[-1] < y + height or not all(
        a < b for a, b in zip(positions, positions[1:])
    ):
        raise ValueError("Las líneas no siguen el orden vertical de la imagen")
    actual = []
    for line in lines:
        intervals = []
        for item in line["items"]:
            if "marker" in item:
                ayah = item["marker"]
                region = markers[ayah]["regions"][0]
                intervals.append([region[0], region[2]])
                actual.append((ayah, None))
            else:
                actual.append((item["ayah"], tuple(item["span"])))
                intervals.append(item["x"])
        check_reading_order(intervals, x, x + width)
    expected = []
    for ayah, row in rows.items():
        expected.extend((ayah, word.span()) for word in re.finditer(r"\S+", row["aya_text"][:-1]))
        expected.append((ayah, None))
    if actual != expected:
        raise ValueError("Las líneas pierden, repiten o reordenan palabras o marcadores del corpus")


def check_reading_order(intervals, left, right):
    for start, end in intervals:
        if not left <= start < end <= right:
            raise ValueError(f"Intervalo fuera del orden de lectura RTL: {start}, {end}")
        right = start


def ink_samples(image, observations, palette):
    """Medir candidatos dentro de las cajas anotadas, conservando su clase original."""
    pixels = np.asarray(image).astype(np.int32)
    keys, values = zip(*palette.items())
    centers = np.array([list(bytes.fromhex(value.removeprefix("#"))) for value in values])
    samples = {}
    for observation in observations.values():
        expected = observation["color"]
        if expected is None:
            continue
        regions = []
        for x0, y0, x1, y1 in observation["regions"]:
            region = pixels[y0:y1, x0:x1].reshape(-1, 3)
            darker = region[(region.min(axis=1) < 190) & (region.max(axis=1) < 245)]
            distances = ((darker[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
            selected = darker[distances.argmin(axis=1) == keys.index(expected)]
            regions.append({"region": [x0, y0, x1, y1], "pixels": len(selected),
                            "median_rgb": np.median(selected, axis=0).astype(int).tolist()
                            if len(selected) else None})
        samples[observation["id"]] = {"class": expected, "regions": regions}
    return samples


def main():
    dataset_path = "dataset/pages/001.json"
    palette_path = ".local/continuidad/paquete/qrd_catalogs_draft/palette.json"
    checkpoint_path = ".local/continuidad/paquete/qrd_structure_01/pages/001.json"
    page = load_json(dataset_path)
    Draft202012Validator(load_json("schemas/qrd-page-pilot.schema.json")).validate(page)
    sources = {i["path"]: i for i in load_json("sources/manifest.json")["inputs"]}
    corpus = sources["warshData_v2-1.json"]
    pdf = sources["tajwid-warsh.pdf"]
    font = load_json("typography/profile.json")
    for entry in (corpus, pdf, font):
        verify_file(entry)
    expected_source = {
        "corpus_sha256": corpus["sha256"], "pdf_sha256": pdf["sha256"],
        "palette_sha256": digest(palette_path), "checkpoint_sha256": digest(checkpoint_path)
    }
    if page["source"] != expected_source:
        raise ValueError("La procedencia registrada no coincide con los maestros y catálogos")
    if font["opentype_features"].get("cv62") != 1:
        raise ValueError("El perfil del piloto debe activar cv62=1")

    image = native_image(page, ROOT / pdf["path"])
    rows = {r["id"]: r for r in load_json(corpus["path"]) if r["page"] == str(QURAN_PAGE)}
    palette = load_json(palette_path)["colors"]
    observations, claims, markers = check_observations(page, rows, palette)
    check_layout(page, rows, observations, markers, palette)
    svg, words = render_page(page, rows, claims, markers, palette, ROOT / font["path"],
                             font["opentype_features"])
    visual_samples = ink_samples(image, observations, palette)

    x, y, width, height = page["layout"]["view_box"]
    cropped = io.BytesIO()
    image.crop((x, y, x + width, y + height)).save(cropped, format="PNG")
    png = cropped.getvalue()
    ayat = {ayah: row["aya_text"] for ayah, row in rows.items()}
    data = {"words": words, "ayat": ayat, "viewBox": page["layout"]["view_box"],
            "palette": palette, "samples": visual_samples}
    template = (ROOT / "renderer/fatiha-preview.html").read_text(encoding="utf-8")
    html = (template.replace("%%SVG%%", svg)
            .replace("%%REFERENCE%%", base64.b64encode(png).decode("ascii"))
            .replace("%%DATA%%", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")))

    out = ROOT / "generated/fatiha"
    out.mkdir(parents=True, exist_ok=True)
    svg_file = '<?xml version="1.0" encoding="UTF-8"?>\n' + svg + "\n"
    (out / "page-001.svg").write_bytes(svg_file.encode("utf-8"))
    (out / "reference-001.png").write_bytes(png)
    report = {
        "state": "candidate",
        "independent_review": "pending",
        "page": QURAN_PAGE,
        "pdf_page": PDF_PAGE,
        "dataset_sha256": digest(dataset_path),
        "svg_sha256": digest("generated/fatiha/page-001.svg"),
        "native_image": page["image"],
        "font_sha256": font["sha256"],
        "features": font["opentype_features"],
        "canonical": {"ayat": len(rows), "words": len(words), "codepoints": sum(map(len, ayat.values()))},
        "observations": len(observations),
        "numbered_lines": len(page["layout"]["lines"]),
        "markers": [row["aya_no"] for row in rows.values()],
        "target_word": words["a05-w02"],
        "suppressed_in_view": {wid: word["suppressed"] for wid, word in words.items() if word["suppressed"]},
        "ink_samples": visual_samples,
        "limitations": [
            "Las regiones candidatas pueden incluir tinta vecina. Las medidas son apoyo para la revisión.",
            "Los anclajes visuales conservan los cortes de línea. La geometría tipográfica y el ornamento son de la vista experimental.",
            "La basmala es una transcripción editorial de presentación independiente del corpus numerado."
        ],
    }
    (ROOT / "audits/001.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                        encoding="utf-8", newline="\n")
    (out / "index.html").write_bytes(html.encode("utf-8"))
    print(f"Piloto candidato: {len(rows)} aleyas, {len(words)} palabras, {len(observations)} observaciones")
    print(out / "index.html")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, ValidationError) as error:
        raise SystemExit(f"Piloto Al-Fātiḥah: {error}")
