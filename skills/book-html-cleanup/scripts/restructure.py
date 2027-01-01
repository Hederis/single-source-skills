#!/usr/bin/env python3
"""
Restructure an annotated flat book HTML document into the spec-conformant
nested section > wrapper > block hierarchy.

Usage:
    python3 restructure.py <annotated.html> <output/book.html>

Expects the annotated HTML produced (and agent-reviewed) by annotate.py.
Every block element must already have a data-hederis-type attribute.

What this script does:
  1. Flattens the body to a list of typed elements.
  2. Splits into sections at every element whose data-hederis-type starts
     with "hsec".
  3. Within each section, groups consecutive elements that share a
     data-parent-style value, or that are paired by hwpr*start / hwpr*end
     markers, into wrapper elements.
  4. List items (hblkoli / hblkuli / hblkdefterm) that have no explicit
     wrapper parent are automatically wrapped in the appropriate list element.
  5. Applies the correct HTML element for every type (h1 for hblkchaptitle,
     section for hsecchapter, blockquote for hwprepi, etc.).
  6. Adds class, data-type, and role attributes per the book-html-spec.
  7. Generates IDs for any element still missing one.
  8. Writes a complete <html><body>…</body></html> document.
"""

import re
import sys
import random
import string
from copy import deepcopy
from pathlib import Path

try:
    from lxml import etree
except ImportError:
    sys.exit("Error: lxml is required. Install with: pip install lxml")


# ---------------------------------------------------------------------------
# Spec tables: hederis type → (html_tag, data-type_value, aria_role)
# A None value means: do not add that attribute.
# ---------------------------------------------------------------------------

SECTIONS = {
    'hsechalftitlepage':  ('section', 'halftitlepage',   None),
    'hsectitlepage':      ('section', 'titlepage',        None),
    'hseccopyrightpage':  ('section', 'copyright-page',   None),
    'hsecdedication':     ('section', 'dedication',       'doc-dedication'),
    'hsecadcard':         ('section', 'adcard',           None),
    'hsecepigraph':       ('section', 'epigraph',         None),
    'hsecforeword':       ('section', 'foreword',         'doc-foreword'),
    'hsecpreface':        ('section', 'preface',          'doc-preface'),
    'hsectoc':            ('nav',     'toc',              'doc-toc'),
    'hsecintroduction':   ('section', 'introduction',     'doc-introduction'),
    'hsecpart':           ('div',     'part',             'doc-part'),
    'hsecinterlude':      ('section', 'interlude',        'doc-chapter'),
    'hsecchapter':        ('section', 'chapter',          'doc-chapter'),
    'hsecepilogue':       ('section', 'epilogue',         'doc-epilogue'),
    'hsecafterword':      ('section', 'afterword',        'doc-afterword'),
    'hsecconclusion':     ('section', 'conclusion',       'doc-conclusion'),
    'hsecappendix':       ('section', 'appendix',         'doc-appendix'),
    'hsecacknowledgments':('section', 'acknowledgments',  'doc-acknowledgments'),
    'hsecglossary':       ('section', 'glossary',         'doc-glossary'),
    'hsecbibliography':   ('section', 'bibliography',     'doc-bibliography'),
    'hsecendnotes':       ('section', 'endnotes',         'doc-endnotes'),
    'hsecindex':          ('section', 'index',            'doc-index'),
    'hseccolophon':       ('section', 'colophon',         'doc-colophon'),
    'hsecabouttheauthor': ('section', 'about-the-author', None),
}

WRAPPERS = {
    'hwprsubsection':    ('section',    'subsection',     None),
    'hwprsect1':         ('section',    'sect1',          None),
    'hwprsect2':         ('section',    'sect2',          None),
    'hwprsect3':         ('section',    'sect3',          None),
    'hwprsect4':         ('section',    'sect4',          None),
    'hwprsidebar':       ('aside',      'sidebar',        None),
    'hwprbox':           ('aside',      'sidebar',        None),
    'hwprnote':          ('div',        'note',           'note'),
    'hwprepi':           ('blockquote', None,             None),
    'hwprext':           ('blockquote', None,             None),
    'hwprletter':        ('blockquote', None,             None),
    'hwprpoetry':        ('div',        None,             None),
    'hwprliteral':       ('div',        'programlisting', 'doc-example'),
    'hwprexample':       ('div',        'example',        'doc-example'),
    'hwprfig':           ('figure',     None,             None),
    'hwprnumlist':       ('ol',         None,             None),
    'hwprbulletlist':    ('ul',         None,             None),
    'hwprsimplelist':    ('ul',         None,             None),
    'hwprdeflist':       ('dl',         None,             None),
    'hwprtablecontainer':('div',        None,             'table'),
    'hwprtable':         ('table',      None,             None),
    'hwprtr':            ('tr',         None,             None),
    'hwprtd':            ('td',         None,             None),
    'hwprfootnote':      ('span',       'footnote',       None),
    'hwprendnote':       ('span',       'endnote',        'doc-endnote'),
}

