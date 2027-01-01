# Known Issues and Notes

Issues observed during test runs, plus PDF rendering techniques that were
evaluated but not yet implemented. Add handling if a use case comes up.

---

## Pipeline bugs

### book-docx-to-html

**Inline image filename leaks into following paragraph text**
Observed when a DOCX image appears inline within a text run (floating or
in-line character-anchored). Mammoth extracts the image as a block `<img>`
but the image reference text (e.g. `hederislogo_green_2x.png`) can end up
prepended to the next paragraph. Likely a Mammoth limitation with
character-anchored images rather than paragraph-anchored ones. Workaround:
embed images as paragraph-level (not inline) objects in Word before converting.

**Chapter title paragraphs with empty TOC anchor tags**
Paragraphs that contain a bare `<a id="_Toc...">` anchor plus a chapter
title image (`<img>`) were being converted as plain `hblkp` instead of
`hblkchaptitle`. The anchor has no text, so text-based detection fails and
style scoring under-weights the element. Needs a heuristic that checks for
an `<img>` child as a proxy for chapter-title intent, or a cleanup
instruction to the agent to promote these manually.

### book-html-cleanup / annotate.py

**hblksubtitle over-applied to in-chapter subheadings**
The heuristic scoring boosts `hblksubtitle` for short, centered, or
slightly-larger-than-body elements that follow a `hblkchaptitle`. TOC
entries and chapter subheadings both trigger this. A review pass is now
documented in the skill instructions; a code fix would be to suppress
`hblksubtitle` for elements that appear after the first chapter section
boundary.

### book-html-to-epub / book-html-to-pdf

**No EPUB stylesheet design support**
The pipeline has an interactive print CSS design session (`book-print-layout`)
but no equivalent for EPUB. An `epub.css` is written but it is a bare
skeleton. A `book-epub-layout` skill (or extending `book-print-layout` with
an EPUB mode) would close this gap.

---

## PDF rendering — pagedjs techniques evaluated but not ported

These were found in existing Hederis/RaspberryPi toolchain code and reviewed
for inclusion. They are documented here so they can be added when needed.
See `skills/book-print-layout/assets/pagedjs-handler.js` for the techniques
that were ported.

### Landscape table chunking
**Source:** `prep_html_for_pdf.py` — `paged_handler`, landscape chunking section  
**Problem:** Tables taller than the page height are not chunked by pagedjs and
overflow the page.  
**Approach:** Measure table height via `getBoundingClientRect()` inside a
`Paged.Handler`, split oversized tables into sequential sub-tables while
preserving column widths by reading the first row's cell widths and applying
them explicitly to all rows.  
**Why not ported:** Requires in-browser measurement so it cannot be done in
Python preprocessing. The current recommendation is WeasyPrint for complex
tables. Add this to `pagedjs-handler.js` if pagedjs-cli PDF output for
complex tables becomes a requirement.

### Paragraph overflow detection
**Source:** `prep_html_for_pdf.py` — `paged_handler`, overflow section  
**Problem:** Paragraphs or inline elements that are slightly wider than the
page column cause pagedjs to paginate incorrectly.  
**Approach:** In `afterPageLayout`, scan each page for elements whose right
boundary exceeds the page boundary; if the last element is hyphenatable, move
it before the break token to restart pagination.  
**Why not ported:** Rarely triggered by typical book prose; adds complexity.

### Hyphen restoration after line wrapping
**Source:** `run_paged.js` — `addHyphens`  
**Problem:** Soft hyphens (`­`) disappear at line boundaries; some lines
that break at word boundaries get no visible hyphen.  
**Approach:** After rendering, compare each line's last text node against the
next line's first text node; insert non-breaking hyphens (`‑`) where a soft
hyphen was consumed or where alphanumeric text continues across the break.  
**Why not ported:** Depends on the per-line `<span class="line">` wrapping
infrastructure (see below) which was not ported. Add together.

### Per-visual-line span wrapping
**Source:** `run_paged.js` — `processNode`, `fitLine`, `getBreakPoint`  
**Problem:** Justified text needs each visual line to have an explicit width
and `text-align-last` for pixel-perfect layout; pagedjs line breaks are
sometimes too coarse.  
**Approach:** Use DOM Ranges and `getBoundingClientRect()` to detect visual
line boundaries, wrap each line in `<span class="line">` with explicit pixel
widths, recursively handle nested elements and pseudo-elements.  
**Why not ported:** Very large and complex; this is essentially a custom
line-break engine layered on top of pagedjs. Only needed for high-end
typesetting requirements.

