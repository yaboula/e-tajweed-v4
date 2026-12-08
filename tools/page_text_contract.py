"""Read-only consumption rules for edition-specific text by page."""


def correspondence_spans(fragment: dict, original_ayah: str) -> tuple[tuple[int, int], ...]:
    """Return original Unicode spans eligible for textual correspondence."""
    start, end = fragment["span_unicode"]
    if not 0 <= start < end <= len(original_ayah) or fragment["text"] != original_ayah[start:end]:
        raise ValueError(f"Fragment {fragment['id']} differs from its unnormalized source interval")

    terminals = [sign for sign in fragment["encoded_signs"] if sign["kind"] == "encoded_verse_end"]
    has_marker = fragment["numbered_marker"] is not None
    if has_marker != (fragment["kind"] in {"complete", "final"}) or len(terminals) != int(has_marker):
        raise ValueError(f"Invalid terminal designation in fragment {fragment['id']}")
    if not has_marker:
        if end == len(original_ayah):
            raise ValueError(f"Initial fragment {fragment['id']} includes the end of the ayah")
        return ((start, end),)

    # This relationship validates the preserved historical encoding. The displayed
    # ordinal is read from the ayah field by printed_ayah_number.
    final_char = original_ayah[-1]
    terminal = terminals[0]
    if (end != len(original_ayah) or terminal["span_unicode"] != [end - 1, end]
            or terminal["codepoint"] != f"U+{ord(final_char):04X}"
            or ord(final_char) != 0xFBFF + fragment["ayah"]):
        raise ValueError(f"Invalid legacy terminal in fragment {fragment['id']}")
    return ((start, end - 1),) if start < end - 1 else ()


def printed_ayah_number(fragment: dict) -> int | None:
    """Return the numeric label for a numbered ornament, if present."""
    return fragment["ayah"] if fragment["numbered_marker"] is not None else None