# Extra classes added to certain wrapper types alongside data-hederis-type.
WRAPPER_EXTRA_CLASS = {
    'hwprbox':    'box',
    'hwprepi':    'epigraph',
    'hwprext':    'extract',
    'hwprletter': 'letter',
    'hwprpoetry': 'poetry',
}

BLOCKS = {
    'hblkchaptitle':      'h1',
    'hblktitle':          'h1',
    'hblksubtitle':       'h2',
    'hblknumber':         'p',
    'hblklevel1heading':  'p',
    'hblklevel2heading':  'p',
    'hblklevel3heading':  'p',
    'hblklevel4heading':  'p',
    'hblklevel5heading':  'p',
    'hblkh1':             'p',
    'hblksubhead':        'p',
    'hblkp':              'p',
    'hblkp1':             'p',
    'hblkpcont':          'p',
    'hblkv':              'p',
    'hblkquote':          'p',
    'hblkcode':           'p',
    'hblkdialogue':       'p',
    'hblkspeaker':        'p',
    'hblkimg':            'img',
    'hblkcaption':        'p',
    'hblksource':         'p',
    'hblkattribution':    'p',
    'hblkattributioncont':'p',
    'hblklinespace':      'p',
    'hblkornspace':       'p',
    'hblkseparator':      'p',
    'hblktocFM':          'p',
    'hblktocChap':        'p',
    'hblktocPart':        'p',
    'hblktocBM':          'p',
    'hblkau':             'p',
    'hblkcontributor':    'p',
    'hblktitlepageimprint':  'p',
    'hblktitlepagepublisher':'p',
    'hblkoli':            'li',
    'hblkuli':            'li',
    'hblklip':            'p',
    'hblklicont':         'p',
    'hblkdefterm':        'dt',
    'hblkdefinition':     'dd',
    'hblkdefinitionp':    'p',
    'hblkdefinitioncont': 'p',
    'hblkdateline':       'p',
    'hblksalutation':     'p',
    'hblklocation':       'p',
    'hblkaddress':        'p',
    'hblksig':            'p',
    'hblkclosing':        'p',
    'hblkpostscript':     'p',
    'hblkfootnote':       'span',
    'hblkendnote':        'span',
    'hblktype':           'p',
}

# Block types that need a specific data-type or role attribute.
BLOCK_ATTRS = {
    'hblksubtitle':      (None, 'doc-subtitle'),
    'hblkattribution':   ('attribution', None),
    'hblkattributioncont':('attribution', None),
    'hblklinespace':     (None, 'separator'),
    'hblkornspace':      (None, 'separator'),
    'hblkseparator':     (None, 'separator'),
    'hblkfootnote':      ('footnote', None),
    'hblkendnote':       ('endnote', None),
}

# List item types that must be auto-wrapped if they appear without a wrapper.
AUTO_WRAP = {
    'hblkoli':    'hwprnumlist',
    'hblkuli':    'hwprbulletlist',
    'hblkdefterm':'hwprdeflist',
    'hblkdefinition': 'hwprdeflist',
}


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------

# Attributes handled explicitly by build_element or that are only valid on
# specific inline elements (href/name/target on <a>) — never copy these to
# the output block element wholesale.
_SKIP_ATTRS = {
    'id', 'class', 'data-hederis-type', 'role', 'data-type',
    'data-auto-tagged', 'data-parent-style', 'data-src-style',
    'data-styleprofile', 'data-pairid',
    # anchor-only attributes that are invalid on block elements
    'href', 'name', 'target', 'rel',
}

