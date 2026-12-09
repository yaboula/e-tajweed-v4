# Page 005 — comparative rendering adapter

Experimental companion to `renderer/fatiha.py`, left unchanged. This directory only adds page-specific exact glyph substitutions, a small HarfBuzz C binding fallback, and an adapter using the existing `Shaper`, `word_paths` and `marker_svg`. The private checkpoint contains both candidates, original E4 crops, manually estimated layout, reconstructions, comparisons and audit evidence; see [mission report](../../docs/principal-agent-02-page-005.md).

With the repository's dependencies and CairoSVG, from the repository root:

```sh
python experiments/principal-agent-02-page-005/render005.py /private/candidate.json /private/output --font /private/E-Tajweed-Warsh-Naskh-0.005.ttf --layout /private/layout005.json --originals /private/originals
```

Add `--editorial` for the reviewed projection (monochrome markers, nine approximate frames around marks). The adapter deliberately does not split base-letter outlines or alter the font. The renderer's original pause glyph and the extra points of 35:102 are documented projection limitations. The data are a draft and require independent audit. The fallback library is solely for this constrained environment; the pinned repository runtime remains preferred.
