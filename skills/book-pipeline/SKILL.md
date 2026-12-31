---
name: book-pipeline
description: >-
  Orchestrates the complete single-source book publishing workflow: DOCX
  manuscript in, validated EPUB and print-ready PDF out. Use when the user
  wants to run the whole pipeline, understand how the stages connect, resume
  a pipeline that is partway through, or run just the EPUB or print branch.
  Delegates each stage to the appropriate skill.
---

# book-pipeline

Guides a book project from a Word manuscript through every stage of the
pipeline — HTML conversion, cleanup, metadata, EPUB packaging, EPUB
validation, print layout, and PDF rendering — keeping exactly one source of
truth: `source/book.html`.

Stages 1–3 must run in order. After stage 3, the EPUB branch (stages 4–5)
and print branch (stages 6–7) are independent and can run in either order.

---

## Pipeline overview

```
manuscript/*.docx
      │
      ▼ book-docx-to-html
source/book.html (draft)
      │
      ▼ book-html-cleanup
source/book.html (spec-conformant)
      │
      ▼ book-metadata
source/metadata.yaml
      │
      ├─────────────────────────────────────────┐
      ▼ book-html-to-epub                       ▼ book-print-layout
output/book.epub                          styles/print.css
      │                                         │
      ▼ book-epub-validate                      ▼ book-html-to-pdf
output/reports/epub-validation.md         output/book.pdf
```

| Stage | Skill | Reads | Writes |
|---|---|---|---|
| 1 | `book-docx-to-html` | `manuscript/*.docx` | `source/book.html`, `source/images/` |
| 2 | `book-html-cleanup` | `source/book.html` (draft) | `source/book.html` (spec-conformant), `output/reports/cleanup.md` |
| 3 | `book-metadata` | user input, `source/book.html` | `source/metadata.yaml` |
| 4 | `book-html-to-epub` | `source/book.html`, `styles/epub.css`, `source/metadata.yaml` | `output/book.epub` |
| 5 | `book-epub-validate` | `output/book.epub` | `output/reports/epub-validation.md` |
| 6 | `book-print-layout` | `source/book.html` | `styles/print.css` |
| 7 | `book-html-to-pdf` | `source/book.html`, `styles/print.css` | `output/book.pdf` |

---

## Steps

1. Find the book project directory (Step 1).
2. Assess current pipeline state (Step 2).
3. Work through each pending stage in order (Step 3), delegating to the
   appropriate skill.
4. After all requested stages finish, report what was produced (Step 4).

---

## Step 1: Find the book project directory

Arguments are passed as `$ARGUMENTS`:

```
/book-pipeline [path/to/book-project] [--epub-only | --print-only]
```

Defaults:
- `PROJECT_DIR` → current working directory (`.`)
- If `--epub-only` is present, run only stages 1–5.
- If `--print-only` is present, run only stages 1–3 and 6–7.
- If neither flag is present, run all stages.

Confirm `PROJECT_DIR` exists. If not, stop and ask the user for the correct
path.

---

## Step 2: Assess current pipeline state

Check which pipeline artifacts already exist:

```bash
ls "PROJECT_DIR/manuscript/"*.docx 2>/dev/null && echo "HAS_DOCX=true" || echo "HAS_DOCX=false"
test -f "PROJECT_DIR/source/book.html"      && echo "HAS_SOURCE=true"   || echo "HAS_SOURCE=false"
test -f "PROJECT_DIR/source/metadata.yaml"  && echo "HAS_METADATA=true" || echo "HAS_METADATA=false"
test -f "PROJECT_DIR/styles/epub.css"       && echo "HAS_EPUB_CSS=true"  || echo "HAS_EPUB_CSS=false"
test -f "PROJECT_DIR/output/book.epub"      && echo "HAS_EPUB=true"      || echo "HAS_EPUB=false"
test -f "PROJECT_DIR/styles/print.css"      && echo "HAS_PRINT_CSS=true" || echo "HAS_PRINT_CSS=false"
test -f "PROJECT_DIR/output/book.pdf"       && echo "HAS_PDF=true"       || echo "HAS_PDF=false"
```

