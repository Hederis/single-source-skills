---
name: book-html-spec
description: >-
  Canonical specification for book source HTML used across the Hederis
  single-source publishing pipeline. Read this skill to understand, produce,
  or validate source/book.html. Every other pipeline skill checks its HTML
  output against this spec. Use when you need to know what valid book HTML
  looks like, what element types are available, or how to fix malformed
  source HTML. This skill has no pipeline stage of its own; it is a shared
  reference that all other skills depend on.
---

# Book HTML Specification

`source/book.html` is the single source of truth for a book's content. It is
a semantically tagged HTML file in which every element carries a Hederis type
identifier. All output formats (EPUB, PDF) are generated from this file; it is
never hand-edited to fix output problems. Every element's type drives both its
CSS styling and how downstream skills transform it, so correct tagging is
essential.

---

## Document root

The source file is a complete HTML document. Sections are the direct children
of `<body>`; nothing else sits at that level.

```html
<html>
  <body>
    <section data-type="titlepage" class="hsectitlepage"
             data-hederis-type="hsectitlepage" id="UNIQUEID">
      ...
    </section>
    <!-- more top-level sections -->
  </body>
</html>
```

---

## Required attributes

Every element — section, wrapper, block, or inline — must carry all three:

| Attribute | Value | Notes |
|---|---|---|
| `data-hederis-type` | Full type or variant name | Canonical semantic identifier |
| `class` | Same value as `data-hederis-type` | Must match; drives CSS |
| `id` | Unique alphanumeric string | 8–10 chars; unique across the document |

Sections and many wrappers additionally carry:

| Attribute | Value | Notes |
|---|---|---|
| `data-type` | Short type label (see tables) | Semantic role, used by EPUB and PDF builds |
| `role` | DPUB-ARIA role (see tables) | Add when listed; omit otherwise |

---

## Element categories

There are four categories: **sections**, **wrappers**, **blocks**, and **inlines**.
Sections contain wrappers and blocks. Wrappers contain blocks (and sometimes
other wrappers). Blocks contain inlines and text. Inlines appear inside blocks.

### Sections

Sections are the top-level containers for book parts. Each is a direct child
of `<body>`. Use the HTML element shown; do not substitute `<div>` for
`<section>` except where `<div>` is listed.

| Hederis type | HTML element | `data-type` | ARIA `role` | Description |
|---|---|---|---|---|
| `hsechalftitlepage` | `section` | `halftitlepage` | — | Half title page |
| `hsectitlepage` | `section` | `titlepage` | — | Title page |
| `hseccopyrightpage` | `section` | `copyright-page` | — | Copyright page |
| `hsecdedication` | `section` | `dedication` | `doc-dedication` | Dedication |
| `hsecadcard` | `section` | `adcard` | — | Ad card / Also-by page |
| `hsecepigraph` | `section` | `epigraph` | — | Opening epigraph section |
| `hsecforeword` | `section` | `foreword` | `doc-foreword` | Foreword |
| `hsecpreface` | `section` | `preface` | `doc-preface` | Preface |
| `hsectoc` | `nav` | `toc` | `doc-toc` | Table of contents |
| `hsecintroduction` | `section` | `introduction` | `doc-introduction` | Introduction |
| `hsecpart` | `div` | `part` | `doc-part` | Part divider |
| `hsecinterlude` | `section` | `interlude` | `doc-chapter` | Interlude |
| `hsecchapter` | `section` | `chapter` | `doc-chapter` | Chapter |
| `hsecappendix` | `section` | `appendix` | `doc-appendix` | Appendix |
| `hsecconclusion` | `section` | `conclusion` | `doc-conclusion` | Conclusion |
| `hsecafterword` | `section` | `afterword` | `doc-afterword` | Afterword |
| `hsecacknowledgments` | `section` | `acknowledgments` | `doc-acknowledgments` | Acknowledgements |
| `hsecglossary` | `section` | `glossary` | `doc-glossary` | Glossary |
| `hsecbibliography` | `section` | `bibliography` | `doc-bibliography` | Bibliography |
| `hsecendnotes` | `section` | `endnotes` | `doc-endnotes` | Endnotes |
| `hsecindex` | `section` | `index` | `doc-index` | Index |
| `hseccolophon` | `section` | `colophon` | `doc-colophon` | Colophon |
| `hsecabouttheauthor` | `section` | `about-the-author` | — | About the Author |

The `data-type` value is the section class name with the `hsec` prefix removed.
Where an ARIA role is listed, add `role="<value>"` to the element.

---

