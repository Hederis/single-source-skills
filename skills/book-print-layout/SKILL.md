---
name: book-print-layout
description: >-
  Produces styles/print.css for a book project by building a live paged preview
  from source/book.html and guiding the user through an interactive CSS design
  session. Use when the user wants to design or refine the print layout, set
  trim size and margins, style headings and body text, or generate the print
  stylesheet before running book-html-to-pdf. Expects source/book.html produced
  by book-html-cleanup.
---

# book-print-layout

Creates `styles/print.css` for the print stage of the pipeline. It builds a
self-contained browser preview of `source/book.html` using
[pagedjs](https://pagedjs.org/), then guides the user through plain-English
design instructions until the layout is approved. When the session ends, the
CSS is saved to `styles/print.css`.

No build tools, no npm, no Puppeteer.

---

## Inputs

- `source/book.html` — required. The spec-conformant source file; run
  `book-html-cleanup` first if it has not been produced yet.
- `styles/print.css` — optional. An existing print stylesheet to use as a
  starting point. If absent, the default book CSS embedded in this skill is
  used.

## Outputs

- `styles/print.css` — the finished print stylesheet, written at session end.
- `output/<bookname>-preview.html` — a temporary browser-preview file used
  during the design session; may be discarded after `styles/print.css` is saved.

## Dependencies

No external tools required beyond a modern web browser to view the preview.

---

## Steps

1. Parse inputs (see Step 1 below). Confirm `source/book.html` exists; if not,
   stop and tell the user to run `book-html-cleanup` first.
2. Build the preview HTML (Steps 2–4).
3. Write the preview file and open it in the browser (Steps 5–6).
4. Run the interactive CSS editing loop until the user is done (Step 7).
5. On "done" / approval, write the final CSS to `styles/print.css`.

---

## Step 1: Parse and validate inputs

Arguments are passed as `$ARGUMENTS` (space-separated):

```
/book-print-layout [source/book.html] [styles/print.css] [output-preview.html]
```

Defaults (applied when arguments are absent):
- `input.html` → `source/book.html`
- `styles.css` → `styles/print.css` (if the file exists; otherwise use the
  built-in default CSS)
- `output.html` → `output/<stem>-preview.html` where `<stem>` is the base name
  of the input file without extension

Parsing rules:
1. Split `$ARGUMENTS` on spaces. The first token is the input HTML path; second
   (if it ends in `.css`) is the CSS path; third is the output path.
2. If only one argument is given, it is the input HTML path.
3. If a second argument is given but does not end in `.css`, treat it as the
   output path and use the default CSS logic above.
4. Confirm the input file exists by attempting to `Read` it. If it does not
   exist, stop and tell the user.
5. If a CSS file was specified (or `styles/print.css` exists), `Read` it now.

---

## Step 1: Parse and validate inputs

1. Split `$ARGUMENTS` on spaces. The first token is the input HTML path; second (if it ends in `.css`) is the CSS path; third is the output path.
2. If only one argument is given, it is the input HTML path.
3. If a second argument is given but does not end in `.css`, treat it as the output path and use the default CSS.
4. Derive the output path if not specified: replace `.html` at the end of the input filename with `-preview.html`. If the input doesn't end in `.html`, append `-preview.html`.
5. Confirm the input file exists by attempting to `Read` it. If it does not exist, stop and tell the user.
6. If a CSS file was specified, `Read` it now. If it does not exist, stop and tell the user.

---

## Step 2: Extract body content and head styles

Run this Bash command (replace `INPUT_PATH` with the actual path):

```bash
python3 -c "
import sys, re
html = open(sys.argv[1]).read()
body_match = re.search(r'<body[^>]*>(.*)</body>', html, re.DOTALL|re.IGNORECASE)
body = body_match.group(1).strip() if body_match else html
styles = re.findall(r'<style[^>]*>(.*?)</style>', html, re.DOTALL|re.IGNORECASE)
print('BODY_START')
print(body)
print('BODY_END')
print('STYLES_START')
for s in styles:
    print(s)
print('STYLES_END')
" "INPUT_PATH"
```

Parse the output:
- **Body content**: everything between `BODY_START` and `BODY_END` (inclusive of those lines stripped).
- **Head styles**: everything between `STYLES_START` and `STYLES_END`. This may be empty.

**Heuristic for full doc vs. fragment**: if the first 500 characters of the input file contain `<html` or `<!DOCTYPE`, it is a full document — use the extraction above. Otherwise use the entire file content as the body.

**Rewrite image paths**: the source HTML references images as `src="images/…"` relative to `source/`, but the preview file lives in `output/`. After extracting the body, replace every occurrence of `src="images/` with `src="../source/images/` so images resolve correctly when the preview file is opened in a browser.

**Strip crop marks from all CSS**: before embedding any CSS into the output file, replace every occurrence of `marks: crop cross;` and `marks: crop cross` with an empty string. These crop marks render as visual artifacts in a screen preview.

---

## Step 3: Determine which CSS to embed in `book-styles`

The output HTML has three `<style>` blocks (see Step 4). The middle one — `book-styles` — is built as follows:

1. **Head styles extracted from input HTML** (may be empty) go first.
2. **User-provided CSS file** content (if `styles.css` was given) goes next.
3. **Default book CSS** (embedded below in this skill file) is used **only if** no CSS file was provided AND the extracted head styles total fewer than 200 characters. If either condition is not met, skip the defaults.

Strip `marks: crop cross` from each CSS source before embedding.

---

## Step 4: Assemble the output HTML

Build the following HTML string exactly (substituting in the content from Steps 2–3):

```html
<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Paged Preview</title>
    <style id="base-reset">
CSS_RESET_CONTENT
    </style>
    <style id="book-styles">
BOOK_STYLES_CONTENT
    </style>
    <style id="user-overrides">
/* CSS overrides added during the editing session will appear here */
    </style>
  </head>
  <body>
BODY_CONTENT
    <script>window.PagedConfig = { auto: false };</script>
    <script src="https://unpkg.com/pagedjs/dist/paged.polyfill.js"></script>
    <script>
HANDLER_CONTENT
    </script>
    <script>
      document.fonts.ready.then(function() {
        if (window.Paged && window.Paged.preview) {
          window.Paged.preview();
        } else if (window.PagedPolyfill && window.PagedPolyfill.preview) {
          window.PagedPolyfill.preview();
        }
      }).catch(function() {
        setTimeout(function() {
          if (window.Paged) window.Paged.preview();
          else if (window.PagedPolyfill) window.PagedPolyfill.preview();
        }, 1000);
      });
    </script>
  </body>
</html>
```

Where:
- `CSS_RESET_CONTENT` → the **CSS Reset** block from the bottom of this skill file
- `BOOK_STYLES_CONTENT` → the CSS assembled in Step 3
- `BODY_CONTENT` → the extracted body HTML from Step 2
- `HANDLER_CONTENT` → the full contents of `skills/book-print-layout/assets/pagedjs-handler.js`. Read that file and paste its contents verbatim between the `<script>` tags.

**Critical ordering rules** (do not rearrange):
1. The `<script>window.PagedConfig = { auto: false };</script>` tag MUST appear before the CDN `<script src>` tag. If pagedjs auto-runs before this is set, it fires before any handler registration and the layout will be wrong.
2. The handler `<script>` block MUST appear after the CDN `<script src>` tag (pagedjs must be loaded before the handler registers itself) and before the `document.fonts.ready` block (the handler must be registered before `preview()` is called).
3. Both script tags belong inside `<body>`, not `<head>`, so the DOM is fully parsed when pagedjs runs.
4. `document.fonts.ready` must be awaited — `DOMContentLoaded` alone is insufficient because font loading is asynchronous and pagedjs must know the final font metrics to calculate line breaks correctly.

---

## Step 5: Write the output file

Use the `Write` tool to write the assembled HTML to the output path.

After writing, tell the user:
- The output file path
- Whether default CSS or provided CSS was used
- Approximately how many characters of content are in the file

---

## Step 6: Open in browser

Detect the platform and open the file:

```bash
# Detect platform
uname -s
```

Based on the output:
- `Darwin` (macOS) → try browsers in order so the file doesn't open in a code editor:
  ```bash
  open -a "Google Chrome" "OUTPUT_PATH" 2>/dev/null || \
  open -a "Safari" "OUTPUT_PATH" 2>/dev/null || \
  open -a "Firefox" "OUTPUT_PATH" 2>/dev/null || \
  open "OUTPUT_PATH"
  ```
- `Linux` → `xdg-open "OUTPUT_PATH" 2>/dev/null || sensible-browser "OUTPUT_PATH" 2>/dev/null`
- Anything else or if `uname` fails → Tell the user to open the file manually

**For Claude.ai GUI users** (no terminal access): Tell the user:
> The preview file has been saved to `OUTPUT_PATH`. To view it, open a new browser tab and type `file://OUTPUT_PATH` in the address bar (use the absolute path shown above). The file must be opened locally — do not drag it into an iframe or upload it.

---

## Step 7: Interactive CSS editing loop

After the browser opens, tell the user:

> "Preview is open. **Refresh your browser after each change** to see updates. Tell me any design changes you'd like — plain English is fine."

Then for each user message, follow this procedure:

### A. Translate natural language → CSS

Use the **CSS Translation Guide** at the bottom of this skill to convert the user's instruction into one or more CSS rules. If the instruction is ambiguous, make a reasonable interpretation and describe what you're doing. If you genuinely cannot figure out the intent, ask one clarifying question.

**Targeting a specific element**: to style a particular paragraph or heading, the user can reference it by its text content (e.g. `p:has(> em:first-child)`) or by its `id` attribute from `source/book.html` (e.g. `#p3f8a1c2 { … }`). If the user wants to target a specific element, offer to read `source/book.html` to find the right id.

### B. Update the override block

1. `Read` the current output HTML file.
2. Find the `<style id="user-overrides">` block. Its contents are everything between `<style id="user-overrides">` and the matching `</style>`.
3. **Append** the new CSS rules to the existing contents of that block (do not replace previous rules — overrides accumulate across turns). Add a short comment above the new rules: `/* [brief description of the change] */`.
4. Reconstruct the full HTML with the updated `user-overrides` block.
5. `Write` the file back to the same path.
6. Tell the user: "Done — **refresh your browser** to see [one-sentence description of the change]."

### C. Special commands

- **"undo the last change"** / **"undo"**: Remove the last comment+rules block added to `user-overrides` (the most recent `/* ... */` comment and the CSS rules following it, up to the next comment or end of block). Write the file.
- **"reset styles"** / **"start over"** / **"clear my changes"**: Replace the contents of `user-overrides` with just the original comment: `/* CSS overrides added during the editing session will appear here */`. Write the file.
- **"show me the current CSS"** / **"what have we changed?"**: Print the current contents of `user-overrides` in a code block.
- **"save the CSS"** / **"export styles"** / **"save final CSS"**: Extract the contents of `book-styles` and `user-overrides` (omit `base-reset` — that is preview scaffolding, not book CSS), combine them, and write to `styles/print.css`. Tell the user the file was saved and that it is ready for `book-html-to-pdf`.
- **"done"** / **"that's good"** / **"finished"**: Save the final CSS to `styles/print.css` (same extraction as "save the CSS" above), then exit the loop. Tell the user the file is at `styles/print.css` and the next step is `book-html-to-pdf`.

---

## Default Book CSS

Use this CSS in `book-styles` when no user CSS file is provided (and the input had no meaningful head styles). This is a professional trade paperback layout (6×9 inches).

```css
/* ============================================================
   DEFAULT BOOK CSS — 6×9in trade paperback layout
   Generated by paged-preview skill
   ============================================================ */

/* PAGE GEOMETRY */
@page {
  size: 6in 9in;
  /* NOTE: marks: crop cross is intentionally omitted — crop marks
     are for print-ready PDFs, not screen previews */
  margin: 0.75in;
}

/* First page of the whole document: no running headers */
@page :first {
  @top-left   { content: normal; }
  @top-center { content: normal; }
  @top-right  { content: normal; }
  @bottom-left   { content: normal; }
  @bottom-center { content: normal; }
  @bottom-right  { content: normal; }
}

/* Intentionally blank pages: no running headers or page numbers */
@page :blank {
  @top-left   { content: normal; }
  @top-center { content: normal; }
  @top-right  { content: normal; }
  @bottom-left   { content: normal; }
  @bottom-center { content: normal; }
  @bottom-right  { content: normal; }
}

/* Recto (right/odd) pages: running header top-right, page number bottom-right */
@page :right {
  margin: 0.75in 0.75in 0.75in 0.875in; /* wider inner gutter */
  @top-right {
    font-family: Georgia, 'Times New Roman', serif;
    font-size: 9pt;
    font-style: italic;
    color: black;
    padding-bottom: 12pt;
    content: string(chaptertitle);
    text-align: right;
    vertical-align: bottom;
  }
  @bottom-right {
    font-family: Georgia, 'Times New Roman', serif;
    font-size: 9pt;
    color: black;
    padding-top: 12pt;
    content: counter(page);
    text-align: right;
    vertical-align: top;
  }
}

/* Verso (left/even) pages: running header top-left, page number bottom-left */
@page :left {
  margin: 0.75in 0.875in 0.75in 0.75in; /* wider inner gutter */
  @top-left {
    font-family: Georgia, 'Times New Roman', serif;
    font-size: 9pt;
    color: black;
    padding-bottom: 12pt;
    content: string(booktitle);
    text-align: left;
    vertical-align: bottom;
  }
  @bottom-left {
    font-family: Georgia, 'Times New Roman', serif;
    font-size: 9pt;
    color: black;
    padding-top: 12pt;
    content: counter(page);
    text-align: left;
    vertical-align: top;
  }
}

/* Footnotes float to the bottom of the page */
@page {
  @footnote {
    float: bottom;
    border-top: 0.5pt solid #ccc;
    padding-top: 0.1in;
    margin-top: 0.1in;
  }
}

/* ============================================================
   BODY TYPOGRAPHY
   ============================================================ */

body {
  font-family: Georgia, 'Times New Roman', serif;
  font-size: 11pt;
  line-height: 16pt;
  widows: 2;
  orphans: 2;
  hyphens: auto;
  -webkit-hyphens: auto;
  overflow-wrap: break-word;
  word-wrap: break-word;
  color: #000;
}

/* ============================================================
   PARAGRAPHS
   ============================================================ */

p {
  font-family: Georgia, 'Times New Roman', serif;
  font-size: 11pt;
  line-height: 16pt;
  text-align: justify;
  text-align-last: left;
  text-indent: 1em;
  margin: 0;
  hyphens: auto;
  -webkit-hyphens: auto;
}

/* First paragraph after a heading or block element: no indent */
h1 + p,
h2 + p,
h3 + p,
h4 + p,
h5 + p,
h6 + p,
section > p:first-child,
article > p:first-child,
blockquote > p:first-child,
div > p:first-child {
  text-indent: 0;
}

/* Paragraphs split across pages by pagedjs:
   justify the last line of the split-away portion so it doesn't appear ragged.
   This is intentional — do not remove. */
p[data-split-to] {
  text-align-last: justify;
}
p.continued {
  text-align-last: justify;
}

/* ============================================================
   HEADINGS
   ============================================================ */

h1 {
  font-family: Georgia, 'Times New Roman', serif;
  font-size: 20pt;
  line-height: 1.2;
  font-weight: bold;
  font-style: normal;
  text-align: center;
  margin: 2.5in 0 1in; /* chapter opener drop folio */
  page-break-after: avoid;
  /* Capture the chapter title for the running header on recto pages */
  string-set: chaptertitle content();
  /* Capture the book title if it's the very first h1 */
}

h1:first-of-type {
  string-set: chaptertitle content(), booktitle content();
}

h2 {
  font-family: Georgia, 'Times New Roman', serif;
  font-size: 14pt;
  line-height: 1.3;
  font-weight: bold;
  font-style: normal;
  text-align: left;
  margin: 1.5em 0 0.5em;
  page-break-after: avoid;
  string-set: chaptertitle content();
}

h3 {
  font-family: Georgia, 'Times New Roman', serif;
  font-size: 12pt;
  line-height: 1.3;
  font-weight: bold;
  font-style: italic;
  text-align: left;
  margin: 1.25em 0 0.25em;
  page-break-after: avoid;
}

h4 {
  font-family: Georgia, 'Times New Roman', serif;
  font-size: 11pt;
  line-height: 1.3;
  font-weight: bold;
  font-style: normal;
  text-align: left;
  margin: 1em 0 0.25em;
  page-break-after: avoid;
}

h5, h6 {
  font-family: Georgia, 'Times New Roman', serif;
  font-size: 11pt;
  line-height: 1.3;
  font-weight: bold;
  font-style: italic;
  margin: 0.75em 0 0.25em;
  page-break-after: avoid;
}

/* ============================================================
   SECTION PAGE BREAKS
   Each section / chapter starts on a recto (right/odd) page.
   This may insert a blank verso page — that is correct book behavior.
   ============================================================ */

section,
article,
[data-hederis-type^="hsec"] {
  page-break-before: right;
}

/* ============================================================
   BLOCK ELEMENTS
   ============================================================ */

blockquote {
  margin: 1em 2em;
  font-size: 10.5pt;
  line-height: 15pt;
  page-break-inside: avoid;
}

blockquote p {
  text-indent: 0;
  font-size: 10.5pt;
  line-height: 15pt;
}

/* ============================================================
   LISTS
   ============================================================ */

ul, ol {
  margin: 0.5em 0 0.5em 2em;
  padding: 0;
}

li {
  font-size: 11pt;
  line-height: 16pt;
  text-indent: 0;
  margin: 0.2em 0;
}

/* ============================================================
   IMAGES
   ============================================================ */

img {
  max-width: 100%;
  height: auto;
  display: block;
  margin: 0.5em auto;
}

figure {
  margin: 1em 0;
  text-align: center;
  page-break-inside: avoid;
}

figcaption {
  font-size: 9.5pt;
  line-height: 14pt;
  text-align: center;
  font-style: italic;
  margin-top: 0.5em;
}

/* ============================================================
   TABLES
   ============================================================ */

table {
  width: 100%;
  border-collapse: collapse;
  margin: 1em 0;
  font-size: 10pt;
  page-break-inside: avoid;
}

th {
  font-weight: bold;
  text-align: left;
  border-bottom: 1pt solid #333;
  padding: 0.3em 0.5em;
  vertical-align: bottom;
}

td {
  border-bottom: 0.5pt solid #ccc;
  padding: 0.3em 0.5em;
  vertical-align: top;
  text-align: left;
}

/* ============================================================
   SUPERSCRIPTS / SUBSCRIPTS
   ============================================================ */

sup, sub {
  vertical-align: baseline;
  position: relative;
  font-size: 0.75em;
  line-height: 0;
}

sup { top: -0.4em; }
sub { top: 0.4em; }

/* ============================================================
   LINKS
   ============================================================ */

a {
  color: inherit;
  text-decoration: none;
}

/* ============================================================
   MISCELLANEOUS
   ============================================================ */

hr {
  border: none;
  border-top: 0.5pt solid #666;
  margin: 1.5em auto;
  width: 2in;
}

pre, code {
  font-family: 'Courier New', Courier, monospace;
  font-size: 9pt;
  line-height: 1.4;
}

pre {
  white-space: pre-wrap;
  word-wrap: break-word;
  margin: 1em 0;
  padding: 0.5em 0;
  page-break-inside: avoid;
}

/* ============================================================
   VISUAL BREAK ELEMENTS
   These elements are intentionally empty in the source HTML.
   min-height ensures they occupy space in WeasyPrint; the
   pagedjs handler (pagedjs-handler.js) handles the same issue
   for the browser preview via a JS placeholder approach.
   ============================================================ */

[data-hederis-type="hblklinespace"] {
  min-height: 1.5em;
}

[data-hederis-type="hblkornspace"] {
  min-height: 2em;
  text-align: center;
}

[data-hederis-type="hblkseparator"] {
  min-height: 1.5em;
  text-align: center;
}
```

---

## CSS Reset

Always embed this in `base-reset`. It prevents browser defaults from interfering with the book layout.

```css
/* Eric Meyer Reset v2.0 + box-sizing */
html, body, div, span, applet, object, iframe,
h1, h2, h3, h4, h5, h6, p, blockquote, pre,
a, abbr, acronym, address, big, cite, code,
del, dfn, em, img, ins, kbd, q, s, samp,
small, strike, strong, sub, sup, tt, var,
b, u, i, center,
dl, dt, dd, ol, ul, li,
fieldset, form, label, legend,
table, caption, tbody, tfoot, thead, tr, th, td,
article, aside, canvas, details, embed,
figure, figcaption, footer, header, hgroup,
menu, nav, output, ruby, section, summary,
time, mark, audio, video {
  margin: 0;
  padding: 0;
  border: 0;
  font-size: 100%;
  font: inherit;
  vertical-align: baseline;
}
article, aside, details, figcaption, figure,
footer, header, hgroup, menu, nav, section {
  display: block;
}
blockquote, q {
  quotes: none;
}
blockquote:before, blockquote:after,
q:before, q:after {
  content: '';
  content: none;
}
table {
  border-collapse: collapse;
  border-spacing: 0;
}
*, *::before, *::after {
  box-sizing: border-box;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}
```

---

## CSS Translation Guide

Use this table to convert natural-language design instructions into CSS to add to `user-overrides`.

When changing `font-size`, always also update `line-height` proportionally (target ~1.4–1.5× font size in the same unit). When the user mentions a custom or Google Font, add an `@import url(...)` rule at the top of the CSS rules you generate.

### Typography

| User instruction | CSS to add to `user-overrides` |
|---|---|
| "make headings bigger" | `h1 { font-size: 24pt; } h2 { font-size: 16pt; } h3 { font-size: 13pt; }` |
| "make headings smaller" | `h1 { font-size: 16pt; } h2 { font-size: 12pt; } h3 { font-size: 11pt; }` |
| "larger body text" / "bigger font" | `body, p { font-size: 12pt; line-height: 18pt; }` |
| "smaller body text" | `body, p { font-size: 10pt; line-height: 15pt; }` |
| "more line spacing" / "more leading" / "more airy" | `body, p { line-height: 20pt; }` |
| "tighter line spacing" / "less leading" | `body, p { line-height: 14pt; }` |
| "use a sans-serif font" | `body, p, h1, h2, h3, h4, h5, h6 { font-family: 'Helvetica Neue', Arial, sans-serif; }` |
| "use [font name]" | `body, p { font-family: '[font name]', serif; } h1, h2, h3, h4, h5, h6 { font-family: '[font name]', serif; }` |
| "use a monospace / typewriter font" | `body, p { font-family: 'Courier New', Courier, monospace; }` |
| "turn off hyphenation" / "no hyphens" | `body, p { hyphens: none; -webkit-hyphens: none; }` |
| "left-align the text" / "ragged right" | `p { text-align: left; text-align-last: left; }` |
| "center body text" | `p { text-align: center; text-align-last: center; }` |
| "remove paragraph indents" | `p { text-indent: 0; }` |
| "add space between paragraphs instead of indent" | `p { text-indent: 0; margin-bottom: 0.75em; }` |
| "increase letter spacing" / "spread out" | `body, p { letter-spacing: 0.03em; }` |
| "small caps headings" | `h1, h2, h3 { font-variant: small-caps; letter-spacing: 0.05em; }` |
| "all caps headings" | `h1, h2, h3 { text-transform: uppercase; letter-spacing: 0.08em; }` |
| "center headings" | `h1, h2, h3 { text-align: center; }` |
| "left-align headings" | `h1, h2, h3 { text-align: left; }` |
| "make headings not bold" / "lighter headings" | `h1, h2, h3 { font-weight: normal; }` |
| "italic headings" | `h1, h2 { font-style: italic; }` |
| "drop cap on first paragraph" | `section > p:first-of-type::first-letter, article > p:first-of-type::first-letter { font-size: 3.5em; float: left; line-height: 0.75; margin: 0.1em 0.05em 0 0; font-weight: bold; }` |
| "move chapter title lower" / "more space before chapter title" | `h1 { margin-top: 3in; }` |
| "less space before chapter title" | `h1 { margin-top: 1in; }` |

### Page & Margins

| User instruction | CSS to add to `user-overrides` |
|---|---|
| "trade paperback / 6×9" | `@page { size: 6in 9in; }` |
| "letter size" / "8.5×11" | `@page { size: 8.5in 11in; }` |
| "A4 size" | `@page { size: 210mm 297mm; }` |
| "mass market paperback" / "4.25×7" | `@page { size: 4.25in 7in; }` |
| "digest size" / "5.5×8.5" | `@page { size: 5.5in 8.5in; }` |
| "square format" / "7×7" | `@page { size: 7in 7in; }` |
| "bigger margins" / "more white space" | `@page { margin: 1in; } @page :left { margin: 1in 1.25in 1in 1in; } @page :right { margin: 1in 1in 1in 1.25in; }` |
| "smaller margins" / "tighter" | `@page { margin: 0.5in; } @page :left { margin: 0.5in; } @page :right { margin: 0.5in; }` |
| "wider gutter" / "more binding margin" | `@page :left { margin-right: 1.1in; } @page :right { margin-left: 1.1in; }` |
| "chapters start on any page" / "no blank pages" | `section, article, [data-hederis-type^="hsec"] { page-break-before: always; }` |
| "chapters always start on the left" | `section, article { page-break-before: left; }` |
| "remove running headers" | `@page :left { @top-left { content: none; } } @page :right { @top-right { content: none; } }` |
| "remove page numbers" | `@page :left { @bottom-left { content: none; } } @page :right { @bottom-right { content: none; } }` |
| "move page numbers to top" | `@page :left { @bottom-left { content: none; } @top-left { content: counter(page); vertical-align: bottom; padding-bottom: 12pt; } } @page :right { @bottom-right { content: none; } @top-right { content: counter(page); vertical-align: bottom; padding-bottom: 12pt; } }` |
| "center the page number" | `@page :left { @bottom-left { content: none; } @bottom-center { content: counter(page); vertical-align: top; padding-top: 12pt; } } @page :right { @bottom-right { content: none; } @bottom-center { content: counter(page); vertical-align: top; padding-top: 12pt; } }` |
| "change running header to show [text]" | `@page :right { @top-right { content: '[text]'; } } @page :left { @top-left { content: '[text]'; } }` |
| "running header on both sides the same" | `@page :right { @top-right { content: string(chaptertitle); } } @page :left { @top-left { content: string(chaptertitle); } }` |
| "two columns" | `body { columns: 2; column-gap: 0.3in; }` |

### Color & Appearance

| User instruction | CSS to add to `user-overrides` |
|---|---|
| "dark mode" / "dark background" | `body { background-color: #1a1a1a; color: #e8e8e8; }` |
| "sepia / warm paper" | `body { background-color: #f5f0e8; color: #3a2a1a; }` |
| "light gray background" | `body { background-color: #f0f0f0; }` |
| "make headings [color]" | `h1, h2, h3 { color: [color]; }` |
| "colored links" | `a { color: #0056b3; text-decoration: underline; }` |
| "add a border around the page" | `@page { border: 1pt solid #999; padding: 0.1in; }` |
| "add a horizontal rule under chapter titles" | `h1 { border-bottom: 1pt solid black; padding-bottom: 0.75em; }` |
| "make blockquotes stand out" | `blockquote { border-left: 3pt solid #ccc; padding-left: 1em; font-style: italic; }` |

---

## Known Pitfalls

1. **`window.PagedConfig = { auto: false }` ordering**: This inline script MUST appear physically before the CDN `<script src>` tag in the HTML source. If it appears after (or is missing), pagedjs fires automatically at DOMContentLoaded before the config is set.

2. **Font loading**: Always trigger `.preview()` inside `document.fonts.ready.then(...)`, not on `DOMContentLoaded`. Pagedjs uses computed font metrics to calculate line break positions; running before fonts load causes incorrect line breaks and wrong page counts.

3. **`marks: crop cross`**: This CSS property renders printer's crop marks outside the page boundary. In a browser screen preview, these appear as unexplained lines or clipping. Always strip before embedding.

4. **Blank pages between chapters**: `page-break-before: right` forces each section to start on an odd-numbered (right-hand/recto) page. If the previous chapter ends on an odd page, pagedjs inserts a blank even page. This is correct book behavior. If the user is surprised by blank pages, explain this and offer to change to `page-break-before: always`.

5. **`text-align-last: justify` on split paragraphs**: The rule `p[data-split-to] { text-align-last: justify; }` is intentional. When pagedjs breaks a paragraph across a page boundary, the "continued" portion would otherwise have a ragged last line. This rule justifies it to match the rest of the paragraph. Do not remove.

6. **Local font files**: If the input HTML references local font files (e.g. `src: url('fonts/MyFont.woff2')`), those paths must be relative to the output HTML file. If you move the output file, the fonts may break. Absolute paths avoid this problem.

7. **Google Fonts**: To use a Google Font, add `@import url("https://fonts.googleapis.com/css2?family=FONT+NAME:ital,wght@0,400;0,700;1,400&display=swap");` as the first line of the CSS rules you add to `user-overrides`. Then reference the font in the `font-family` property.

8. **Slow render on long documents**: Pagedjs renders every page in the browser. Documents over ~200 pages may take 10–30 seconds to paginate. This is expected. The browser tab may appear unresponsive briefly — it will recover.
