#!/usr/bin/env python3
"""
Apply initial semantic type annotations to a flat book HTML document.

Usage:
    python3 annotate.py <input.html> <output.html>

Reads block elements from the input HTML and assigns a data-hederis-type to
each one based on (in priority order):
  1. Any existing valid Hederis type already on the element
  2. The data-src-style attribute (original DOCX paragraph style name)
  3. Text content patterns (section titles, datelines, ornaments, etc.)
  4. Style attribute heuristics (font size, weight, alignment)
  5. Position relative to previous element

Also:
  - Inserts section-marker <p> elements before likely section starts
  - Sets data-parent-style on elements that should be wrapped
  - Marks every auto-tagged element with data-auto-tagged="true"
  - Generates IDs for elements missing them
  - Tags common inline elements (em, strong, a, sup, sub)

The agent should review the output and correct misclassifications before
running restructure.py.
"""

import re
import sys
import random
import string
from collections import Counter
from pathlib import Path

try:
    from lxml import etree
except ImportError:
    sys.exit("Error: lxml is required. Install with: pip install lxml")


# ---------------------------------------------------------------------------
# Type tables
# ---------------------------------------------------------------------------

# Text patterns that reliably identify section types (checked against
# the first ≤100 characters of an element's text, case-insensitive).
SECTION_TEXT_PATTERNS = [
    (r'^half[\s\-]?title\s*(page)?$',               'hsechalftitlepage'),
    (r'^title\s*page$',                              'hsectitlepage'),
    (r'^copyright\b',                                'hseccopyrightpage'),
    (r'^(also\s+by|other\s+books\s+by|books\s+by)', 'hsecadcard'),
    (r'^dedication$',                                'hsecdedication'),
    (r'^foreword$',                                  'hsecforeword'),
    (r'^preface$',                                   'hsecpreface'),
    (r'^(table\s+of\s+)?contents$',                  'hsectoc'),
    (r'^introduction$',                              'hsecintroduction'),
    (r'^part\s+(one|two|three|four|five|six|seven|eight|nine|ten|\d+)\b', 'hsecpart'),
    (r'^(chapter|ch\.?)\s+\d+\b',                   'hsecchapter'),
    (r'^(one|two|three|four|five|six|seven|eight|nine|ten)$', 'hsecchapter'),
    (r'^epilogue$',                                  'hsecepilogue'),
    (r'^afterword$',                                 'hsecafterword'),
    (r'^conclusion$',                                'hsecconclusion'),
    (r'^appendix\b',                                 'hsecappendix'),
    (r'^(acknowledgm[ei]?n?t?s?|acknowledgements?)$', 'hsecacknowledgments'),
    (r'^glossary$',                                  'hsecglossary'),
    (r'^(bibliography|references|works\s+cited)$',  'hsecbibliography'),
    (r'^(end)?notes?$',                             'hsecendnotes'),
    (r'^index$',                                     'hsecindex'),
    (r'^colophon$',                                  'hseccolophon'),
    (r'^about\s+the\s+author',                       'hsecabouttheauthor'),
    (r'^interlude$',                                 'hsecinterlude'),
    (r'^prologue$',                                  'hsecchapter'),  # treat as chapter-like
]

# Source style name fragments → Hederis block type.
# Checked against the lowercased, whitespace-stripped data-src-style value.
STYLE_NAME_MAP = [
    (r'chaptertitle|chaptitle|chaptertit',   'hblkchaptitle'),
    (r'heading1|^h1$|^head1$',              'hblkchaptitle'),
    (r'heading2|^h2$|^head2$',             'hblksubhead'),
    (r'heading3|^h3$|^head3$',             'hblksubhead'),
    (r'subtitle|sub.title',                 'hblksubtitle'),
    (r'byline|authorname|author.name',      'hblkau'),
    (r'chapternum|chapnum|chap.number',     'hblknumber'),
    (r'extract|blockquote|pullquote',       'hblkquote'),
    (r'epigraph',                           'hblkquote'),   # parent-style: hwprepi
    (r'verse|poetry|poem',                  'hblkv'),       # parent-style: hwprpoetry
    (r'footnotetext|footnote.text',         'hblkfootnote'),
    (r'listbullet|bulletlist|list.bullet',  'hblkuli'),
    (r'listnum|numbered.list|list.number',  'hblkoli'),
    (r'imprint',                            'hblktitlepageimprint'),
    (r'publisher',                          'hblktitlepagepublisher'),
    (r'caption',                            'hblkcaption'),
    (r'codelisting|programlist|code.list',  'hblkcode'),  # parent-style: hwprliteral
    (r'ornament|ornam|dingbat',             'hblkornspace'),
    (r'separator|divider',                  'hblkseparator'),
    (r'attribution',                        'hblkattribution'),
]