### Wrappers

Wrappers group related blocks within a section. They are nested inside a
section, never directly in `<body>`.

**Structural subsections**

| Hederis type | HTML element | `data-type` | Description |
|---|---|---|---|
| `hwprsubsection` | `section` | `subsection` | Generic subsection |
| `hwprsect1`–`hwprsect9` | `section` | `sect1`–`sect9` | Numbered section levels |

**Callouts and asides**

| Hederis type | HTML element | `data-type` | Additional | Description |
|---|---|---|---|---|
| `hwprsidebar` | `aside` | `sidebar` | — | Sidebar |
| `hwprbox` | `aside` | `sidebar` | `class` also includes `box` | Box |
| `hwprnote` | `div` | `note` | `role="note"` | Note |

**Quotation containers**

| Hederis type | HTML element | `class` also includes | Description |
|---|---|---|---|
| `hwprepi` | `blockquote` | `epigraph` | Epigraph |
| `hwprext` | `blockquote` | `extract` | Block extract / pull quote |
| `hwprletter` | `blockquote` | `letter` | Letter / correspondence |
| `hwprpoetry` | `div` | `poetry` | Poetry / verse |

**Code and examples**

| Hederis type | HTML element | `data-type` | `role` | Description |
|---|---|---|---|---|
| `hwprliteral` | `div` | `programlisting` | `doc-example` | Code block |
| `hwprexample` | `div` | `example` | `doc-example` | Formal example |

**Figure**

| Hederis type | HTML element | Description |
|---|---|---|
| `hwprfig` | `figure` | Figure (image + caption + optional source) |

