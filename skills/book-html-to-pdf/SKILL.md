---
name: book-html-to-pdf
description: >-
  Produces a print-ready PDF from source/book.html and styles/print.css.
  Use when the user wants a print PDF, a press-ready file, or to complete the
  print branch of the pipeline after book-print-layout has produced
  styles/print.css. Supports optional trim marks and registration marks.
  Offers two rendering engines: WeasyPrint (Python, no browser) or
  pagedjs-cli (Node.js + Chromium, matches the browser preview exactly).
---

# book-html-to-pdf

Renders `source/book.html` + `styles/print.css` to `output/book.pdf` using
one of two engines the user selects. Both engines support printer's marks.

---

## Inputs

- `source/book.html` — required. Spec-conformant source HTML; run
  `book-html-cleanup` first if it has not been produced yet.
- `styles/print.css` — required. The print stylesheet; run `book-print-layout`
  first if it has not been produced yet.
- `source/images/` — optional. Images referenced by the HTML; must be present
  for any `<img>` tags to resolve.

## Outputs

- `output/book.pdf` — the finished PDF, sized and paginated according to the
  `@page` rules in `styles/print.css`.

## Dependencies

**Option A — WeasyPrint (Python, recommended for simplicity):**
- `weasyprint`: `pip install weasyprint`

**Option B — pagedjs-cli (Node.js, matches the browser preview exactly):**
- Node.js 18 or later
- `@pagedjs/pagedjs-cli`: `npm install -g @pagedjs/pagedjs-cli`
- Chromium is downloaded automatically on first run (~150 MB)

---

## Steps

1. Parse inputs (Step 1).
2. Ask the user which renderer to use (Step 2).
3. Run the chosen renderer (Step 3A or Step 3B).
4. Confirm output (Step 4).

---

## Step 1: Parse and validate inputs

Arguments are passed as `$ARGUMENTS` (space-separated):

```
/book-html-to-pdf [source/book.html] [styles/print.css] [output/book.pdf] [--marks crop|cross|crop-cross]
```

