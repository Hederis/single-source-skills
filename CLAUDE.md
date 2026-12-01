# CLAUDE.md

Instructions for Claude Code when working in this repository.

## What this repo is

An open source collection of **Agent Skills** that let an AI agent run a complete
**single-source book publishing workflow**: a manuscript goes in as a Word file and
comes out as a validated EPUB and a print-ready PDF, all built from one canonical
HTML source. Maintained by Hederis.

Each skill covers one stage of the workflow. One orchestrator skill
(`book-pipeline`) describes how the stages fit together.

## The single-source principle

Everything in this repo serves one rule: **there is exactly one source of truth for
a book's content, and it is HTML that conforms to the spec in `book-html-spec`.**

- Every output format (EPUB, PDF, and any added later) is *generated* from that
  source. Outputs are never hand-edited.
- Content fixes go into the source HTML, then outputs are regenerated.
- Format-specific presentation lives in stylesheets and build settings, not in the
  content markup.
- If a skill needs markup the spec doesn't define, change the spec first (in
  `skills/book-html-spec/`), then the skill. Never invent ad hoc classes or
  elements inside one conversion skill.

## Repository layout

```
.
├── CLAUDE.md                     # this file
├── README.md                     # human-facing overview
├── LICENSE
├── .claude-plugin/plugin.json    # lets users install the repo as a Claude Code plugin
├── skills/                       # every folder here is one skill
│   ├── book-pipeline/            # orchestrator: stage order and handoffs
│   ├── book-html-spec/           # the canonical source markup (shared reference)
│   ├── book-docx-to-html/
│   ├── book-html-cleanup/
│   ├── book-metadata/
│   ├── book-html-to-epub/
│   ├── book-epub-validate/
│   ├── book-print-layout/
│   └── book-html-to-pdf/
├── templates/
│   └── SKILL.template.md         # copy this to start a new skill
├── examples/
│   └── sample-manuscript/        # a small .docx used to test the whole pipeline
└── tests/                        # end-to-end and per-skill checks
```

Only skill folders go in `skills/`. Anything placed there is treated as a skill by
agents that load this repo, so templates, drafts and scratch work live elsewhere.

### Inside a skill folder

```
skills/book-html-to-epub/
├── SKILL.md          # required: frontmatter + instructions
├── scripts/          # optional: executable helpers the skill tells the agent to run
├── references/       # optional: longer docs loaded only when needed
└── assets/           # optional: templates, CSS, fonts, sample files used in output
```

## Conventions for skills

### Naming
- Every skill name starts with the prefix `book-`. The prefix keeps the set grouped
  and stops collisions with generic `docx`, `pdf` or `html` skills users may
  already have installed.
- Conversion skills are named `book-<source>-to-<target>` (`book-html-to-epub`).
  Other stages use a plain noun or noun phrase (`book-print-layout`, `book-metadata`).
- Names use lowercase letters, digits and hyphens only, max 64 characters.
- The folder name and the `name` field in the frontmatter must match exactly.

### Frontmatter
Every `SKILL.md` starts with:

```yaml
---
name: book-html-to-epub
description: >-
  Builds an EPUB 3 file from book source HTML that follows the book-html-spec.
  Use when the user wants an ebook, an .epub, or to package a manuscript for
  ebook retailers after the source HTML has been cleaned up.
---
```

- `name` and `description` are required. Keep `description` under 1024 characters.
- The description decides when an agent picks the skill, so it must say **what the
  skill takes in, what it produces, and when to use it**. Name the file formats
  explicitly. Mention the preceding stage if the skill depends on one.

### Body
- Write instructions for an agent, in the imperative: what to check, what to run,
  what to produce, how to verify it.
- Keep `SKILL.md` under about 500 lines. Move long material (full spec tables,
  vendor requirements, edge-case catalogs) into `references/` and link to it from
  `SKILL.md` with a sentence saying when to read it.
- Put deterministic work (zipping an EPUB, running a validator, transforming XML)
  in `scripts/`, not in prose the agent has to reimplement each time.
- Refer to the markup spec by linking to `../book-html-spec/SKILL.md` or its
  references. Do not copy spec content into other skills.
- Each skill must work on its own when its inputs exist, so a user can run one stage
  without the orchestrator.

### Scripts
- Prefer widely available, open source tools, and state each dependency and its
  install command at the top of the skill's `SKILL.md`.
- Scripts take input and output paths as arguments, never hard-coded paths.
- Scripts exit non-zero on failure and print a short, readable error.
- Never let a script modify files in `manuscript/` (see below).

## Book project layout (what the skills operate on)

All skills assume the book being produced is organized like this. Keep this
contract stable; if it changes, update every affected skill and `book-pipeline`
in the same change.

```
my-book/
├── manuscript/          # the author's original .docx files: read-only input
├── source/
│   ├── book.html        # the single source, conforming to book-html-spec
│   ├── images/
│   └── metadata.yaml    # title, contributors, identifiers, language, rights
├── styles/
│   ├── epub.css
│   └── print.css
└── output/
    ├── book.epub
    ├── book-print.pdf
    └── reports/         # validation and cleanup reports
```

## Pipeline stages and handoffs

| Stage | Skill | Reads | Writes |
|---|---|---|---|
| 1 | `book-docx-to-html` | `manuscript/*.docx` | draft `source/book.html`, `source/images/` |
| 2 | `book-html-cleanup` | draft `source/book.html` | spec-conformant `source/book.html`, `output/reports/cleanup.md` |
| 3 | `book-metadata` | user input, `source/book.html` | `source/metadata.yaml` |
| 4 | `book-html-to-epub` | `source/`, `styles/epub.css` | `output/book.epub` |
| 5 | `book-epub-validate` | `output/book.epub` | `output/reports/epub-validation.md` |
| 6 | `book-print-layout` | `source/book.html`, user specs (trim, margins) | `styles/print.css` |
| 7 | `book-html-to-pdf` | `source/`, `styles/print.css` | `output/book-print.pdf` |

`book-html-spec` has no stage of its own; every other skill depends on it.
Stages 4–5 and 6–7 are independent of each other and can run in either order once
stages 1–3 are done.

When you change what a stage reads or writes, update this table, the
`book-pipeline` skill, and the README together.

## Adding a new skill

1. Copy `templates/SKILL.template.md` to `skills/book-<name>/SKILL.md`.
2. Fill in the frontmatter following the conventions above.
3. Write the body; add `scripts/` and `references/` only if needed.
4. If the skill introduces a new stage, add it to the pipeline table here, to
   `skills/book-pipeline/SKILL.md`, and to the skill list in `README.md`.
5. Run it against `examples/sample-manuscript/` and add or update a test in `tests/`.

## Testing

- `examples/sample-manuscript/` must exercise the hard cases: footnotes, nested
  lists, tables, images with captions, epigraphs, block quotes, poetry, front and
  back matter, and non-ASCII text.
- A change to any skill is done when the full pipeline still runs on the sample
  manuscript, the EPUB passes EPUBCheck with no errors, and the PDF opens with the
  expected trim size and page count range.

## Things not to do

- Don't hand-edit anything in `output/` to fix a problem; fix the source or the
  skill and regenerate.
- Don't put format-specific hacks into `source/book.html`.
- Don't add skills without the `book-` prefix.
- Don't add non-skill folders under `skills/`.
- Don't include brand names, logos or sample text you don't have the rights to in
  `examples/` or `assets/`.