---
name: book-epub-validate
description: >-
  Validates an EPUB file using EPUBCheck and writes a Markdown report to
  output/reports/epub-validation.md. Use after book-html-to-epub to check for
  EPUB 3 compliance errors before distribution. Takes output/book.epub as input.
---

# book-epub-validate

Runs EPUBCheck against `output/book.epub` and writes a structured validation
report to `output/reports/epub-validation.md`. The report lists all fatal
errors, errors, warnings, and usage notes with their locations and suggested
fixes. The script exits non-zero if the EPUB has any errors or fatal errors.

---

## Inputs

- `output/book.epub` — required. The EPUB file to validate, produced by
  `book-html-to-epub`.

## Outputs

- `output/reports/epub-validation.md` — Markdown report with validation
  status, EPUB metadata, and grouped lists of all issues with locations and
  suggestions.

## Dependencies

- `epubcheck`: install with `pip install epubcheck`
- **Java**: required by EPUBCheck. Install from https://adoptium.net/ or via
  your system package manager. Confirm with `java -version`.

---

## Steps

1. Parse and validate inputs (Step 1).
2. Run the validation script (Step 2).
3. Read and summarize the report (Step 3).
4. Advise on next steps based on the result (Step 4).

---

## Step 1: Parse and validate inputs

Arguments are passed as `$ARGUMENTS` (space-separated):

```
/book-epub-validate [output/book.epub] [output/reports/epub-validation.md]
```

Defaults when arguments are absent:
- `epub` → `output/book.epub`
- `report` → `output/reports/epub-validation.md`

Validation:
1. Confirm the EPUB file exists. If not, stop and tell the user to run
   `book-html-to-epub` first.
2. Confirm Java is available:
   ```bash
   java -version
   ```
   If this fails, stop and tell the user to install Java before continuing.

---

## Step 2: Run the validation script

```bash
python3 skills/book-epub-validate/scripts/validate_epub.py \
    <epub_path> <report_path>
```

The script exits with status 0 if the EPUB is valid (no fatal errors or errors),
and status 1 if any errors are found. Warnings and usage notes alone do not
cause a non-zero exit.

If the script fails to run at all (before validation), check:

| Error | Cause | Fix |
|---|---|---|
| `epubcheck is required` | Missing Python package | `pip install epubcheck` |
| `file not found: ...` | Wrong path | Recheck the epub path |
| Java not found / `JAVA_HOME` error | Java not installed or not on PATH | Install Java; see Dependencies above |

---

## Step 3: Read and summarize the report

After the script finishes, `Read` the generated report at the report path and
summarize the results for the user:

- State the overall **PASS** or **FAIL** status.
- Give the counts: fatal errors, errors, warnings, usage notes.
- For a **FAIL**: list each error and fatal error (id, location, message) so the
  user can see what needs fixing without opening the file.
- For a **PASS with warnings**: mention the warning count and note that warnings
  do not block distribution but may indicate accessibility or compatibility gaps.
- For a clean **PASS** (no warnings): confirm the EPUB is distribution-ready.

---

## Step 4: Advise on next steps

| Result | Advice |
|---|---|
| **PASS, no warnings** | EPUB is distribution-ready. Run `book-print-layout` → `book-html-to-pdf` for the print version if not done yet. |
| **PASS with warnings** | Optionally review warnings — they will not block most retailers but some (Apple Books) are stricter. |
| **FAIL** | Fix errors in `source/book.html` or `styles/epub.css`, then rerun `book-html-to-epub` and `book-epub-validate`. Do not hand-edit `output/book.epub`. |

---

## Common EPUBCheck errors and fixes

| Error ID | Meaning | Fix in source |
|---|---|---|
| `RSC-005` | XML/XHTML parse error in a content file | Fix malformed HTML in `source/book.html` and regenerate |
| `RSC-007` | Referenced resource missing from manifest | Add the missing image to `source/images/` and regenerate |
| `RSC-012` | `href` points to a resource not in the spine | Check internal link targets in `source/book.html` |
| `OPF-049` | Unique identifier mismatch in OPF | Check `isbn_epub` / `isbn_print` values in `source/metadata.yaml` |
| `NAV-001` | Navigation document issues | Regenerate; this usually indicates a build problem |
| `ACC-001`–`ACC-009` | Accessibility metadata missing or incomplete | The build script adds WCAG 2.0 Level A metadata; re-examine if these appear |
| `CSS-008` | Unknown CSS property | The property may not be in the EPUB 3 CSS profile; remove or prefix it in `styles/epub.css` |
| `HTM-004` | Duplicate `id` attribute | Find and deduplicate `id` values in `source/book.html` |