**Lists** (see [Special structures](#special-structures) for nesting rules)

| Hederis type | HTML element | Description |
|---|---|---|
| `hwprnumlist` | `ol` | Numbered list |
| `hwprbulletlist` | `ul` | Bulleted list |
| `hwprsimplelist` | `ul` | Simple (plain, unstyled) list |
| `hwprdeflist` | `dl` | Definition list |

**Tables** (see [Special structures](#special-structures) for nesting rules)

| Hederis type | HTML element | Description |
|---|---|---|
| `hwprtablecontainer` | `div` | Outer table container (holds table + caption) |
| `hwprtable` | `table` | Table element |
| `hwprtr` | `tr` | Table row |
| `hwprtd` | `td` | Table cell |

**Footnotes and endnotes** (see [Special structures](#special-structures))

| Hederis type | HTML element | `data-type` | Additional | Description |
|---|---|---|---|---|
| `hwprfootnote` | `span` | `footnote` | — | Inline footnote container |
| `hwprendnote` | `span` | `endnote` | `role="doc-endnote"` | Inline endnote container |

---

### Blocks

Blocks are paragraph-level elements inside sections or wrappers.

**Headings**

| Hederis type | HTML element | Description |
|---|---|---|
| `hblkchaptitle` | `h1` | Chapter/section title |
| `hblktitle` | `h1` | Wrapper title (inside sidebar, box, etc.) |
| `hblksubtitle` | `h2` | Subtitle (`role="doc-subtitle"`) |
| `hblknumber` | `p` | Chapter/section/wrapper number |
| `hblklevel1heading`–`hblklevel5heading` | `p` | In-text heading levels 1–5 |
| `hblkh1` | `p` | Generic heading |
| `hblksubhead` | `p` | Generic subheading |

**Paragraphs**

| Hederis type | HTML element | Description |
|---|---|---|
| `hblkp` | `p` | Plain text paragraph |
| `hblkp1` | `p` | First paragraph (typically no indent) |
| `hblkpcont` | `p` | Continuation paragraph |
| `hblkv` | `p` | Verse/poetry line |
| `hblkquote` | `p` | Quoted paragraph (not inside a wrapper) |
| `hblkcode` | `p` | Code line (use inside `hwprliteral`) |
| `hblkdialogue` | `p` | Dialogue paragraph |
| `hblkspeaker` | `p` | Speaker name in dialogue |

**Figures and media**

| Hederis type | HTML element | Description |
|---|---|---|
| `hblkimg` | `img` | Image (`src` = filename relative to `source/images/`) |
| `hblkcaption` | `p` | Caption for a figure or table |
| `hblksource` | `p` | Image credit / source line |

**Attribution and separators**

| Hederis type | HTML element | Description |
|---|---|---|
| `hblkattribution` | `p` | Quote attribution (`data-type="attribution"`) |
| `hblkattributioncont` | `p` | Attribution continuation (`data-type="attribution"`) |
| `hblklinespace` | `p` | Blank line space (`role="separator"`) |
| `hblkornspace` | `p` | Ornamental space (`role="separator"`) |
| `hblkseparator` | `p` | Generic section separator (`role="separator"`) |

**TOC entries** (inside `hsectoc`)

| Hederis type | HTML element | Description |
|---|---|---|
| `hblktocFM` | `p` | TOC entry — frontmatter |
| `hblktocChap` | `p` | TOC entry — chapter |
| `hblktocPart` | `p` | TOC entry — part |
| `hblktocBM` | `p` | TOC entry — backmatter |

**Contributor / titlepage**

| Hederis type | HTML element | Description |
|---|---|---|
| `hblkau` | `p` | Author name |
| `hblkcontributor` | `p` | Contributor name |
| `hblktitlepageimprint` | `p` | Imprint name |
| `hblktitlepagepublisher` | `p` | Publisher name |

**List items** (see [Special structures](#special-structures))

| Hederis type | HTML element | Description |
|---|---|---|
| `hblkoli` | `li` | Numbered list item |
| `hblkuli` | `li` | Bulleted list item |
| `hblklip` | `p` | List item paragraph (direct child of `li`) |
| `hblklicont` | `p` | List item continuation paragraph |

**Definition list items** (see [Special structures](#special-structures))

| Hederis type | HTML element | Description |
|---|---|---|
| `hblkdefterm` | `dt` | Definition term |
| `hblkdefinition` | `dd` | Definition body |
| `hblkdefinitionp` | `p` | Additional definition paragraph |
| `hblkdefinitioncont` | `p` | Definition continuation |

**Letter / correspondence**

| Hederis type | HTML element | Description |
|---|---|---|
| `hblkdateline` | `p` | Date line |
| `hblksalutation` | `p` | Salutation ("Dear …") |
| `hblklocation` | `p` | Location line |
| `hblkaddress` | `p` | Mailing address |
| `hblksig` | `p` | Signature |
| `hblkclosing` | `p` | Closing ("Yours truly, …") |
| `hblkpostscript` | `p` | Postscript |

**Notes** (inside footnote/endnote wrappers)

| Hederis type | HTML element | Description |
|---|---|---|
| `hblkfootnote` | `span` | Footnote text (child of `hwprfootnote`) |
| `hblkendnote` | `span` | Endnote text (child of `hwprendnote`) |

---

### Inlines

Inlines appear inside block elements.

| Hederis type | HTML element | Description |
|---|---|---|
| `hspanem` | `em` | Italic / emphasis |
| `hspanstrong` | `strong` | Bold / strong |
| `hspansup` | `sup` | Superscript |
| `hspansub` | `sub` | Subscript |
| `hspana` | `a` | Hyperlink (`href` required) |
| `hspanimg` | `img` | Inline image |
| `hspansmallcaps` | `span` | Small caps |
| `hspanunderline` | `span` | Underline |
| `hspanabbr` | `span` | Abbreviation |
| `hspannoteref` | `span` | Note reference marker |
| `hspannotemarker` | `span` | Note marker (in note text) |
| `hspannotecall` | `span` | Note call (in running text) |
| `hspankeyphrase` | `span` | Key phrase |
| `hspanloosen` | `span` | Tracking/spacing: loosen |
| `hspantighten` | `span` | Tracking/spacing: tighten |
| `hspanbrafter` | `span` | Forced line break after |
| `hspanpagebrafter` | `span` | Forced page break after |
| `hspanforcedbreak` | `span` | Forced break |
| `hspnspan` | `span` | Plain span (no semantic meaning) |
| `hspanfolio` | `span` | Folio / running head reference |
| `hspanintro` | `span` | Introductory text span |
| `hspannumber` | `span` | Number span |
| `hspaninlinepi` | `span` | Inline processing instruction |

---

## Special structures

### Lists

```html
<ol class="hwprnumlist" data-hederis-type="hwprnumlist" id="...">
  <li class="hblkoli" data-hederis-type="hblkoli" id="...">
    <p class="hblklip" data-hederis-type="hblklip" id="...">Item text</p>
    <!-- nested sub-list goes here, if needed -->
  </li>
</ol>
```

Nested lists go inside the `<li>`, after the `hblklip` paragraph. Use
numbered variant suffixes for nesting levels (see [Style variants](#style-variants)):
`hblkoli1`/`hblkuli1` at level 1, `hblkoli2`/`hblkuli2` at level 2, etc.

### Definition lists

```html
<dl class="hwprdeflist" data-hederis-type="hwprdeflist" id="...">
  <dt class="hblkdefterm" data-hederis-type="hblkdefterm" id="...">Term</dt>
  <dd class="hblkdefinition" data-hederis-type="hblkdefinition" id="...">
    <p class="hblkdefinition" data-hederis-type="hblkdefinition" id="...">
      Definition text
    </p>
  </dd>
</dl>
```

### Tables

```html
<div class="hwprtablecontainer" data-hederis-type="hwprtablecontainer"
     role="table" id="...">
  <table class="hwprtable" data-hederis-type="hwprtable" id="...">
    <tr class="hwprtr" data-hederis-type="hwprtr" id="...">
      <td class="hwprtd" data-hederis-type="hwprtd" id="...">
        <p class="hblkp" data-hederis-type="hblkp" id="...">Cell text</p>
      </td>
    </tr>
  </table>
  <p class="hblkcaption" data-hederis-type="hblkcaption" id="...">Caption</p>
</div>
```

### Footnotes and endnotes

Footnotes and endnotes are stored inline at the point where they are
referenced in the running text, as nested `<span>` elements:

```html
<p class="hblkp" data-hederis-type="hblkp" id="...">
  Body text.<span class="hwprfootnote" data-hederis-type="hwprfootnote"
                   data-type="footnote" id="...">
    <span class="hblkfootnote" data-hederis-type="hblkfootnote" id="...">
      Footnote text here.
    </span>
  </span>
</p>
```

Endnotes follow the same pattern using `hwprendnote` / `hblkendnote` with
`data-type="endnote"` and `role="doc-endnote"`.

---

## Style variants

Base types define semantic meaning and HTML element mapping. Users and
conversion tools can create **style variants** by appending a suffix to a
base type name. Variants inherit their base type's HTML element and category.

**Letter suffix** — user-defined presentation variant:
- `hblkp` → `hblkpa`, `hblkpb` (variants of a plain paragraph)
- `hwprepi` → `hwprepia`, `hwprepib` (variants of an epigraph)
- `hwprbox` → `hwprboxa`, `hwprboxb`

**Number suffix** — nesting or hierarchy level:
- `hblkoli` → `hblkoli1`, `hblkoli2` (list item at nesting level 1, 2)
- `hblkuli` → `hblkuli1`, `hblkuli2`

**Hyphenated forms** — some types use hyphens in their `data-type` value,
and their class names may follow either convention:
- `hseccopyrightpage` and `hseccopyright-page` are equivalent
- `hsecabouttheauthor` and `hsecabout-the-author` are equivalent

When an agent encounters an unrecognised type, strip numeric/letter suffixes
and hyphens to find the base type, then apply its element and attributes. If
still unrecognised, use the category default: `<p>` for blocks, `<span>` for
inlines, `<section>` for sections.

---

## Validation checklist

When checking `source/book.html` for spec conformance:

1. **Root** — file has `<html><body>`; sections are the only direct children of body.
2. **Required attributes** — every element has `data-hederis-type`, `class`, and `id`.
3. **Attribute match** — `class` and `data-hederis-type` have the same value on every element.
4. **Unique IDs** — no two elements share an `id`.
5. **Valid types** — each `data-hederis-type` is a known base type or a recognisable variant of one.
6. **Nesting** — blocks and inlines are not direct children of body; sections are not nested inside blocks.
7. **Lists** — every `ol`/`ul` contains only `li` children; every `li` contains at least one paragraph block.
8. **Tables** — `table` → `tr` → `td` → block; no raw text directly in `tr` or `td`.
9. **Images** — `hblkimg` elements have a `src` attribute pointing to a file in `source/images/`.
10. **Notes** — `hwprfootnote`/`hwprendnote` wrappers each contain exactly one `hblkfootnote`/`hblkendnote` span.

---

## References

- [`references/types.json`](references/types.json): full type taxonomy — machine-readable map of all Hederis type identifiers to human-readable labels; read when you need to enumerate or look up all types.
- [`references/structure.json`](references/structure.json): element hierarchy — HTML element mappings, allowed parents/children, text permissions for each type; read when you need to know what element a type maps to or what nesting is valid.
- [`references/sample.html`](references/sample.html): complete worked example — a full book in canonical HTML covering all major element types including nested lists, tables, footnotes, letters, epigraphs, and poetry.
- [`references/tag_manuscript.py`](references/tag_manuscript.py): reference auto-tagging algorithm — read when you need to understand how paragraph style attributes (font size, weight, alignment, etc.) are ranked to assign types automatically.