Based on the results, determine the **first incomplete stage** and report to
the user:

> Pipeline status for `PROJECT_DIR`:
> - [x] Stage 1 — DOCX converted (source/book.html exists)
> - [x] Stage 2 — HTML cleaned up
> - [ ] Stage 3 — Metadata needed
> - [ ] Stage 4–5 — EPUB not built
> - [ ] Stage 6–7 — Print PDF not built
>
> Ready to continue from **Stage 3: book-metadata**.

If `HAS_DOCX=false` and `HAS_SOURCE=false`, stop and tell the user:
> No manuscript files found in `PROJECT_DIR/manuscript/`. Add `.docx` files
> there to begin.

---

## Step 3: Run each pending stage

Work through the stages below in order, starting from the first incomplete
one identified in Step 2. For each stage, invoke the corresponding skill and
wait for it to complete before moving to the next.

### Stage 1 — book-docx-to-html

**Skip if**: `source/book.html` already exists and the user has not asked to
re-convert.

**Run**: invoke `book-docx-to-html` with the project directory as context.

**Handoff check**: confirm `source/book.html` was created before proceeding.

---

### Stage 2 — book-html-cleanup

**Skip if**: `source/book.html` exists and there is a recent
`output/reports/cleanup.md` (meaning cleanup has already run). When in doubt,
ask the user.

**Run**: invoke `book-html-cleanup`.

**Handoff check**: confirm `output/reports/cleanup.md` was written and ask
the user to review any items flagged as needing manual attention before
continuing.

---

### Stage 3 — book-metadata

**Skip if**: `source/metadata.yaml` already exists and the user does not want
to update it.

**Run**: invoke `book-metadata`.

**Handoff check**: confirm `source/metadata.yaml` was written.

---

### Stage 4 — book-html-to-epub

**Skip if** `--print-only` was passed.

**epub.css check**: before invoking the skill, check whether
`styles/epub.css` exists. If it does not:

1. Tell the user:
   > `styles/epub.css` is needed for the EPUB build. I can create a minimal
   > default stylesheet now, or you can supply your own. Which would you prefer?

2. If the user wants a default, write the **Default epub.css** (at the bottom
   of this skill) to `styles/epub.css`.

3. If the user wants to supply their own, pause and wait for them to do so,
   then confirm the file exists before continuing.

**Run**: invoke `book-html-to-epub`.

**Handoff check**: confirm `output/book.epub` was created.

---

### Stage 5 — book-epub-validate

**Skip if** `--print-only` was passed.

**Run**: invoke `book-epub-validate`.

**Handoff check**: read `output/reports/epub-validation.md`. If it contains
errors (not just warnings), tell the user:
> The EPUB has validation errors. Fix them in `source/book.html` and re-run
> `book-html-to-epub` and `book-epub-validate` before distributing.

Summarize the error count and the first three errors for the user.

---

### Stage 6 — book-print-layout

**Skip if** `--epub-only` was passed.

**Skip if**: `styles/print.css` already exists and the user does not want to
redesign the layout.

**Run**: invoke `book-print-layout`. This is an interactive session — stay
present and relay the user's design instructions until they say "done".

**Handoff check**: confirm `styles/print.css` was written.

---

### Stage 7 — book-html-to-pdf

**Skip if** `--epub-only` was passed.

**Run**: invoke `book-html-to-pdf`.

**Handoff check**: confirm `output/book.pdf` was created.

---

## Step 4: Report completion

When all requested stages are done, tell the user what was produced:

> Pipeline complete. Outputs in `PROJECT_DIR/output/`:
>
> | File | Status |
> |---|---|
> | `output/book.epub` | ✓ built (N KB) |
> | `output/reports/epub-validation.md` | ✓ N errors, N warnings |
> | `output/book.pdf` | ✓ built (N KB) |
>
> Next steps:
> - Review `output/reports/epub-validation.md` for any EPUB issues.
> - Open `output/book.pdf` to check trim size and running headers.
> - To update content: edit `source/book.html`, then re-run the affected
>   output stages (not stage 1 or 2).

