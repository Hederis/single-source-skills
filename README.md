# single-source-skills

Agent Skills for a complete **single-source book publishing workflow**, from Hederis.

Give an AI agent a Word manuscript; get back a validated EPUB and a print-ready PDF,
both generated from one canonical DOCX/HTML source. Each stage of the workflow is a
separate skill, so you can run the whole pipeline or just the piece you need.

## Why single-source?

Traditional workflows maintain separate files for print and ebook, and corrections
have to be made twice (and drift apart). Here, the book lives in one HTML file that
follows a defined markup spec. Every output is generated from it, so a correction
made once shows up everywhere.

```
manuscript.docx
      │
      ▼
 book-docx-to-html ──► book-html-cleanup ──► source/book.html  (the single source)
                                                   │
                                  ┌────────────────┴────────────────┐
                                  ▼                                 ▼
                        book-html-to-epub                  book-print-layout
                                  │                                 │
                                  ▼                                 ▼
                        book-epub-validate                 book-html-to-pdf
                                  │                                 │
                                  ▼                                 ▼
                            book.epub                        book-print.pdf
```

## Skills

| Skill | What it does |
|---|---|
| `book-pipeline` | Runs the whole workflow end to end and explains how the stages connect |
| `book-html-spec` | Defines the canonical HTML markup every other skill reads and writes |
| `book-docx-to-html` | Converts a Word manuscript to draft HTML and extracts images |
| `book-html-cleanup` | Normalizes draft HTML to the spec and reports anything it couldn't fix |
| `book-metadata` | Collects title, contributors, identifiers and rights into `metadata.yaml` |
| `book-html-to-epub` | Builds an EPUB 3 file from the source HTML |
| `book-epub-validate` | Checks the EPUB with EPUBCheck and accessibility rules |
| `book-print-layout` | Work with your agent to layout your book and produce the print stylesheet: trim size, margins, running heads, breaks |
| `book-html-to-pdf` | Renders the print-ready PDF from the source HTML and print stylesheet |

## Installation

### As a Claude Code plugin

```
claude plugin marketplace add Hederis/single-source-skills
claude plugin install single-source-skills
```

### Manually (any agent that supports Agent Skills)

Copy the folders in `skills/` into your agent's skills directory, for example
`~/.claude/skills/` for Claude Code.

## Updating

### As a Claude Code plugin

```
/plugin update <plugin-name>
```

### Manually installed

Re-copy the updated folders from `skills/` over your existing installation:

```bash
cp -r skills/* ~/.claude/skills/
```

If you cloned the repo, pull first:

```bash
git pull
cp -r skills/* ~/.claude/skills/
```

## Usage

Put your manuscript in a project folder and ask your agent something like:

> Use book-pipeline to turn `manuscript/my-novel.docx` into an EPUB and a 6×9 print PDF.

Or run a single stage:

> Use book-html-to-epub to rebuild the EPUB from `source/book.html`.

The skills expect this project layout (they will create it if it's missing):

```
my-book/
├── manuscript/     # original .docx files (never modified)
├── source/         # book.html, images/, metadata.yaml
├── styles/         # epub.css, print.css
└── output/         # book.epub, book-print.pdf, reports/
```

## Contributing

See [`CLAUDE.md`](CLAUDE.md) for naming conventions, skill structure and the
handoff contract between stages; it doubles as the contributor guide. To add a
skill, start from [`templates/SKILL.template.md`](templates/SKILL.template.md).

## License

See [LICENSE](LICENSE).