# Block-level type prefixes — only these are seeded into used_ids so that
# inline anchor IDs (hspana, hspansup …) don't reserve IDs up front.
_BLOCK_PREFIXES = ('hblk', 'hsec', 'hwpr')


def gen_id(used: set) -> str:
    while True:
        new_id = "p" + "".join(random.choices(string.ascii_lowercase + string.digits, k=8))
        if new_id not in used:
            used.add(new_id)
            return new_id


def _dedup_child_ids(el, used_ids: set) -> None:
    """Rename any id on a copied inline subtree that would duplicate an id
    already in used_ids.  The first occurrence of each id is kept; subsequent
    occurrences receive a fresh generated id."""
    for child in el.iter():
        if child is el:
            continue
        child_id = child.get('id')
        if not child_id:
            continue
        if child_id in used_ids:
            child.set('id', gen_id(used_ids))
        else:
            used_ids.add(child_id)


def get_base_type(htype: str) -> str:
    """Strip letter/number variant suffixes to find the canonical base type."""
    # Try the full type first.
    for table in (SECTIONS, WRAPPERS, BLOCKS):
        if htype in table:
            return htype
    # Strip a trailing letter suffix (hblkpa → hblkp, hwprboxa → hwprbox).
    stripped = re.sub(r'[a-z]$', '', htype)
    for table in (SECTIONS, WRAPPERS, BLOCKS):
        if stripped in table:
            return stripped
    # Strip a trailing digit suffix (hblkoli1 → hblkoli), but only if the
    # numbered form isn't itself a known wrapper (hwprsect1 is legitimate).
    if stripped not in WRAPPERS:
        stripped2 = re.sub(r'\d+$', '', stripped)
        for table in (SECTIONS, WRAPPERS, BLOCKS):
            if stripped2 in table:
                return stripped2
    return htype


def html_tag_for(htype: str) -> str:
    base = get_base_type(htype)
    if base in SECTIONS:
        return SECTIONS[base][0]
    if base in WRAPPERS:
        return WRAPPERS[base][0]
    if base in BLOCKS:
        return BLOCKS[base]
    if htype.startswith('hsec'):
        return 'section'
    if htype.startswith('hwpr'):
        return 'div'
    return 'p'


def build_element(htype: str, source_el, used_ids: set) -> etree._Element:
    """Create the output element for a given hederis type, copying content."""
    tag = html_tag_for(htype)
    base = get_base_type(htype)

    el = etree.Element(tag)
    el.set('data-hederis-type', htype)

    # Build class value (may include extra class for some wrapper types).
    extra = WRAPPER_EXTRA_CLASS.get(base, '')
    el.set('class', (htype + ' ' + extra).strip() if extra else htype)

    # data-type
    dt = None
    if base in SECTIONS:
        dt = SECTIONS[base][1]
    elif base in WRAPPERS:
        dt = WRAPPERS[base][1]
    elif base in BLOCK_ATTRS:
        dt = BLOCK_ATTRS[base][0]
    if dt:
        el.set('data-type', dt)

    # role
    role = None
    if base in SECTIONS:
        role = SECTIONS[base][2]
    elif base in WRAPPERS:
        role = WRAPPERS[base][2]
    elif base in BLOCK_ATTRS:
        role = BLOCK_ATTRS[base][1]
    if role:
        el.set('role', role)

    # ID — regenerate unconditionally if already taken, so no two output
    # elements share an id even when the source had collisions.
    el_id = (source_el.get('id') if source_el is not None else None) or gen_id(used_ids)
    if el_id in used_ids:
        el_id = gen_id(used_ids)
    used_ids.add(el_id)
    el.set('id', el_id)

    # Copy text content and child elements from source (preserve inlines).
    if source_el is not None:
        el.text = source_el.text
        for child in source_el:
            el.append(deepcopy(child))
        # Copy all remaining attributes (src, alt, lang, …) so that elements
        # like <img> keep their semantic attributes.  Anchor-only attributes
        # (href, name, target, rel) are excluded by _SKIP_ATTRS so they don't
        # end up on block elements like <p> or <section>.
        for attr in source_el.attrib:
            if attr not in _SKIP_ATTRS:
                el.set(attr, source_el.get(attr))
        # Deduplicate ids on copied inline children — the first occurrence of
        # each id wins; any repeat gets a fresh generated id.
        _dedup_child_ids(el, used_ids)

    return el


