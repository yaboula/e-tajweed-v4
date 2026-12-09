"""Sonda R01: mide hasta dónde llega el mapa de correspondencias legado."""
import argparse
from collections import Counter
from functools import cache
import hashlib
import json
from pathlib import Path
import re
import sys
import time

import uharfbuzz as hb

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from renderer.fatiha import Shaper


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pages", type=Path, required=True)
    parser.add_argument("--font", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    font_hash = hashlib.sha256(args.font.read_bytes()).hexdigest()
    profile = json.loads((ROOT / "typography/profile.json").read_bytes())
    if font_hash != profile["sha256"]:
        raise ValueError("La fuente difiere del perfil de la sonda")
    shaper = Shaper(args.font, profile["opentype_features"])
    pages = sorted(args.pages.glob("[0-9][0-9][0-9].json"))
    if [path.stem for path in pages] != [f"{number:03d}" for number in range(1, 605)]:
        raise ValueError("Se requieren las 604 páginas de et-v4-page-text/2")

    @cache
    def direct_shape(text):
        buffer = hb.Buffer()
        buffer.add_codepoints(list(map(ord, text)))
        buffer.cluster_level = hb.BufferClusterLevel.CHARACTERS
        buffer.direction = "rtl"
        buffer.script = "arab"
        hb.shape(shaper.font, buffer, shaper.features)
        return tuple((glyph.codepoint, glyph.cluster) for glyph in buffer.glyph_infos)

    start_time = time.perf_counter()
    totals = Counter()
    direct_counts = Counter()
    glyph_ids = set()
    failures = Counter()
    visited_signs = Counter()
    pilots = {}
    pages_digest = hashlib.sha256()
    for path in pages:
        payload = path.read_bytes()
        pages_digest.update(path.name.encode("ascii") + b"\0" + hashlib.sha256(payload).digest())
        page = json.loads(payload)
        if page["schema_version"] != "et-v4-page-text/2":
            raise ValueError(f"Esquema inesperado en {path.name}")
        count = Counter()
        for fragment in page["fragments"]:
            count["fragments"] += 1
            offset, end = fragment["span_unicode"]
            visible = list(fragment["text"])
            if len(visible) != end - offset:
                raise ValueError(f"Intervalo de texto inválido en {path.name}")
            for sign in fragment["encoded_signs"]:
                first, past = sign["span_unicode"]
                if not offset <= first < past <= end:
                    raise ValueError(f"Intervalo de signo inválido en {path.name}")
                visited_signs[sign["kind"]] += 1
                visible[first - offset:past - offset] = " " * (past - first)
            for word in re.finditer(r"\S+", "".join(visible)):
                count["diagnostic_units"] += 1
                token = word.group()
                shaped = direct_shape(token)
                glyph_ids.update(glyph_id for glyph_id, _ in shaped)
                clusters = Counter(cluster for _, cluster in shaped)
                missing = len(token) - len(clusters)
                repeated = len(shaped) - len(clusters)
                direct_counts["output_glyphs"] += len(shaped)
                direct_counts["missing_cluster_values"] += missing
                direct_counts["repeated_cluster_values"] += repeated
                direct_counts["units_with_missing_cluster_values"] += int(missing > 0)
                direct_counts["units_with_repeated_cluster_values"] += int(repeated > 0)
                direct_counts["notdef"] += sum(glyph_id == 0 for glyph_id, _ in shaped)
                try:
                    shaper.shape(token, offset + word.start())
                except ValueError as error:
                    count["failed_units"] += 1
                    message = str(error)
                    if message.startswith("Glifo ausente"):
                        reason = ".notdef"
                    elif message.startswith("Cobertura"):
                        reason = "coverage"
                    elif message.startswith("Correspondencia tipográfica sin resolver"):
                        reason = message.rsplit(", ", 1)[-1]
                    else:
                        raise
                    failures[reason] += 1
                else:
                    count["mapped_units"] += 1
        if count["failed_units"]:
            totals["pages_with_failures"] += 1
        totals.update(count)
        if path.stem in {"004", "005", "006"}:
            pilots[path.stem] = dict(count)
    data = {
        "pages": len(pages),
        "pages_fingerprint": pages_digest.hexdigest(),
        "font_sha256": font_hash,
        "harfbuzz": hb.version_string(),
        "uharfbuzz": hb.__version__,
        "python": sys.version.split()[0],
        "excluded_encoded_signs": dict(visited_signs),
        "counts": dict(totals),
        "direct_shaping": {
            **direct_counts,
            "unique_diagnostic_sequences": direct_shape.cache_info().currsize,
            "unique_glyph_ids": len(glyph_ids),
        },
        "pilot_pages": pilots,
        "first_failure_by_unit": dict(failures.most_common()),
        "seconds_local_diagnostic": round(time.perf_counter() - start_time, 3),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
