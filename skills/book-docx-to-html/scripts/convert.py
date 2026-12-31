#!/usr/bin/env python3
"""
Convert one or more DOCX manuscript files to flat book HTML.

Usage:
    python3 convert.py <manuscript.docx> <source/>
    python3 convert.py <manuscript/>    <source/>

If the first argument is a directory, all .docx files in it are converted in
alphabetical order and their bodies are concatenated into one document.

Outputs:
    source/book.html    — flat HTML, one block element per paragraph/heading,
                          with class and data-src-style set to the DOCX paragraph
                          style ID, and data-styleprofile containing formatting
                          attributes for use by book-html-cleanup/annotate.py
    source/images/      — extracted images, referenced as images/<filename>

The HTML is not spec-conformant yet — run book-html-cleanup after this skill.
"""

import re
import sys
import shutil
import zipfile
import random
import string
from pathlib import Path
from lxml import etree

try:
    import mammoth
except ImportError:
    sys.exit("Error: mammoth is required. Install with: pip install mammoth")


# ---------------------------------------------------------------------------
# DOCX XML helpers
# ---------------------------------------------------------------------------

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'


def w(tag: str) -> str:
    return f'{{{W}}}{tag}'


def _text(el) -> str:
    return el.get(w('val'), '') if el is not None else ''


def sanitize_id(raw: str) -> str:
    """Turn a DOCX style ID or name into a valid CSS class name."""
    s = re.sub(r'[^a-zA-Z0-9_-]', '', raw)
    if s and s[0].isdigit():
        s = 'style_' + s
    return s or 'unknown'


# ---------------------------------------------------------------------------
# Style extraction
# ---------------------------------------------------------------------------

