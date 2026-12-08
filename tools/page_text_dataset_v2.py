"""Generate or verify the version 2 textual pages of the approved MASTER-606."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import cv2 as cv
from jsonschema import Draft202012Validator

from tools import page_text_dataset as v1
from tools.ayah_marker_numbers import DETECTIONS_PATH, DETECTIONS_SHA256, load_detections
from tools.ayah_markers import PREPARED, ROOT
from tools.page_opening_basmalas import AUDIT_COMMIT, AUDIT_SHA256, load_basmalas
from tools.page_text_contract import correspondence_spans, printed_ayah_number
from tools.page_text_pixels import PagePixels


SCHEMA_PATH = ROOT / "schemas/et-v4-page-text-v2.schema.json"
SCHEMA_VERSION = "et-v4-page-text/2"
MISSION = "ET-V4 — INPUT-DATA-INTEGRITY-RESOLUTION-01"
DEFAULT_DATASET = ROOT / "generated/input-data-integrity-resolution-01/dataset"
CONTRACT_PATH = ROOT / "docs/page-text-consumption-v2.md"
CONTRACT_NAME = "consumption-contract.md"
BASELINE_COMMIT = "4c981c3b6a9c95185bcc3a57e35a145c7c4d7610"
BASELINE_MANIFEST_SHA256 = "8738963295b3c693fe6531622b214390d2194fe9d41a845318e5204774dc929c"
TEXT_POLICY = {
    "normalization": "prohibited",
    "coordinates": "zero-based half-open Unicode code point intervals in original aya_text",
    "legacy_terminal": "preserve_in_source_exclude_from_textual_color_correspondence",
    "printed_ordinal": "ayah",
}


def make_pages(sources, basmalas):
    for page in v1.make_pages(sources):
        page["schema_version"] = SCHEMA_VERSION
        page["editorial"]["opening_basmalas"] = basmalas.get(page["page"], [])
        yield page


def verify_pages(root, sources, images, schema, basmalas, pixels, jobs):
    def validate_page(page, _entry):
        number = page["page"]
        if page["editorial"]["opening_basmalas"] != basmalas.get(number, []):
            raise ValueError(f"Page {number}: basmala records differ from the audited regions")
        for fragment in page["fragments"]:
            text = sources.corpus[fragment["id"]]["aya_text"]
            correspondence_spans(fragment, text)
            if printed_ayah_number(fragment) != (fragment["ayah"] if fragment["kind"] != "initial" else None):
                raise ValueError(f"Page {number}: incorrect ordinal for fragment {fragment['id']}")

    metadata = v1.verify_pages(root, sources, images, schema, validate_page=validate_page)
    metadata["pagination.json"]["schema_version"] = SCHEMA_VERSION
    pages = [v1.read_json(root / v1.page_path(number)) for number in v1.PAGE_NUMBERS]
    measured = pixels.check_collection(pages, jobs)
    if measured != {"numbered_markers": 6214, "empty_ornaments": 12, "sura_headers": 114, "opening_basmalas": 113}:
        raise ValueError(f"Incorrect raster coverage: {measured}")
    metadata["validation.json"].update(
        format_version=2, opening_basmalas=113,
        cross_page_basmalas=sum(record["header_page"] != n for n, items in basmalas.items() for record in items),
        text_policy=TEXT_POLICY, verified_raster_references=measured,
        pending_graphical_identification={"empty_ornaments": 12, "rub_al_hizb_sign": 435, "sajdah_sign": 14},
    )
    return metadata


def integrity_manifest(root, metadata):
    manifest = v1.integrity_manifest(root, metadata)
    manifest.update(
        format_version=2, mission=MISSION, schema_version=SCHEMA_VERSION,
        previous_release={"commit": BASELINE_COMMIT, "manifest_sha256": BASELINE_MANIFEST_SHA256},
        independent_audit={"commit": AUDIT_COMMIT, "evidence_zip_sha256": AUDIT_SHA256},
        text_policy=TEXT_POLICY,
    )
    manifest["source_digests"] = {**v1.SOURCE_DIGESTS, "detections_sha256": DETECTIONS_SHA256}
    contract = root / CONTRACT_NAME
    manifest["files"].insert(0, {"file": CONTRACT_NAME, "bytes": contract.stat().st_size,
                                "sha256": v1.file_hash(contract)})
    return manifest


def generate(root, sources, images, schema, basmalas, pixels, jobs):
    root.parent.mkdir(parents=True, exist_ok=True)
    if root.exists():
        raise ValueError(f"Output already exists: {root}. Use verify or a fresh destination.")
    with TemporaryDirectory(prefix=".page-text-v2-", dir=root.parent) as temp:
        stage = Path(temp) / "dataset"
        (stage / "pages").mkdir(parents=True)
        for page in make_pages(sources, basmalas):
            (stage / v1.page_path(page["page"])).write_bytes(v1.json_bytes(page))
        metadata = verify_pages(stage, sources, images, schema, basmalas, pixels, jobs)
        for name, value in metadata.items():
            (stage / name).write_bytes(v1.json_bytes(value))
        (stage / CONTRACT_NAME).write_bytes(read_contract())
        (stage / "manifest.json").write_bytes(v1.json_bytes(integrity_manifest(stage, metadata)))
        stage.rename(root)
    return metadata["validation.json"]


def read_contract():
    # Keep identical UTF-8/LF output in both LF and CRLF Git worktrees.
    return CONTRACT_PATH.read_text(encoding="utf-8").encode("utf-8")


def verify(root, sources, images, schema, basmalas, pixels, jobs):
    metadata = verify_pages(root, sources, images, schema, basmalas, pixels, jobs)
    for name, value in metadata.items():
        if (root / name).read_bytes() != v1.json_bytes(value):
            raise ValueError(f"{name} disagrees with the verified page files")
    if (root / CONTRACT_NAME).read_bytes() != read_contract():
        raise ValueError("The bundled consumption contract differs from this release")
    manifest = integrity_manifest(root, metadata)
    if (root / "manifest.json").read_bytes() != v1.json_bytes(manifest):
        raise ValueError("The integrity manifest disagrees with the files or sources")
    allowed = {item["file"] for item in manifest["files"]} | {"manifest.json"}
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    if allowed != actual:
        raise ValueError("Unexpected or missing dataset files")
    return metadata["validation.json"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("generate", "verify"))
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--images", type=Path, default=PREPARED / "prepared")
    parser.add_argument("--manifest", type=Path, default=PREPARED / "manifest.json")
    parser.add_argument("--corpus", type=Path, default=ROOT / "warshData_v2-1.json")
    parser.add_argument("--recognition", type=Path, default=v1.NUMBER_PATH / "recognition.json")
    parser.add_argument("--audit", type=Path, default=v1.NUMBER_PATH / "audit.json")
    parser.add_argument("--boundaries", type=Path, default=v1.CONTINUATION_PATH / "boundary-inventory.json")
    parser.add_argument("--continuations", type=Path, default=v1.CONTINUATION_PATH / "continuations.json")
    parser.add_argument("--detections", type=Path, default=DETECTIONS_PATH)
    parser.add_argument("--audit-evidence", type=Path, default=ROOT / ".local/continuidad/evidencias-auditoria.zip")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    cv.setNumThreads(1)
    start = perf_counter()
    sources = v1.load_sources(args)
    basmalas = load_basmalas(args.audit_evidence, sources)
    calibration_digest = v1.read_json(args.recognition)["calibration_sha256"]
    pixels = PagePixels(args.images, sources.manifest, load_detections(args.detections, sources.manifest),
                        calibration_digest)
    schema = v1.read_json(SCHEMA_PATH)
    Draft202012Validator.check_schema(schema)
    operation = generate if args.command == "generate" else verify
    result = operation(args.dataset, sources, args.images, schema, basmalas, pixels, args.jobs)
    print(f"{result['page_files']} pages, {result['fragment_records']} fragments, "
          f"{result['opening_basmalas']} basmalas, {result['verified_raster_references']} verified in "
          f"{perf_counter() - start:.3f} seconds")


if __name__ == "__main__":
    main()