# Elements that suggest a wrapper parent based on their type.
IMPLICIT_PARENT = {
    'hblkv':        'hwprpoetry',
    'hblkcode':     'hwprliteral',
}

INLINE_TAG_MAP = {
    'i': 'hspanem', 'em': 'hspanem',
    'b': 'hspanstrong', 'strong': 'hspanstrong',
    'a': 'hspana',
    'sup': 'hspansup', 'sub': 'hspansub',
    'abbr': 'hspanabbr',
}


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------

def gen_id(used: set) -> str:
    while True:
        new_id = "p" + "".join(random.choices(string.ascii_lowercase + string.digits, k=8))
        if new_id not in used:
            used.add(new_id)
            return new_id


def get_text(el) -> str:
    return "".join(el.itertext()).strip()


def extract_style_attrs(el) -> dict:
    """Return a dict of style key→value from data-styleprofile or inline style."""
    profile = el.get("data-styleprofile", "")
    if profile:
        result = {}
        for part in profile.split(";"):
            k, _, v = part.partition(":")
            if k.strip() and v.strip():
                result[k.strip()] = v.strip()
        return result
    style = el.get("style", "")
    result = {}
    for part in style.split(";"):
        k, _, v = part.partition(":")
        if k.strip() and v.strip():
            result[k.strip()] = v.strip()
    return result


def build_doc_context(elements: list) -> dict:
    """Find the most common value for each style attribute across all elements."""
    counters: dict = {}
    for el in elements:
        for k, v in extract_style_attrs(el).items():
            counters.setdefault(k, Counter())[v] += 1
    return {k: c.most_common(1)[0][0] for k, c in counters.items() if c}


def to_float(raw: str, fallback: float) -> float:
    m = re.search(r'[\d.]+', raw or "")
    return float(m.group()) if m else fallback


# ---------------------------------------------------------------------------
# Type detection
# ---------------------------------------------------------------------------

def detect_section_type(text: str) -> str | None:
    """Return a section htype if the text matches a known section heading."""
    if len(text) > 120:
        return None
    t = text.strip()
    for pattern, htype in SECTION_TEXT_PATTERNS:
        if re.search(pattern, t, re.IGNORECASE):
            return htype
    return None


def match_src_style(src_style: str) -> str | None:
    """Return a htype if the DOCX style name matches a known pattern."""
    if not src_style:
        return None
    normalized = re.sub(r'[\s_\-]', '', src_style).lower()
    for pattern, htype in STYLE_NAME_MAP:
        if re.search(pattern, normalized, re.IGNORECASE):
            return htype
    return None