### Letter-spacing tightening on overflowing hyphenated lines
**Source:** `run_paged.js` — `overflowTightener`  
**Problem:** Pagedjs-hyphenated lines sometimes overflow the column due to
rounding; the line's right boundary exceeds the page boundary.  
**Approach:** Reduce `letter-spacing` in −0.1 px steps while monitoring
`getBoundingClientRect().height`; stop when height drops (indicating the
line no longer wraps) or at −1.0 px.  
**Why not ported:** Depends on the line-wrapping infrastructure above.

### CSS parser bug fix (`false.pagedjs_page`)
**Source:** `run_paged.js` — CSS handler, `afterTreeWalk`  
**Problem:** A pagedjs CSS parsing bug converts `.pagedjs_page` selectors to
`false.pagedjs_page`, breaking any CSS that targets pagedjs page elements.  
**Approach:** After pagedjs inserts its own `<style>` blocks
(`data-pagedjs-inserted-styles`), regex-replace `false.pagedjs_page` →
`.pagedjs_page`.  
**Why not ported:** Version-dependent; may be fixed in current pagedjs
releases. Check if needed when upgrading the CDN URL in the preview template.

### Page clipping detection for ornaments
**Source:** `run_paged.js` — `tagClippedOrnaments`  
**Problem:** `hblkornspace` and `hblklinespace` elements that land at the
bottom of a page can be clipped, leaving a visual artifact.  
**Approach:** After rendering, check whether the element's bottom boundary
exceeds its containing page area; if so, set `data-overflow="true"` and
use CSS to hide it.  
**Why not ported:** Low priority; the `min-height` CSS and JS placeholder
already prevent collapse. Add if clipped ornaments become visible in output.

### Section type tagging per page
**Source:** `run_paged.js` — `tagPages`  
**Problem:** Running headers need to know which section type is on each page
to suppress headers on chapter-opening pages, etc.  
**Approach:** For each `.pagedjs_page`, find the first child with a `hsec*`
type and copy it to `data-hederis-section-type` on the page element; CSS
can then suppress headers with `[data-hederis-section-type="hsectitlepage"]
.pagedjs_margin-top { display: none; }`.  
**Why not ported:** The default CSS uses simpler `page-break-before: right`
which handles most cases. Add if per-section-type page styling is needed.

### Inline manual break insertion
**Source:** `run_paged.js` — `insertBreaks`, `splitNode`  
**Problem:** Author-placed manual line/page breaks (spans with class
`hspanbrafter` or `hspanpagebrafter`) need to split the containing paragraph
into two elements before pagedjs paginates, because pagedjs cannot split at
an arbitrary inline position.  
**Approach:** For each break-marker span, clone the parent paragraph, move
all content after the marker into the clone, insert the clone after the
original, add `continued`/`continuation` classes, set `data-split-to` for
tracking.  
**Why not ported:** `hspanbrafter` / `hspanpagebrafter` are not currently in
the `book-html-spec`. Add to the spec and port this technique if manual break
markers are needed.

### Fullbleed image page margin suppression
**Source:** `run_paged.js` — `fullbleedPositioning`  
**Problem:** Full-bleed images should remove the running header and footer
from their page and extend to the physical page edge.  
**Approach:** After rendering, find pages containing fullbleed images, clear
the `.pagedjs_margin-content` elements on those pages, and adjust bleed
offsets.  
**Why not ported:** Fullbleed images are not in the current spec. Add a
`hblkimgfullbleed` type to `book-html-spec` and port this if needed.

### Dynamic TOC generation at render time
**Source:** `run_paged.js` — `buildTOC`  
**Problem:** The TOC must reflect actual paginated page numbers, which are
only known after pagedjs renders.  
**Approach:** Find `data-auto-toc=true` placeholder elements; after rendering,
walk the section structure to build a nested `<ol>` with links and page
numbers read from pagedjs page attributes.  
**Why not ported:** The current pipeline generates the TOC from the source HTML
structure (not paginated page numbers). Port if the user needs paginated TOC
page numbers in the PDF.