def parse_styles(docx_path: str) -> tuple:
    """
    Read word/styles.xml from the DOCX zip.

    Returns:
        id_to_name:    {style_id: display_name}      — for mammoth style map
        id_to_profile: {style_id: {attr: value, …}}  — for data-styleprofile
    """
    id_to_name: dict = {}
    id_to_profile: dict = {}

    try:
        with zipfile.ZipFile(docx_path) as z:
            with z.open('word/styles.xml') as f:
                tree = etree.parse(f)
    except (KeyError, zipfile.BadZipFile):
        return id_to_name, id_to_profile

    for style_el in tree.findall(f'.//{w("style")}'):
        if style_el.get(w('type')) not in ('paragraph', 'character'):
            continue

        style_id = style_el.get(w('styleId'), '')
        name_el = style_el.find(w('name'))
        display_name = name_el.get(w('val'), style_id) if name_el is not None else style_id

        if style_id:
            id_to_name[style_id] = display_name

        profile: dict = {}

        rpr = style_el.find(f'.//{w("rPr")}')
        if rpr is not None:
            b = rpr.find(w('b'))
            if b is not None:
                profile['data-rpr-b'] = 'false' if b.get(w('val')) == '0' else 'true'
            i_el = rpr.find(w('i'))
            if i_el is not None:
                profile['data-rpr-i'] = 'false' if i_el.get(w('val')) == '0' else 'true'
            sz_el = rpr.find(w('sz'))
            if sz_el is not None:
                try:
                    # w:sz is in half-points; divide by 2 for points
                    profile['data-rpr-sz'] = str(int(_text(sz_el)) // 2)
                except (ValueError, ZeroDivisionError):
                    pass
            color_el = rpr.find(w('color'))
            if color_el is not None:
                val = _text(color_el)
                if val and val.lower() != 'auto':
                    profile['data-rpr-color'] = val

        ppr = style_el.find(f'.//{w("pPr")}')
        if ppr is not None:
            jc_el = ppr.find(w('jc'))
            if jc_el is not None:
                profile['data-ppr-jc'] = _text(jc_el)
            ind_el = ppr.find(w('ind'))
            if ind_el is not None:
                parts = []
                for attr in ('left', 'right', 'hanging', 'firstLine'):
                    v = ind_el.get(w(attr), '')
                    if v:
                        parts.append(f'{attr}{v}')
                if parts:
                    profile['data-ppr-ind'] = ' '.join(parts)

        if style_id and profile:
            id_to_profile[style_id] = profile

    return id_to_name, id_to_profile


def parse_numbering(docx_path: str) -> dict:
    """
    Read word/numbering.xml.

    Returns:
        {num_id: {level: 'bullet'|'decimal'|'lowerLetter'|…}}
    """
    num_to_abstract: dict = {}
    abstract_formats: dict = {}
    result: dict = {}

    try:
        with zipfile.ZipFile(docx_path) as z:
            with z.open('word/numbering.xml') as f:
                tree = etree.parse(f)
    except (KeyError, zipfile.BadZipFile):
        return result

    # abstractNum definitions
    for abstract in tree.findall(f'.//{w("abstractNum")}'):
        abstract_id = abstract.get(w('abstractNumId'), '')
        levels: dict = {}
        for lvl in abstract.findall(f'.//{w("lvl")}'):
            ilvl = lvl.get(w('ilvl'), '0')
            fmt_el = lvl.find(w('numFmt'))
            fmt = _text(fmt_el) if fmt_el is not None else 'bullet'
            levels[ilvl] = fmt
        if abstract_id:
            abstract_formats[abstract_id] = levels

    # num elements link numId → abstractNumId
    for num_el in tree.findall(f'.//{w("num")}'):
        num_id = num_el.get(w('numId'), '')
        ref = num_el.find(w('abstractNumId'))
        abstract_id = ref.get(w('val'), '') if ref is not None else ''
        if num_id and abstract_id in abstract_formats:
            num_to_abstract[num_id] = abstract_formats[abstract_id]

    return num_to_abstract


# ---------------------------------------------------------------------------
# Mammoth conversion
# ---------------------------------------------------------------------------

def build_style_map(id_to_name: dict) -> str:
    """
    Generate a mammoth style map that preserves DOCX paragraph style IDs
    as CSS class names on <p> elements.
    """
    lines = []
    for style_id, display_name in id_to_name.items():
        cls = sanitize_id(style_id)
        # Escape single quotes in display names
        escaped = display_name.replace('\\', '\\\\').replace("'", "\\'")
        lines.append(f"p[style-name='{escaped}'] => p.{cls}:fresh")

    # Hederis inline character styles
    lines += [
        "b => strong",
        "i => em",
        "u => u",
    ]
    return '\n'.join(lines)


def run_mammoth(docx_path: str, style_map_str: str, images_dir: Path) -> tuple:
    """Run mammoth and return (html_body_str, [warning_messages])."""
    img_counter = [0]

    def image_handler(image):
        img_counter[0] += 1
        content_type = image.content_type or 'image/jpeg'
        ext = content_type.split('/')[-1].replace('jpeg', 'jpg')
        filename = f'image{img_counter[0]:03d}.{ext}'
        images_dir.mkdir(parents=True, exist_ok=True)
        with image.open() as img_bytes:
            (images_dir / filename).write_bytes(img_bytes.read())
        return {'src': f'images/{filename}'}

    with open(docx_path, 'rb') as f:
        result = mammoth.convert_to_html(
            f,
            style_map=style_map_str,
            convert_image=mammoth.images.img_element(image_handler),
        )

    warnings = [m for m in result.messages if m.type == 'warning']
    return result.value, warnings


# ---------------------------------------------------------------------------
# HTML post-processing
# ---------------------------------------------------------------------------

def _gen_id(used: set) -> str:
    while True:
        new_id = 'p' + ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
        if new_id not in used:
            used.add(new_id)
            return new_id


def post_process(html_fragment: str, id_to_profile: dict, numbering: dict) -> etree._Element:
    """
    Parse the mammoth HTML fragment, enrich elements with Hederis attributes,
    and return the <body> element of the resulting tree.
    """
    full_html = f'<!DOCTYPE html><html><head><meta charset="utf-8"></head><body>{html_fragment}</body></html>'
    parser = etree.HTMLParser(recover=True)
    tree = etree.fromstring(full_html.encode('utf-8'), parser)
    body = tree.find('.//body')

    used_ids: set = {el.get('id') for el in body.iter() if el.get('id')}

    block_tags = {'p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'li'}

    for el in body.iter():
        tag = el.tag

        # Assign IDs to all elements that need one.
        if tag in block_tags or tag in ('table', 'tr', 'td', 'th', 'figure', 'figcaption'):
            if not el.get('id'):
                el.set('id', _gen_id(used_ids))

        # For block elements: add data-src-style and data-styleprofile.
        if tag in block_tags:
            cls = el.get('class', '')
            if not cls:
                # Headings from mammoth may have no class if no style mapped them.
                # Assign a sensible fallback based on tag name.
                fallback = {
                    'h1': 'Heading1', 'h2': 'Heading2', 'h3': 'Heading3',
                    'h4': 'Heading4', 'h5': 'Heading5', 'h6': 'Heading6',
                }.get(tag, '')
                if fallback:
                    el.set('class', fallback)
                    cls = fallback

            if cls:
                el.set('data-src-style', cls)
                profile = id_to_profile.get(cls, {})
                if profile:
                    el.set('data-styleprofile',
                           ';'.join(f'{k}:{v}' for k, v in profile.items()))

        # Normalise headings: convert h1-h6 to <p> so the document is flat
        # and book-html-cleanup can re-assign elements consistently.
        if tag in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
            el.tag = 'p'

        # Tag table structural elements.
        if tag == 'table':
            el.set('data-hederis-type', 'hwprtable')
            el.set('class', 'hwprtable')
        elif tag == 'tr':
            el.set('data-hederis-type', 'hwprtr')
            el.set('class', 'hwprtr')
        elif tag in ('td', 'th'):
            el.set('data-hederis-type', 'hwprtd')
            el.set('class', 'hwprtd')

        # Tag figure, figcaption, and embedded img elements.
        if tag == 'figure':
            el.set('data-hederis-type', 'hwprfig')
            el.set('class', 'hwprfig')
        elif tag == 'figcaption':
            el.tag = 'p'
            el.set('data-hederis-type', 'hblkcaption')
            el.set('class', 'hblkcaption')
            if not el.get('id'):
                el.set('id', _gen_id(used_ids))
        elif tag == 'img':
            if not el.get('data-hederis-type'):
                el.set('data-hederis-type', 'hblkimg')
                el.set('class', 'hblkimg')
            if not el.get('id'):
                el.set('id', _gen_id(used_ids))

        # Normalise inline formatting elements.
        if tag == 'em':
            el.set('data-hederis-type', 'hspanem')
            el.set('class', 'hspanem')
        elif tag == 'strong':
            el.set('data-hederis-type', 'hspanstrong')
            el.set('class', 'hspanstrong')
        elif tag == 'a':
            el.set('data-hederis-type', 'hspana')
            el.set('class', 'hspana')
        elif tag == 'sup':
            el.set('data-hederis-type', 'hspansup')
            el.set('class', 'hspansup')
        elif tag == 'sub':
            el.set('data-hederis-type', 'hspansub')
            el.set('class', 'hspansub')

    return body


def merge_bodies(bodies: list) -> etree._Element:
    """Merge multiple <body> elements into one, in order."""
    merged = etree.Element('body')
    for body in bodies:
        for child in list(body):
            merged.append(child)
    return merged


# ---------------------------------------------------------------------------
# Image-holder resolution
# ---------------------------------------------------------------------------

def get_image_holder_classes(id_to_name: dict) -> set:
    """
    Return the set of sanitized class names whose display name indicates an
    image-holder paragraph (text = filename, not embedded image).

    Matches any style whose display name contains 'image holder' or
    'imageholder' (case-insensitive), covering 'HED Image holder', 'Image
    Holder', etc.
    """
    classes = set()
    for style_id, display_name in id_to_name.items():
        normalized = display_name.lower().replace(' ', '')
        if 'imageholder' in normalized:
            classes.add(sanitize_id(style_id))
    return classes


def resolve_image_references(
    body: etree._Element,
    image_holder_classes: set,
    manuscript_dir: Path,
    images_dir: Path,
    used_ids: set,
) -> int:
    """
    Find <p> elements whose class is in image_holder_classes, treat their text
    as an image filename, copy the file to images_dir, and replace the <p>
    with an <img data-hederis-type="hblkimg">.

    Searches for the source file in manuscript_dir first, then images_dir.
    Logs a warning to stderr for any filename that cannot be resolved.

    Returns the number of images successfully resolved.
    """
    if not image_holder_classes:
        return 0

    replacements = []  # (parent_el, child_index, old_el, new_el)

    for parent in body.iter():
        for i, el in enumerate(list(parent)):
            if el.tag != 'p':
                continue
            cls = el.get('class', '')
            if cls not in image_holder_classes:
                continue

            filename = ''.join(el.itertext()).strip()
            if not filename:
                continue

            source_path = None
            for search_dir in [manuscript_dir, images_dir]:
                candidate = search_dir / filename
                if candidate.exists():
                    source_path = candidate
                    break

            if source_path is None:
                print(f'  Warning: image file not found for image holder: {filename!r}',
                      file=sys.stderr)
                continue

            images_dir.mkdir(parents=True, exist_ok=True)
            dest = images_dir / source_path.name
            if not dest.exists():
                shutil.copy2(source_path, dest)

            img_el = etree.Element('img')
            img_el.set('src', f'images/{source_path.name}')
            img_el.set('data-hederis-type', 'hblkimg')
            img_el.set('class', 'hblkimg')
            img_el.set('id', el.get('id') or _gen_id(used_ids))
            img_el.set('data-src-style', cls)

            replacements.append((parent, i, el, img_el))

    for parent, i, old_el, new_el in reversed(replacements):
        parent.remove(old_el)
        parent.insert(i, new_el)

    return len(replacements)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def convert(input_path: str, source_dir: str):
    source = Path(source_dir)
    images_dir = source / 'images'
    output_path = source / 'book.html'

    # Collect DOCX files.
    input_p = Path(input_path)
    if input_p.is_dir():
        docx_files = sorted(input_p.glob('*.docx'))
        if not docx_files:
            sys.exit(f'Error: no .docx files found in {input_path}')
    elif input_p.is_file() and input_p.suffix.lower() == '.docx':
        docx_files = [input_p]
    else:
        sys.exit(f'Error: expected a .docx file or a directory, got: {input_path}')

    all_bodies = []
    total_warnings = []
    total_ref_images = 0

    for docx_path in docx_files:
        print(f'Converting: {docx_path.name}')

        id_to_name, id_to_profile = parse_styles(str(docx_path))
        numbering = parse_numbering(str(docx_path))
        image_holder_classes = get_image_holder_classes(id_to_name)

        print(f'  Styles found: {len(id_to_name)}')
        if image_holder_classes:
            print(f'  Image-holder styles: {sorted(image_holder_classes)}')

        style_map_str = build_style_map(id_to_name)
        html_fragment, warnings = run_mammoth(str(docx_path), style_map_str, images_dir)

        if warnings:
            print(f'  Conversion warnings ({len(warnings)}):')
            for w_msg in warnings[:10]:
                print(f'    {w_msg.message}')
            if len(warnings) > 10:
                print(f'    … and {len(warnings) - 10} more')
        total_warnings.extend(warnings)

        body = post_process(html_fragment, id_to_profile, numbering)

        used_ids = {el.get('id') for el in body.iter() if el.get('id')}
        n_ref = resolve_image_references(
            body, image_holder_classes, docx_path.parent, images_dir, used_ids
        )
        total_ref_images += n_ref

        all_bodies.append(body)

    merged_body = merge_bodies(all_bodies) if len(all_bodies) > 1 else all_bodies[0]

    # Build complete HTML document.
    html_el = etree.Element('html')
    head_el = etree.SubElement(html_el, 'head')
    etree.SubElement(head_el, 'meta', charset='utf-8')
    html_el.append(merged_body)

    out_str = '<!DOCTYPE html>\n' + etree.tostring(html_el, encoding='unicode', method='html')
    source.mkdir(parents=True, exist_ok=True)
    output_path.write_text(out_str, encoding='utf-8')

    n_blocks = sum(1 for el in merged_body.iter() if el.tag == 'p')
    n_images_total = len(list(images_dir.glob('*'))) if images_dir.exists() else 0
    n_embedded = n_images_total - total_ref_images

    print(f'\nDone.')
    print(f'  Paragraphs:       {n_blocks}')
    print(f'  Images embedded:  {n_embedded}')
    print(f'  Images by ref:    {total_ref_images}')
    print(f'  Images total:     {n_images_total} → {images_dir}')
    print(f'  Output:           {output_path}')
    print(f'  Warnings:         {len(total_warnings)}')
    print(f'\nNext step: run book-html-cleanup on {output_path}')


def main():
    if len(sys.argv) < 3:
        print('Usage: convert.py <manuscript.docx|manuscript/> <source/>', file=sys.stderr)
        sys.exit(1)
    convert(sys.argv[1], sys.argv[2])


if __name__ == '__main__':
    main()