def rank_type(el, style_attrs: dict, doc_ctx: dict, prev_type: str, text: str) -> tuple:
    """
    Score a paragraph against candidate types based on style and context.
    Returns (htype, suggested_parent_or_None).
    """
    n = len(text)

    # High-confidence text patterns that override style scoring.
    months = r'january|february|march|april|may|june|july|august|september|october|november|december'
    tl = text.lower().strip()
    if n == 0:
        return 'hblklinespace', None
    if re.match(r'^[*⁂✦•\-—_~]+$', text.strip()):
        return 'hblkornspace', None
    if re.match(r'^dear[\s,]', tl) and n < 70:
        return 'hblksalutation', None
    if re.search(months, tl) and n < 70 and not re.search(r'\.\.\.|…', text):
        return 'hblkdateline', None
    if re.match(r'^sincerely|^yours\s+truly|^warm\s+regards|^best\s+regards', tl) and n < 50:
        return 'hblkclosing', None
    if re.match(r'^p\.s\.', tl):
        return 'hblkpostscript', None
    if re.match(r'^chapter\s+\d+$', tl) or re.match(r'^(part|book)\s+\d+$', tl):
        return 'hblknumber', None

    # Style-attribute scoring.
    scores = {
        'hblkchaptitle': 0, 'hblksubtitle': 0, 'hblknumber': 0,
        'hblksubhead': 0, 'hblkau': 0, 'hblkquote': 0, 'hblkv': 0,
        'hblkp': 0,
    }

    body_sz = to_float(
        doc_ctx.get('data-rpr-sz') or doc_ctx.get('font-size', '12'), 12.0
    )
    el_sz_raw = style_attrs.get('data-rpr-sz') or style_attrs.get('font-size', '')
    el_sz = to_float(el_sz_raw, body_sz)

    if el_sz > body_sz * 1.5:
        scores['hblkchaptitle'] += 3
    elif el_sz > body_sz * 1.2:
        scores['hblksubtitle'] += 2
        scores['hblksubhead'] += 1

    is_bold = style_attrs.get('data-rpr-b', '') in ('true',) or \
              style_attrs.get('font-weight', '') in ('bold', '700', '800', '900')
    is_italic = style_attrs.get('data-rpr-i', '') in ('true',) or \
                style_attrs.get('font-style', '') == 'italic'

    if is_bold:
        scores['hblkchaptitle'] += 1
        scores['hblksubhead'] += 1
    if is_italic and not is_bold:
        scores['hblkquote'] += 1

    jc = style_attrs.get('data-ppr-jc', '') or style_attrs.get('text-align', '')
    if jc in ('center', 'right') and n < 100:
        scores['hblkchaptitle'] += 1
        scores['hblksubtitle'] += 1
        scores['hblkau'] += 1

    # Penalize title types for long text.
    if n > 100:
        scores['hblkchaptitle'] -= 2
        scores['hblksubtitle'] -= 2
        scores['hblkau'] -= 2

    # Context from previous element.
    if re.match(r'^hsec', prev_type or ''):
        scores['hblkchaptitle'] += 2
    elif prev_type == 'hblkchaptitle':
        scores['hblksubtitle'] += 2
        scores['hblkau'] += 1
    elif prev_type in ('hblksubtitle', 'hblkau'):
        scores['hblkau'] += 1

    # Class-name hints (from DOCX conversion or existing markup).
    cls = (el.get('class') or '').lower()
    if re.search(r'head', cls):
        scores['hblkchaptitle'] += 1
        scores['hblksubhead'] += 1
    if re.search(r'author|byline', cls):
        scores['hblkau'] += 3
    if re.search(r'subtitle', cls):
        scores['hblksubtitle'] += 3

    best = max(scores, key=scores.get)
    htype = best if scores[best] > 0 else 'hblkp'
    parent = IMPLICIT_PARENT.get(htype)
    return htype, parent


# ---------------------------------------------------------------------------
# Inline tagging
# ---------------------------------------------------------------------------

