---
name: book-metadata
description: >-
  Collects book metadata from the user and writes source/metadata.yaml.
  Reads source/book.html to pre-fill the title and any other extractable
  fields, then asks the user to confirm or supply the rest. Use when the user
  needs to create or update the metadata file before running book-html-to-epub.
  Run after book-html-cleanup has produced source/book.html.
---

# book-metadata

Produces `source/metadata.yaml` by extracting what it can from
`source/book.html` and gathering the rest interactively. The file is consumed
by `book-html-to-epub` and can be updated at any time by running this skill
again.

No external tools or scripts are required.

---

## Inputs

- `source/book.html` — required. Used to pre-fill title and other fields.
  Run `book-html-cleanup` first if it has not been produced yet.
- `source/metadata.yaml` — optional. If it already exists, its current values
  are used as defaults and the user is offered a chance to update them.

## Outputs

- `source/metadata.yaml` — the finished metadata file, ready for
  `book-html-to-epub`.

---

## Steps

1. Parse inputs (Step 1).
2. Extract metadata from the HTML (Step 2).
3. If a metadata.yaml already exists, load it (Step 3).
4. Present the draft to the user and gather missing fields (Step 4).
5. Write `source/metadata.yaml` (Step 5).

---

## Step 1: Parse and validate inputs

Arguments are passed as `$ARGUMENTS` (space-separated):

```
/book-metadata [source/book.html] [source/metadata.yaml]
```

Defaults:
- `INPUT_HTML` → `source/book.html`
- `METADATA_PATH` → `source/metadata.yaml`

Parsing rules:
1. The first token ending in `.html` is `INPUT_HTML`; the first ending in
   `.yaml` or `.yml` is `METADATA_PATH`.
2. Confirm `INPUT_HTML` exists. If not, stop and tell the user to run
   `book-html-cleanup` first.

---

## Step 2: Extract metadata from the HTML

Run the following to extract candidate values:

```bash
python3 - <<'EOF'
import sys, re

html = open("INPUT_HTML").read()

# Title: prefer <title> tag, fall back to first <h1>
title_match = re.search(r'<title[^>]*>([^<]+)</title>', html, re.IGNORECASE)
title = title_match.group(1).strip() if title_match else None

if not title:
    h1_match = re.search(r'<h1[^>]*>([^<]+)</h1>', html, re.IGNORECASE)
    title = h1_match.group(1).strip() if h1_match else None

# Author from <meta name="author">
author_match = re.search(r'<meta\s[^>]*name=["\']author["\'][^>]*content=["\'](.*?)["\']',
                         html, re.IGNORECASE)
if not author_match:
    author_match = re.search(r'<meta\s[^>]*content=["\'](.*?)["\'][^>]*name=["\']author["\']',
                             html, re.IGNORECASE)
author = author_match.group(1).strip() if author_match else None

# Language from <html lang="...">
lang_match = re.search(r'<html[^>]+lang=["\']([^"\']+)["\']', html, re.IGNORECASE)
language = lang_match.group(1).strip() if lang_match else None

print(f"TITLE={title or ''}")
print(f"AUTHOR={author or ''}")
print(f"LANGUAGE={language or ''}")
EOF
```

Replace `INPUT_HTML` with the actual resolved path. Parse the output lines
into `extracted_title`, `extracted_author`, `extracted_language`.

---

## Step 3: Load existing metadata.yaml (if present)

If `METADATA_PATH` already exists:

1. Read the file.
2. Parse it as YAML (using Python's `yaml.safe_load` if needed, or by reading
   it directly).
3. Use its values as the starting point for the draft in Step 4. The user is
   updating, not creating from scratch.

If the file does not exist, start with an empty draft.

---

## Step 4: Interactive metadata session

Build a draft metadata dict from the best available values (existing YAML
takes precedence over HTML-extracted values, which take precedence over
empty). Then present it to the user and ask for confirmation or additions.

### Opening message

Tell the user:

> Here's what I found — I'll ask about anything that's missing or unclear.
>
> ```yaml
> title: "<extracted_title or current value or REQUIRED>"
> language: <extracted_language or current value or "en (default)">
> contributors:
>   - name: "<extracted_author or current value or REQUIRED>"
>     role: aut
> isbn_epub: "<current value or leave blank to auto-generate>"
> isbn_print: "<current value or leave blank>"
> publisher: "<current value or leave blank>"
> rights: "<current value or leave blank>"
> ```
>
> Does this look right? Tell me what to change, fill in anything marked
> REQUIRED, or say "done" to save.

### Required fields

The following must be non-empty before writing:
- `title`
- At least one contributor with a `name`

If either is missing or is the placeholder string `"REQUIRED"`, do not write
the file — ask the user for those values first.

### Interactive loop

For each user message, do one of the following:

**"done" / "save" / "that's right" / "looks good"**: proceed to Step 5.

**A correction or addition** (e.g., "the author is Jane Smith",
"add an editor: Bob Jones", "ISBN is 9780000000001", "language is French"):
- Update the draft dict accordingly.
- Show the updated YAML block.
- Confirm the change in one line, e.g., "Updated author to Jane Smith."

**"add another contributor"** / "there's also a translator" / etc.:
- Append to the `contributors` list.
- Show the full updated list.

**"what roles are available?" / "what's the code for editor?"**:
Show the **MARC Relator Reference** table at the bottom of this skill.

**Any other question**: answer it, then return the user's attention to the
draft.

### Formatting rules for the YAML

- `title` and contributor `name` values: always quote with double quotes.
- `language`: use BCP 47 language tags (e.g., `en`, `fr`, `de`, `zh-TW`).
  If the user gives a full language name, convert it (e.g., "French" → `fr`).
- `isbn_epub` and `isbn_print`: store as quoted strings to prevent YAML from
  interpreting leading zeros or hyphens as numbers.
- `rights`: a single string; quote it.
- Omit any field the user has not provided. Do not write empty strings or
  `null` values.

---

## Step 5: Write source/metadata.yaml

Build the final YAML string using this exact structure (omitting any field
that has no value):

```yaml
title: "TITLE"
language: LANGUAGE
contributors:
  - name: "NAME"
    role: ROLE
isbn_epub: "ISBN_EPUB"
isbn_print: "ISBN_PRINT"
publisher: "PUBLISHER"
rights: "RIGHTS"
```

For multiple contributors, repeat the `- name: / role:` block.

Write the file to `METADATA_PATH` using the Write tool.

Then tell the user:
- The file was written to `METADATA_PATH`
- The next step is `book-html-to-epub` to build the EPUB, or they can re-run
  this skill at any time to update the metadata

---

## MARC Relator Reference

Common roles for book contributors. Use the three-letter code in `role`.

| Code | Role |
|---|---|
| `aut` | Author |
| `edt` | Editor |
| `ill` | Illustrator |
| `trl` | Translator |
| `pht` | Photographer |
| `fwd` | Writer of foreword |
| `aft` | Writer of afterword |
| `int` | Writer of introduction |
| `ann` | Annotator |
| `com` | Compiler |
| `nrt` | Narrator (for audio editions) |
| `pbl` | Publisher |

If the user's role is not in this list, accept any valid
[MARC relator code](https://www.loc.gov/marc/relators/relaterm.html) the user
provides.