Defaults (applied when arguments are absent):
- `INPUT_HTML` → `source/book.html`
- `PRINT_CSS` → `styles/print.css`
- `OUTPUT_PDF` → `output/book.pdf`
- `--marks` → omitted (no printer's marks)

Parsing rules:
1. Split `$ARGUMENTS` on spaces. Collect positional arguments in order:
   first token ending in `.html` is the input, first ending in `.css` is the
   stylesheet, first ending in `.pdf` is the output.
2. If `--marks` is present, the token after it is the marks mode:
   `crop` (trim marks only), `cross` (registration marks only), or
   `crop-cross` (both). If the token after `--marks` is absent or not one of
   these values, default to `crop-cross`.
3. Confirm `INPUT_HTML` exists. If not, stop and tell the user to run
   `book-html-cleanup` first.
4. Confirm `PRINT_CSS` exists. If not, stop and tell the user to run
   `book-print-layout` first.
5. If `OUTPUT_PDF`'s parent directory does not exist, create it.

---

## Step 2: Choose a renderer

Ask the user:

> **Which PDF renderer would you like to use?**
>
> **Option A — WeasyPrint** (Python, `pip install weasyprint`)
> Renders natively using CSS Paged Media. No browser needed. Fast to install.
> Rendering may differ slightly from the browser preview.
>
> **Option B — pagedjs-cli** (Node.js + Chromium, ~150 MB download on first run)
> Uses the same pagedjs engine as the `book-print-layout` browser preview, so
> the PDF will look exactly like what you approved in the preview.

If the user does not specify a preference, check which tools are installed:

```bash
python3 -c "import weasyprint; print('weasyprint ok')" 2>/dev/null
pagedjs-cli --version 2>/dev/null
```

- If only WeasyPrint is available → use Option A, tell the user.
- If only pagedjs-cli is available → use Option B, tell the user.
- If neither is installed → show the install commands above and stop until the
  user confirms they have installed one.
- If both are available → ask the user to choose.

---

## Step 2.5: Preprocess the HTML

Run this before either renderer:

```bash
python3 scripts/preprocess_html.py INPUT_HTML /tmp/book-preprocessed.html
```

Use `/tmp/book-preprocessed.html` as `INPUT_HTML` for the renderer steps below.
The original `source/book.html` is never modified.

---

## Step 3A: Render with WeasyPrint

Run the script at `scripts/html_to_pdf_weasyprint.py`:

```bash
python3 scripts/html_to_pdf_weasyprint.py /tmp/book-preprocessed.html PRINT_CSS OUTPUT_PDF [--marks MARKS_MODE] [--bleed 0.125]
```

Where:
- `PRINT_CSS`, `OUTPUT_PDF` are the resolved paths from Step 1.
- `--marks MARKS_MODE` is included only if the user requested marks (use the
  mode from Step 1: `crop`, `cross`, or `crop-cross`).
- `--bleed 0.125` is the default bleed; ask the user if they want a different
  value only if they specifically mention bleed.

If the script exits non-zero:
- Print the stderr output for the user.
- If the error mentions a missing font: tell the user to install the font or
  use `font-family` values that map to system fonts.
- If the error mentions an image: check that `source/images/` exists and that
  all `<img src>` paths in the HTML are relative paths pointing into it.
- For any other error: show the full error and ask the user how to proceed.

---

## Step 3B: Render with pagedjs-cli

First, inject the Hederis pagedjs handler into the preprocessed HTML so it runs
inside headless Chromium. The handler must appear after the pagedjs CDN `<script>`
tag but before the `preview()` call. Run this to insert it:

```bash
python3 -c "
import sys, re, pathlib
html = pathlib.Path(sys.argv[1]).read_text()
handler = pathlib.Path(sys.argv[2]).read_text()
tag = '<script>\n' + handler + '\n    </script>'
# insert after the paged.polyfill CDN script tag
html = re.sub(
    r'(<script src=\"[^\"]*paged[^\"]*\"></script>)',
    r'\1\n    ' + tag,
    html
)
pathlib.Path(sys.argv[3]).write_text(html)
" /tmp/book-preprocessed.html skills/book-print-layout/assets/pagedjs-handler.js /tmp/book-for-paged.html
```

**Base command (no marks):**

```bash
pagedjs-cli /tmp/book-for-paged.html \
  --style PRINT_CSS \
  --output OUTPUT_PDF
```

**With printer's marks** — inject a marks rule as an additional stylesheet:

| Marks mode | Additional styles string |
|---|---|
| `crop` | `@page { marks: crop; bleed: 0.125in; }` |
| `cross` | `@page { marks: cross; bleed: 0.125in; }` |
| `crop-cross` | `@page { marks: crop cross; bleed: 0.125in; }` |

Pass it with `--additional-styles`:

```bash
pagedjs-cli /tmp/book-for-paged.html \
  --style PRINT_CSS \
  --additional-styles "@page { marks: crop cross; bleed: 0.125in; }" \
  --output OUTPUT_PDF
```

If `pagedjs-cli` exits non-zero:
- If the error mentions Chromium not found: run
  `npx @puppeteer/browsers install chromium` and retry.
- If the error mentions a timeout on a large document: add `--timeout 120000`
  to the command and retry.
- For any other error: show the full error and ask the user how to proceed.

---

## Step 4: Confirm output

After a successful run:

1. Confirm the output file exists and is non-empty:
   ```bash
   ls -lh OUTPUT_PDF
   ```
2. Report to the user:
   - Output path
   - File size
   - Renderer used
   - Whether printer's marks were added
3. Tell the user the next recommended step:
   > "Your PDF is at `output/book.pdf`. Open it in a PDF viewer to check page
   > count, margins, and running headers before sending to press."

---

## Printer's marks reference

| Mark type | CSS value | Use when |
|---|---|---|
| Trim marks (crop marks) | `marks: crop` | Always include for press; shows where to cut |
| Registration marks | `marks: cross` | Color printing; aligns CMYK plates |
| Both | `marks: crop cross` | Standard for full-color press-ready files |
| None | omit `marks` | Screen PDF, digital-only distribution |

Marks appear outside the page boundary in a bleed zone. Standard bleed for
books is `0.125in` (3mm). The page dimensions in `@page { size: … }` define
the finished trim size; the bleed adds to the physical sheet size.

---

## Edge cases

- **Images not found**: WeasyPrint and pagedjs-cli both resolve image paths
  relative to the HTML file. If `source/book.html` references
  `images/cover.jpg`, the file must be at `source/images/cover.jpg`.
- **Fonts not embedded**: Both renderers embed fonts they can find on the
  system or via `@font-face` / `@import`. If a font is missing, the renderer
  substitutes a system font silently — the PDF will render but may look
  different from the preview. Install missing fonts before running.
- **Pagedjs-cli slow on long books**: pagedjs-cli paginates in a headless
  browser; a 300-page book may take 2–5 minutes. This is normal.
- **Pagedjs-cli fails on complex tables**: very large or complex tables (many
  rows, nested cells, or `page-break-inside: avoid` on a table that spans
  most of a page) can cause pagedjs-cli to hang or render nothing after the
  table. If this happens, switch to WeasyPrint (Option A).
- **WeasyPrint line-break differences**: WeasyPrint and pagedjs use different
  line-break algorithms. Page counts may differ by a few pages from the browser
  preview. If exact match to the preview is required, use Option B.
- **`marks: crop cross` stripped by book-print-layout**: The preview skill
  strips `marks: crop cross` from CSS before writing `styles/print.css` to
  prevent crop marks from appearing in the screen preview. This skill
  re-injects them when `--marks` is passed, so the print CSS does not need to
  contain them.
