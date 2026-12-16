---
name: book-html-to-epub
description: >-
  Builds an EPUB 3 file from book source HTML that follows the book-html-spec.
  Takes source/book.html, styles/epub.css, and source/metadata.yaml as inputs
  and writes output/book.epub. Use when the user wants an ebook, an .epub file,
  or to package a manuscript for ebook distribution. Expects source/book.html
  produced by book-html-cleanup and source/metadata.yaml produced by
  book-metadata.
---

# book-html-to-epub

Packages `source/book.html` into a valid EPUB 3 file at `output/book.epub`.
The script splits the source HTML into one XHTML file per top-level section,
fixes cross-file internal links, rewrites image paths, bundles `source/images/`
and `styles/epub.css`, and builds the navigation document and NCX from the
section structure and `source/metadata.yaml`.

---

## Inputs

- `source/book.html` — required. Spec-conformant source HTML; run
  `book-html-cleanup` first if it has not been produced yet. Every top-level
  section must have a `data-hederis-type` attribute starting with `hsec`.
- `styles/epub.css` — required. The EPUB-specific stylesheet.
- `source/metadata.yaml` — required. Book metadata; run `book-metadata` first
  if it has not been produced yet. See the **Metadata format** section below.
- `source/images/` — optional. Images referenced in the HTML. All files in
  this directory with `.jpg`, `.jpeg`, `.png`, `.gif`, `.svg`, or `.webp`
  extensions are included.

## Outputs

- `output/book.epub` — the packaged EPUB 3 file.

## Dependencies

- `lxml`: install with `pip install lxml`
- `ebooklib`: install with `pip install ebooklib`
- `Pillow`: install with `pip install Pillow`
- `pyyaml`: install with `pip install pyyaml`

---

## Steps

1. Parse and validate inputs (Step 1).
2. Run the conversion script (Step 2).
3. Confirm output was written (Step 3).
4. Recommend next step (Step 4).

---

## Step 1: Parse and validate inputs

Arguments are passed as `$ARGUMENTS` (space-separated):

```
/book-html-to-epub [source/book.html] [styles/epub.css] [source/metadata.yaml] [output/book.epub]
```

Defaults when arguments are absent:
- `html` → `source/book.html`
- `css` → `styles/epub.css`
- `metadata` → `source/metadata.yaml`
- `output` → `output/book.epub`

Validation:
1. Confirm `source/book.html` exists. If not, stop and tell the user to run
   `book-html-cleanup` first.
2. Confirm `styles/epub.css` exists. If not, stop and tell the user the file is
   required.
3. Confirm `source/metadata.yaml` exists. If not, stop and tell the user to run
   `book-metadata` first.
4. Read the first 2000 characters of `source/book.html`. Confirm at least one
   element has a `data-hederis-type` attribute starting with `hsec`. If not,
   the source is not spec-conformant — stop and tell the user.

---

## Step 2: Run the conversion script

```bash
python3 skills/book-html-to-epub/scripts/build_epub.py \
    <html_path> <css_path> <metadata_path> <output_path>
```

Replace each `<..._path>` with the resolved paths from Step 1.

If the script exits with a non-zero status, capture and display the full stderr
output. Common causes:

| Error message | Likely cause | Fix |
|---|---|---|
| `file not found: ...` | Input path is wrong | Recheck paths from Step 1 |
| `no <body> element found` | HTML is malformed | Run `book-html-cleanup` |
| `no top-level sections found` | Missing `hsec` elements | Check the HTML spec; source may need cleanup |
| `pyyaml is required` / `lxml is required` / etc. | Missing dependency | Install with the pip command shown |

---

## Step 3: Confirm output

After the script finishes successfully, confirm `output/book.epub` exists:

```bash
ls -lh output/book.epub
```

Tell the user:
- The file size
- The number of sections packaged (reported in script stdout)
- The output path

---

## Step 4: Recommend next step

Tell the user the EPUB is ready and that the next step is `book-epub-validate`
to check for EPUB 3 compliance errors before distribution.

---

## Metadata format

`source/metadata.yaml` should follow this structure (all fields except `title`
are optional):

```yaml
title: "My Book Title"
language: en
contributors:
  - name: "Author Name"
    role: aut          # aut = author; use MARC relator codes for others
  - name: "Editor Name"
    role: edt
isbn_epub: "9780000000001"
isbn_print: "9780000000002"
publisher: "Publisher Name"
rights: "Copyright © 2026 Author Name. All rights reserved."
```

If `isbn_epub` or `isbn_print` are absent, a UUID is generated as the EPUB
identifier.

---

## Edge cases

- **No `source/images/` directory**: The script skips image bundling silently.
  No error is raised; the EPUB will contain no images.
- **Images referenced in HTML but missing from `source/images/`**: The HTML
  reference remains but the image is not in the EPUB manifest. EPUBCheck will
  flag this as an error. Tell the user to supply the missing image files and
  rerun.
- **Very large images**: The script automatically resizes raster images whose
  pixel area exceeds 4 million pixels (roughly 2000×2000). SVG images are
  passed through unchanged.
- **Duplicate section types**: Multiple chapters of the same `data-hederis-type`
  get sequential numeric suffixes in their filenames (e.g., `chapter01.xhtml`,
  `chapter02.xhtml`).
- **Missing heading text**: Sections with no `h1`–`h6` heading use the
  `data-type` value as the TOC entry title. If `data-type` is also absent, a
  generic "Section N" label is used.
- **Broken internal links**: Links whose `href` target ID cannot be found in any
  section are left unchanged. EPUBCheck will flag these; fix them in
  `source/book.html` and rerun.

---

## References

- [`../book-html-spec/SKILL.md`](../book-html-spec/SKILL.md): read when you
  need to understand or validate the `data-hederis-type`, `data-type`, and
  structural requirements of the source HTML.