# ---------------------------------------------------------------------------
# Flattening and grouping
# ---------------------------------------------------------------------------

def _transfer_container_ids(body) -> None:
    """Move IDs from non-typed wrapper elements (e.g. <li id="footnote-1">) to
    their first typed descendant so the ID survives restructuring.

    Only replaces auto-generated IDs (pattern: p + 8 lowercase/digit chars) on
    the target element, not intentional IDs like '_Toc…' or 'footnote-ref-1'.
    """
    for el in body.iter():
        if el.get('data-hederis-type'):
            continue
        el_id = el.get('id', '')
        if not el_id:
            continue
        for desc in el.iter():
            if desc is el:
                continue
            if desc.get('data-hederis-type', ''):
                existing = desc.get('id', '')
                if not existing or re.fullmatch(r'p[a-z0-9]{8}', existing):
                    desc.set('id', el_id)
                    del el.attrib['id']
                break


def flatten_body(body) -> list:
    """Return a flat list of all typed block/section elements from body, in document order."""
    skip_tags = {'html', 'head', 'body', 'script', 'style', 'meta', 'link'}
    result = []

    def walk(node):
        htype = node.get('data-hederis-type', '')
        if htype:
            # Inline elements (hspan*) are content inside blocks, not blocks
            # themselves. build_element copies them via deepcopy, so they must
            # not appear separately in the flat list or they'll be emitted twice.
            if not re.match(r'^hspan', htype):
                result.append(node)
            # Stop descending into any typed element. For hblk/hspan this
            # prevents inline children from being extracted as top-level items.
            # For hsec/hwpr this avoids re-adding nested blocks from
            # pre-structured input (they'll be re-nested by build_section).
            return
        for child in node:
            if child.tag not in skip_tags and callable(child.tag):
                continue
            walk(child)

    for child in body:
        walk(child)
    return result


def split_into_sections(flat: list) -> list:
    """
    Split the flat list into sections.
    Returns a list of dicts: {'marker': el_or_None, 'children': [el, ...]}
    """
    sections = []
    current = {'marker': None, 'children': []}

    for el in flat:
        htype = el.get('data-hederis-type', '')
        if re.match(r'^hsec', htype):
            if current['marker'] is not None or current['children']:
                sections.append(current)
            current = {'marker': el, 'children': []}
        else:
            current['children'].append(el)

    if current['marker'] is not None or current['children']:
        sections.append(current)

    # If there are orphan blocks before the first section marker, wrap them
    # in a generic chapter section so nothing is lost.
    if sections and sections[0]['marker'] is None and sections[0]['children']:
        placeholder = etree.Element('p')
        placeholder.set('data-hederis-type', 'hsecchapter')
        sections[0]['marker'] = placeholder

    return sections


def group_wrappers(children: list) -> list:
    """
    Within a section's child list, group elements into wrapper groups.

    Returns a list of items, each being either:
      - an lxml element (a standalone block), or
      - a dict {'wrapper_type': str, 'children': [el, ...]}

    Grouping rules (applied in order):
      1. hwpr*start ... hwpr*end explicit pairs
      2. Consecutive elements sharing the same data-parent-style
      3. Consecutive list items (hblkoli / hblkuli / hblkdefterm) that have
         no explicit parent
    """
    result = []
    i = 0
    while i < len(children):
        el = children[i]
        htype = el.get('data-hederis-type', '')

        # --- Rule 1: explicit start marker ---
        if re.search(r'start$', htype) and htype.startswith('hwpr'):
            wrapper_base = re.sub(r'start$', '', htype)
            pair_id = el.get('data-pairid', '')
            group = []
            i += 1
            while i < len(children):
                inner = children[i]
                inner_type = inner.get('data-hederis-type', '')
                if (inner_type == wrapper_base + 'end' and
                        inner.get('data-pairid', '') == pair_id):
                    i += 1
                    break
                group.append(inner)
                i += 1
            result.append({'wrapper_type': wrapper_base, 'children': group})
            continue

        # --- Rule 2: data-parent-style grouping ---
        parent_style = el.get('data-parent-style', '')
        if parent_style and parent_style.startswith('hwpr'):
            group = [el]
            i += 1
            while i < len(children):
                nxt = children[i]
                if nxt.get('data-parent-style', '') == parent_style:
                    group.append(nxt)
                    i += 1
                else:
                    break
            result.append({'wrapper_type': parent_style, 'children': group})
            continue

        # --- Rule 3: auto-wrap list items ---
        auto_wrapper = AUTO_WRAP.get(get_base_type(htype))
        if auto_wrapper and not el.get('data-parent-style'):
            group = [el]
            i += 1
            while i < len(children):
                nxt = children[i]
                nxt_base = get_base_type(nxt.get('data-hederis-type', ''))
                if AUTO_WRAP.get(nxt_base) == auto_wrapper and not nxt.get('data-parent-style'):
                    group.append(nxt)
                    i += 1
                else:
                    break
            result.append({'wrapper_type': auto_wrapper, 'children': group})
            continue

        result.append(el)
        i += 1

    return result


