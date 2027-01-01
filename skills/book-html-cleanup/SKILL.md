---
name: book-html-cleanup
description: >-
  Cleans up and semantically tags the draft HTML from book-docx-to-html so
  that it conforms to the book-html-spec. Produces a spec-conformant
  source/book.html and an output/reports/cleanup.md report. Use after
  book-docx-to-html and before any output-generation skill. This is the
  highest-judgment stage of the pipeline — it combines a heuristic annotation
  script with an AI review pass to ensure correct semantic structure.
---

# book-html-cleanup

Takes the draft `source/book.html` from `book-docx-to-html` and transforms it
into a fully spec-conformant document: every element has a `data-hederis-type`,
`class`, and `id`; sections are correctly identified; wrappers group related
blocks; and the HTML element for each type (h1, section, blockquote, etc.) is
correct. The result is the single source of truth used by all downstream skills.

The process has four phases:
1. **Annotate** — a script applies heuristic type guesses to every element.
2. **AI review** — you read the annotated HTML section by section and correct
   any misclassifications.
3. **Restructure** — a script nests the corrected flat list into the proper
   hierarchy.
4. **Validate** — check the output against the spec checklist and write a report.

---

## Inputs

- `source/book.html` — required. Draft HTML from `book-docx-to-html`. May be
  flat (no nesting), partially tagged, or untagged.

## Outputs

- `source/book.html` — overwritten with spec-conformant HTML.
- `output/reports/cleanup.md` — summary of changes: sections identified,
  elements retyped, and any validation issues.

## Dependencies

- `lxml`: install with `pip install lxml`

---

## Steps overview

1. Run `annotate.py` on the draft HTML.
2. Review the annotated HTML: verify section types, then review block types.
3. Run `restructure.py` on the reviewed HTML to build the nested output.
4. Validate the output against the spec checklist.
5. Write `output/reports/cleanup.md`.

---

## Step 1: Run the annotation script

```bash
python3 skills/book-html-cleanup/scripts/annotate.py \
    source/book.html source/book-annotated.html
```

The script outputs a flat annotated HTML file with:
- `data-hederis-type` on every block element (best guess)
- `data-auto-tagged="true"` on every auto-tagged element
- Section-marker `<p>` elements inserted before likely section starts
- `data-parent-style` on elements that should be inside a wrapper

Read the script's stdout carefully. It prints the section boundaries it
detected — these are the first things to review in Step 2.

---

## Step 2: Review the annotated HTML

Open `source/book-annotated.html` and work through it in two passes.

### Pass A — Sections

For each section marker element the script detected (elements where
`data-hederis-type` starts with `hsec`):

1. Read the first 5–10 paragraphs of the section.
2. Confirm the section type is correct. Use the section type list from
   [`../book-html-spec/SKILL.md`](../book-html-spec/SKILL.md) to find the
   right `hsec*` type.
3. If wrong: edit the `data-hederis-type` and `class` attributes on the marker
   element to the correct type.
4. If a section boundary is in the wrong place: move the marker element to the
   correct position in the file.
5. If a section boundary is missing entirely: insert a new marker element:
   ```html
   <p data-hederis-type="hsecchapter" class="hsecchapter" id="pXXXXXXXX"
      data-auto-tagged="true"></p>
   ```
   Use an 8-character alphanumeric string for the id (e.g. `pa3f7c2b1`).

The most common section misclassifications to check:
- Opening epigraphs misclassified as `hsecchapter` — should be `hsecepigraph`
- Prologues or introductions classified as `hsecchapter`
- Part pages not detected (look for "Part One", "Part 1", "PART TWO")
- Copyright page content folded into the title page section

### Pass B — Block types

Scan through the flat element list. Focus on elements marked
`data-auto-tagged="true"` — especially any that look wrong in context.

`hblksubtitle` is the correct type only for a subtitle on a title page (directly beneath a book title). The annotation heuristic often over-applies it to in-chapter subheadings and TOC entries. Any `hblksubtitle` that is not immediately after a `hblkchaptitle` on the title page should almost certainly be `hblksubhead` (chapter subheading) or left as `hblkp`.

**High-priority items to check:**

| Situation | Likely wrong type | Correct type |
|---|---|---|
| Short italic lines inside a poem or song | `hblkquote` | `hblkv` with `data-parent-style="hwprpoetry"` |
| Short italic lines before a chapter | `hblkquote` | `hblkquote` with `data-parent-style="hwprepi"` (epigraph) |
| Extended quoted passage | `hblkp` | `hblkquote` with `data-parent-style="hwprext"` |
| Letter/correspondence body | `hblkp` | `hblkp` inside `data-parent-style="hwprletter"` |
| Sidebar or box content | `hblkp` | `hblkp` with `data-parent-style="hwprbox"` |
| Code listing lines | `hblkp` | `hblkcode` with `data-parent-style="hwprliteral"` |
| Chapter number ("Chapter 1") | `hblkchaptitle` | `hblknumber` |
| Part number ("Part One") | `hblkchaptitle` | `hblknumber` |
| In-text subheading | `hblkp` | `hblksubhead` |
| Section subheading (h2-level heading within a chapter) | `hblksubtitle` | `hblksubhead` |
| Blank line used as separator | `hblkp` | `hblklinespace` |
| Ornament / dingbat separator | `hblkp` | `hblkornspace` |

