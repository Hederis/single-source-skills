---
name: book-docx-to-html
description: >-
  Converts one or more DOCX manuscript files from manuscript/ into a draft
  source/book.html and extracts images to source/images/. Use as the first
  step in the pipeline when the user has a Word document or set of Word
  documents to publish. The output is a flat HTML file that is not yet
  spec-conformant — run book-html-cleanup after this skill.
---

# book-docx-to-html

Converts `manuscript/*.docx` to a draft `source/book.html` using
[Mammoth](https://github.com/mwilliamson/python-mammoth). Each DOCX paragraph
style name is preserved as the element's `class` and `data-src-style` attribute.
Formatting properties (bold, italic, font size, alignment) from the DOCX style
definitions are written as a `data-styleprofile` attribute, which `book-html-cleanup`
uses to auto-assign semantic types.

If the manuscript directory contains multiple DOCX files, they are converted in
alphabetical filename order and concatenated into one document.

---

## Inputs

- `manuscript/` — required. Contains one or more `.docx` files. These files
  are never modified.

## Outputs

- `source/book.html` — draft flat HTML. Each paragraph is a `<p>` element
  with `class`, `data-src-style`, and (where available) `data-styleprofile`
  attributes. Table and figure elements carry initial `data-hederis-type`
  attributes. The document is **not** spec-conformant yet.
- `source/images/` — images extracted from the DOCX(s), named
  `image001.jpg`, `image002.png`, etc. Referenced in the HTML as
  `images/<filename>`.

## Dependencies

- `mammoth`: install with `pip install mammoth`
- `lxml`: install with `pip install lxml`

---

## Steps

1. Parse inputs (Step 1).
2. Run the conversion script (Step 2).
3. Review warnings and the output (Step 3).
4. Hand off to book-html-cleanup (Step 4).

---

## Step 1: Parse and validate inputs

Arguments are passed as `$ARGUMENTS` (space-separated):

```
/book-docx-to-html [manuscript/] [source/]
```

Defaults when arguments are absent:
- `input` → `manuscript/`
- `output` → `source/`

Validation:
1. Confirm the input path exists.
2. If it is a directory, confirm it contains at least one `.docx` file.
   List the files found and confirm the order (alphabetical) with the user
   if there are multiple files — the order determines the chapter sequence.
3. If it is a single file, confirm it ends in `.docx`.
4. Confirm the output directory path is writable (or will be created).

---

## Step 2: Run the conversion script

```bash
python3 skills/book-docx-to-html/scripts/convert.py \
    <input_path> <source_dir>
```

The script prints a summary to stdout including:
- Number of DOCX files converted
- Number of paragraphs extracted
- Number of images extracted
- Number of Mammoth warnings

If the script exits with a non-zero status, capture and display the full
stderr output. Common causes:

| Error | Cause | Fix |
|---|---|---|
| `mammoth is required` | Missing dependency | `pip install mammoth` |
| `no .docx files found` | Wrong directory | Check the manuscript path |
| `Bad zip file` | DOCX is corrupt or is not a real DOCX | Verify the file opens in Word |

---

## Step 3: Review warnings and output

After the script finishes, do the following:

### 3a. Report Mammoth warnings to the user

Mammoth warns when it encounters DOCX features it cannot convert — complex
fields, embedded objects, password-protected content, etc. Paste any warnings
to the user and note which are likely to need manual attention.

Warnings that are **usually safe to ignore**:
- "Unrecognised paragraph style" — the paragraph will be a plain `<p>` with the style name as class; book-html-cleanup will handle it
- "Unrecognised character style" — inline text will be unstyled

Warnings that **may need attention**:
- Anything mentioning "image" or "object" — check that images landed in `source/images/`
- "Could not load numbering" — list structure may be lost; check the output for lists

### 3b. Spot-check the output HTML

Read the first 3000 characters of `source/book.html`. Confirm:
- The file is not empty
- It contains `<p>` elements with `class` attributes that look like DOCX style names
- If there are images in the manuscript, there are `<img>` elements with `src="images/..."` paths

If the file is empty or malformed, re-run with a different DOCX file to rule out a corrupt input.

---

## Step 4: Hand off

Tell the user:
- How many paragraphs and images were extracted
- That the HTML is a rough draft and is not yet spec-conformant
- That the next step is `book-html-cleanup`, which will assign semantic types and structure the document

---

## Edge cases

- **Multiple DOCX files**: Files are merged in alphabetical order. If the
  ordering is wrong (e.g., `chapter10.docx` sorts before `chapter2.docx`),
  ask the user to rename files with zero-padded numbers (`chapter02.docx`,
  `chapter10.docx`) before running.
- **DOCX with existing Hederis styles**: If the author's template uses Hederis
  style names (`hblkchaptitle`, `hwprepi`, etc.), the class attributes on the
  output will already be correct Hederis types. `book-html-cleanup` will
  preserve them.
- **DOCX with section breaks**: Mammoth converts page breaks to `<p>` elements.
  `book-html-cleanup/annotate.py` will detect section headings and insert
  proper section markers; it does not rely on page breaks.
- **Footnotes**: Mammoth converts footnote references to superscript links and
  appends footnote text at the end of the document body. `book-html-cleanup`
  will need to reconcile them.
- **Tracked changes**: Mammoth accepts the final (accepted) state of tracked
  changes. If the user wants to accept or reject changes first, they should do
  that in Word before converting.
- **Images not extracted**: If `source/images/` is empty after conversion,
  the DOCX may use linked (not embedded) images. Tell the user to embed the
  images in Word (`Edit Links → Break Link`) and re-convert.

---

## References

- [`../book-html-spec/SKILL.md`](../book-html-spec/SKILL.md): read when you
  need to understand what `source/book.html` must look like after
  `book-html-cleanup` has processed the output from this skill.
- [`../book-html-cleanup/SKILL.md`](../book-html-cleanup/SKILL.md): the next
  pipeline stage — transforms this draft output into spec-conformant HTML.