# ---------------------------------------------------------------------------
# Tree construction
# ---------------------------------------------------------------------------

def build_wrapper(wrapper_type: str, children: list, used_ids: set) -> etree._Element:
    wrapper = build_element(wrapper_type, None, used_ids)
    for child in children:
        child_htype = child.get('data-hederis-type', 'hblkp')
        child_el = build_element(child_htype, child, used_ids)
        wrapper.append(child_el)
    return wrapper


def build_section(section_data: dict, used_ids: set) -> etree._Element:
    marker = section_data['marker']
    htype = marker.get('data-hederis-type', 'hsecchapter') if marker is not None else 'hsecchapter'
    section_el = build_element(htype, marker, used_ids)

    grouped = group_wrappers(section_data['children'])

    for item in grouped:
        if isinstance(item, dict):
            wrapper_el = build_wrapper(item['wrapper_type'], item['children'], used_ids)
            section_el.append(wrapper_el)
        else:
            child_htype = item.get('data-hederis-type', 'hblkp')
            child_el = build_element(child_htype, item, used_ids)
            section_el.append(child_el)

    return section_el


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def restructure(html_path: str, output_path: str):
    with open(html_path, 'rb') as f:
        content = f.read()

    parser = etree.HTMLParser(recover=True)
    tree = etree.fromstring(content, parser)
    body = tree.find('.//body')
    if body is None:
        sys.exit("Error: no <body> element found")

    _transfer_container_ids(body)
    flat = flatten_body(body)
    if not flat:
        sys.exit("Error: no typed elements found — run annotate.py first")

    # Start with an empty id set.  IDs are claimed on a first-come-first-served
    # basis as build_element and _dedup_child_ids process elements.  Pre-seeding
    # from body.iter() caused false positives: an element's own source id was
    # already in the set when build_element processed it, forcing an unnecessary
    # rename and breaking all links that pointed to that id.
    used_ids: set = set()

    sections = split_into_sections(flat)

    # Build new body content.
    new_body = etree.Element('body')
    for sec_data in sections:
        section_el = build_section(sec_data, used_ids)
        new_body.append(section_el)

    # Build the output HTML document.
    html_el = etree.Element('html')
    head_el = etree.Element('head')
    meta = etree.SubElement(head_el, 'meta')
    meta.set('charset', 'utf-8')
    # Preserve any <style> or <link> from the original head.
    orig_head = tree.find('.//head')
    if orig_head is not None:
        for child in orig_head:
            if child.tag in ('style', 'link', 'title'):
                head_el.append(deepcopy(child))
    html_el.append(head_el)
    html_el.append(new_body)

    out_str = '<!DOCTYPE html>\n' + etree.tostring(html_el, encoding='unicode', method='html')

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text(out_str, encoding='utf-8')

    n_sections = len(sections)
    n_blocks = sum(1 for el in new_body.iter() if el.get('data-hederis-type', '').startswith('hblk'))
    print(f"Restructured: {n_sections} section(s), {n_blocks} block elements")
    print(f"Output written to: {output_path}")


def main():
    if len(sys.argv) < 3:
        print("Usage: restructure.py <annotated.html> <output/book.html>", file=sys.stderr)
        sys.exit(1)
    html_in, html_out = sys.argv[1], sys.argv[2]
    if not Path(html_in).exists():
        sys.exit(f"Error: file not found: {html_in}")
    restructure(html_in, html_out)


if __name__ == '__main__':
    main()