def tag_inlines(root):
    for tag, htype in INLINE_TAG_MAP.items():
        for el in root.findall(f'.//{tag}'):
            if not el.get('data-hederis-type'):
                el.set('data-hederis-type', htype)
                el.set('class', htype)
    for span in root.findall('.//span'):
        if not span.get('data-hederis-type'):
            cls = span.get('class', '')
            m = re.search(r'hspan\S+', cls)
            htype = m.group(0) if m else 'hspnspan'
            span.set('data-hederis-type', htype)
            if not m:
                span.set('class', htype)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def annotate(html_path: str, output_path: str):
    with open(html_path, 'rb') as f:
        content = f.read()

    parser = etree.HTMLParser(recover=True)
    tree = etree.fromstring(content, parser)
    body = tree.find('.//body')
    if body is None:
        sys.exit("Error: no <body> element found in input HTML")

    # Collect all block-level elements for style profiling.
    block_tags = {'p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6'}
    all_blocks = [el for el in body.iter() if el.tag in block_tags]

    doc_ctx = build_doc_context(all_blocks)

    # Build the used-ID set before generating new ones.
    used_ids: set = {el.get('id') for el in body.iter() if el.get('id')}

    # Collect section markers to insert after the main loop.
    markers_to_insert = []  # list of (insert_before_element, htype)
    sections_found = []

    prev_type = ''

    for para in all_blocks:
        existing = para.get('data-hederis-type', '').strip()

        # Keep existing valid Hederis types unchanged.
        if re.match(r'^(hsec|hwpr|hblk|hspan)', existing) and existing not in ('hblkp', 'hblkpa'):
            if not para.get('id'):
                para.set('id', gen_id(used_ids))
            if not para.get('class'):
                para.set('class', existing)
            prev_type = existing
            continue

        # Generate a missing ID.
        if not para.get('id'):
            para.set('id', gen_id(used_ids))

        text = get_text(para)

        # --- Priority 1: src-style name matching ---
        src_style = para.get('data-src-style', '')
        mapped = match_src_style(src_style)
        if mapped:
            htype = mapped
            parent = IMPLICIT_PARENT.get(htype)
            # Epigraph src-style → extract parent (agent will distinguish epi vs. ext)
            if 'epigraph' in src_style.lower():
                parent = 'hwprepi'
            para.set('data-hederis-type', htype)
            para.set('class', htype)
            if parent:
                para.set('data-parent-style', parent)
            para.set('data-auto-tagged', 'true')
            prev_type = htype
            continue

        # --- Priority 2: Section heading detection ---
        section_type = detect_section_type(text)
        if section_type:
            markers_to_insert.append((para, section_type))
            sections_found.append((section_type, text[:70]))
            # The paragraph itself becomes the section title block.
            htype = 'hblkchaptitle'
            para.set('data-hederis-type', htype)
            para.set('class', htype)
            para.set('data-auto-tagged', 'true')
            prev_type = section_type   # so the next el sees a section as predecessor
            continue

        # --- Priority 3: Style attribute heuristics ---
        style_attrs = extract_style_attrs(para)
        htype, parent = rank_type(para, style_attrs, doc_ctx, prev_type, text)

        para.set('data-hederis-type', htype)
        para.set('class', htype)
        if parent:
            para.set('data-parent-style', parent)
        para.set('data-auto-tagged', 'true')
        prev_type = htype

    # Insert section markers (after the loop to avoid iterator mutation).
    for target, section_type in markers_to_insert:
        parent_el = target.getparent()
        if parent_el is None:
            continue
        siblings = list(parent_el)
        idx = siblings.index(target)
        marker = etree.Element('p')
        marker.set('data-hederis-type', section_type)
        marker.set('class', section_type)
        marker.set('id', gen_id(used_ids))
        marker.set('data-auto-tagged', 'true')
        parent_el.insert(idx, marker)

    tag_inlines(tree)

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text(
        etree.tostring(tree, encoding='unicode', method='html'),
        encoding='utf-8',
    )

    total_auto = sum(1 for el in body.iter() if el.get('data-auto-tagged'))
    print(f"Annotated: {len(all_blocks)} block elements ({total_auto} auto-tagged)")
    print(f"Detected {len(sections_found)} section boundaries:")
    for stype, text in sections_found:
        print(f"  {stype}: \"{text}\"")
    print(f"Output written to: {output_path}")
    print("Review the output — correct any section types and block types before running restructure.py")


def main():
    if len(sys.argv) < 3:
        print("Usage: annotate.py <input.html> <output.html>", file=sys.stderr)
        sys.exit(1)
    html_in, html_out = sys.argv[1], sys.argv[2]
    if not Path(html_in).exists():
        sys.exit(f"Error: file not found: {html_in}")
    annotate(html_in, html_out)


if __name__ == '__main__':
    main()