---

## Running a single branch

To build only the EPUB after the source is ready:

> `/book-pipeline --epub-only`

To build only the print PDF:

> `/book-pipeline --print-only`

To re-run a single stage without the orchestrator, invoke its skill directly
(e.g., `/book-html-to-pdf`).

---

## Updating content after the first run

The source of truth is `source/book.html`. Never edit files in `output/`.

| What changed | Re-run |
|---|---|
| Text or structure in `source/book.html` | Stages 4–7 (or just the branch you need) |
| `source/metadata.yaml` | Stage 4 (EPUB) |
| `styles/epub.css` | Stage 4 |
| `styles/print.css` | Stage 7 |
| Original `.docx` changed | Stages 1–7 (full pipeline) |

---

## Default epub.css

Write this to `styles/epub.css` when no stylesheet exists and the user
requests a default. It is a clean, readable EPUB stylesheet that works across
major e-readers.

```css
/* ============================================================
   DEFAULT EPUB CSS — Hederis single-source pipeline
   Compatible with major EPUB 3 reading systems
   ============================================================ */

body {
  font-family: Georgia, 'Times New Roman', serif;
  font-size: 1em;
  line-height: 1.5;
  margin: 0;
  padding: 0;
  color: #000;
}

p {
  font-size: 1em;
  line-height: 1.5;
  text-indent: 1.2em;
  margin: 0;
  text-align: justify;
}

/* No indent on first paragraph of a section */
h1 + p, h2 + p, h3 + p, h4 + p, h5 + p, h6 + p,
section > p:first-child, article > p:first-child {
  text-indent: 0;
}

h1 {
  font-size: 1.8em;
  line-height: 1.2;
  font-weight: bold;
  text-align: center;
  margin: 3em 0 1.5em;
  page-break-before: always;
}

h2 {
  font-size: 1.3em;
  font-weight: bold;
  margin: 1.5em 0 0.5em;
  page-break-after: avoid;
}

h3 {
  font-size: 1.1em;
  font-weight: bold;
  font-style: italic;
  margin: 1.25em 0 0.25em;
  page-break-after: avoid;
}

h4, h5, h6 {
  font-size: 1em;
  font-weight: bold;
  margin: 1em 0 0.25em;
  page-break-after: avoid;
}

blockquote {
  margin: 1em 2em;
  font-size: 0.95em;
}

blockquote p {
  text-indent: 0;
}

ul, ol {
  margin: 0.5em 0 0.5em 2em;
  padding: 0;
}

li {
  margin: 0.25em 0;
  text-indent: 0;
}

img {
  max-width: 100%;
  height: auto;
  display: block;
  margin: 0.75em auto;
}

figure {
  margin: 1em 0;
  text-align: center;
  page-break-inside: avoid;
}

figcaption {
  font-size: 0.9em;
  font-style: italic;
  text-align: center;
  margin-top: 0.4em;
}

table {
  width: 100%;
  border-collapse: collapse;
  margin: 1em 0;
  font-size: 0.95em;
}

th {
  font-weight: bold;
  text-align: left;
  border-bottom: 1px solid #333;
  padding: 0.3em 0.5em;
}

td {
  border-bottom: 1px solid #ccc;
  padding: 0.3em 0.5em;
  vertical-align: top;
}

sup, sub {
  font-size: 0.75em;
  line-height: 0;
  position: relative;
  vertical-align: baseline;
}

sup { top: -0.4em; }
sub { top: 0.4em; }

a {
  color: inherit;
  text-decoration: none;
}

hr {
  border: none;
  border-top: 1px solid #666;
  margin: 1.5em auto;
  width: 30%;
}

pre, code {
  font-family: 'Courier New', Courier, monospace;
  font-size: 0.9em;
}

pre {
  white-space: pre-wrap;
  word-wrap: break-word;
  margin: 1em 0;
}
```