For wrappers that group multiple consecutive elements (poetry, epigraphs,
extracts, boxes, letters), set `data-parent-style` to the wrapper type on
**every element** that belongs inside it. Consecutive elements with the same
`data-parent-style` will be grouped into one wrapper by `restructure.py`.

For footnotes and endnotes already inline in the text: leave them as-is if
they already have `data-hederis-type="hwprfootnote"` or `hwprendnote`.

### Notes on AI judgment in this pass

The annotation script has no understanding of meaning — it assigns types by
pattern-matching. Your value in this pass is:

- Recognising a poem by its short rhythmic lines, not by a style attribute
- Distinguishing an epigraph from a chapter-opening extract
- Identifying back-matter sections that the script missed
- Catching incorrectly split or merged sections

When in doubt, read the surrounding context (3–5 elements before and after)
and ask: "What is this in the printed book?" Then look up the matching type.

---

## Step 3: Run the restructure script

After saving your edits to `source/book-annotated.html`, run:

```bash
python3 skills/book-html-cleanup/scripts/restructure.py \
    source/book-annotated.html source/book.html
```

The script reads the flat annotated HTML and outputs a fully nested,
spec-conformant `source/book.html`. It:
- Wraps each section's blocks in the correct `<section>`, `<nav>`, or `<div>`
- Groups wrapper children into `<blockquote>`, `<aside>`, `<div>`, `<ol>`, etc.
- Auto-wraps list items into `<ol>` / `<ul>` / `<dl>` if not already grouped
- Applies the correct HTML element for every type (h1 for `hblkchaptitle`, etc.)
- Adds `class`, `data-type`, and `role` attributes per the spec

If the script exits with an error, check its stderr output and fix the
annotated HTML before re-running.

---

## Step 4: Validate the output

Open `source/book.html` and check it against the spec validation checklist
(from [`../book-html-spec/SKILL.md`](../book-html-spec/SKILL.md)):

1. **Root** — file has `<html><body>`; sections are the only direct children of body.
2. **Required attributes** — every element has `data-hederis-type`, `class`, and `id`.
3. **Attribute match** — `class` equals `data-hederis-type` on every element
   (wrapper types with extra classes — `hwprbox`, `hwprepi`, etc. — are exceptions).
4. **Unique IDs** — no two elements share an `id`. Run:
   ```bash
   python3 -c "
   from lxml import etree
   tree = etree.parse('source/book.html', etree.HTMLParser())
   ids = [el.get('id') for el in tree.iter() if el.get('id')]
   dupes = [i for i in set(ids) if ids.count(i) > 1]
   print('Duplicate IDs:', dupes or 'none')
   "
   ```
5. **Sections at body level** — only `hsec*` elements are direct children of body.
6. **Lists** — `ol`/`ul` contain only `li` children; `li` contains at least one block.
7. **Images** — `hblkimg` elements have a `src` attribute pointing into `source/images/`.

Fix any failures by editing `source/book-annotated.html` and re-running
`restructure.py`. Do not hand-edit `source/book.html` directly — it is generated.

---

## Step 5: Write the cleanup report

Write `output/reports/cleanup.md` with this structure:

```markdown
# Cleanup Report

**Input:** source/book.html (draft from book-docx-to-html)
**Output:** source/book.html (spec-conformant)
**Date:** <today>

## Sections identified

| Section type | Title / first line |
|---|---|
| hsectitlepage | … |
| hsecchapter   | Chapter 1: … |
…

## Changes made

- <list key corrections: misclassified section types, wrapper additions, etc.>

## Validation

- [ ] Root structure correct
- [ ] All required attributes present
- [ ] No duplicate IDs
- [ ] Lists valid
- [ ] Images have src attributes

## Issues / notes for author review

- <any elements that were ambiguous or that may need human review>
```

---

## Edge cases

- **Input has no section markers at all**: The annotation script inserts markers
  based on text patterns. If the document uses unusual headings (non-English,
  highly stylized), markers may be missed. In Pass A, insert them manually.
- **Document is already partially tagged**: The annotation script preserves
  existing valid Hederis types. Only elements that were untagged or tagged as
  generic `hblkp` are auto-tagged.
- **Footnotes / endnotes are separated from text**: If the original DOCX has
  endnotes collected at the back of the book, they may appear as a flat list of
  paragraphs. Tag them `hblkendnote` and wrap each in a `hwprendnote` span, or
  leave them as `hblkp` inside an `hsecendnotes` section if the content is
  complex.
- **Tables**: The annotation script does not detect tables. If the input HTML
  already has `<table>` elements, they will pass through to the output. Add
  `data-hederis-type="hwprtable"` to the `<table>` and ensure it is wrapped
  in a `<div data-hederis-type="hwprtablecontainer">`.
- **Very short documents / pamphlets**: If there are fewer than 3 paragraphs
  before the first section heading, skip the annotation script and tag manually
  following the spec.

---

## References

- [`../book-html-spec/SKILL.md`](../book-html-spec/SKILL.md): complete type
  taxonomy, HTML element mappings, nesting rules, and validation checklist —
  read when you need to look up a type or verify nesting.
- [`../book-html-spec/references/tag_manuscript.py`](../book-html-spec/references/tag_manuscript.py):
  reference implementation of the heuristic ranking algorithm — read when you
  need to understand or extend the annotation logic.
