"""Check the actual marker, banner and basmala pixels of each version 2 page."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json

import cv2 as cv

from tools.ayah_marker_numbers import CALIBRATION, DigitTemplates, crop, read_number_source, recognize
from tools.ayah_markers import ACCEPT_WITH_CONTOUR, EXEMPLARS, TemplateBank, native_box, read_gray
from tools.page_opening_basmalas import check_basmala_pixels, template_from_pixels, template_page


MAX_EDGE_DIFFERENCE = 5


def check_marker_pixels(gray, reference, want, bank, digits, opening):
    x, y, right, bottom = reference["box_prepared"]
    if not (0 <= x < right <= gray.shape[1] and 0 <= y < bottom <= gray.shape[0]
            and 30 <= right - x <= 70 and 40 <= bottom - y <= 90):
        raise ValueError(f"{reference['id']}: marker box outside supported raster geometry")
    box = (x, y, right, bottom)
    styles = ("gold",) if opening else ("outline", "solid", "lower_filled")
    observed = bank.fit(gray, box, styles)
    difference = max(abs(a - b) for a, b in zip(box, observed.box, strict=True))
    if observed.score < ACCEPT_WITH_CONTOUR or difference > MAX_EDGE_DIFFERENCE:
        raise ValueError(f"{reference['id']}: raster does not support marker box "
                         f"(score {observed.score:.5f}, edge difference {difference}px)")
    reading = recognize(crop(gray, box), digits, ornament_supported=True)
    status = "empty" if want is None else "numbered"
    if (reading["status"], reading["visual_number"]) != (status, want):
        raise ValueError(f"{reference['id']}: raster gives {reading['status']} {reading['visual_number']}, "
                         f"expected {status} {want}")


class PagePixels:
    def __init__(self, images, manifest, calibration_detections, calibration_sha256):
        self.images = images
        self.manifest = manifest
        calibration_bytes = CALIBRATION.read_bytes()
        if sha256(calibration_bytes).hexdigest() != calibration_sha256:
            raise ValueError("The digit calibration disagrees with the approved recognition")
        self.digits = DigitTemplates.from_pages(json.loads(calibration_bytes), images,
                                               calibration_detections, manifest)
        reference_images = {page: read_gray(images, manifest[page]) for page, _ in EXEMPLARS.values()}
        self.bank = TemplateBank({
            style: reference_images[page][y:bottom, x:right]
            for style, (page, (x, y, right, bottom)) in EXEMPLARS.items()
        })
        self.basmala_templates = {
            exemplar: template_from_pixels(
                reference_images[exemplar] if exemplar in reference_images
                else read_gray(images, manifest[exemplar]), exemplar)
            for exemplar in (1, 106)
        }

    def check_page(self, page):
        n = page["page"]
        entry = self.manifest[n]
        gray, bands = read_number_source(self.images, entry)
        editorial = page["editorial"]
        if bands != [tuple(band["band_prepared_y"]) for band in editorial["sura_headers"]]:
            raise ValueError(f"{n}: header bands disagree with the PNG")
        numbered = [(f["numbered_marker"], f["ayah"]) for f in page["fragments"] if f["numbered_marker"]]
        empty = editorial["empty_ornaments"]
        for reference, want in numbered + [(ref, None) for ref in empty]:
            if reference["box_native"] != list(native_box(reference["box_prepared"], entry["crop_box"])):
                raise ValueError(f"{reference['id']}: incorrect translation to native coordinates")
            check_marker_pixels(gray, reference, want, self.bank, self.digits, entry["layout"] == "opening")
        for basmala in editorial["opening_basmalas"]:
            check_basmala_pixels(gray, basmala, self.basmala_templates[template_page(n)])
        return {"numbered_markers": len(numbered), "empty_ornaments": len(empty),
                "sura_headers": len(bands), "opening_basmalas": len(editorial["opening_basmalas"])}

    def check_collection(self, pages, jobs):
        totals = Counter()
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            for result in pool.map(self.check_page, pages):
                totals.update(result)
        return dict(totals)
