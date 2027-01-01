#!/usr/bin/env python3
"""
Build an EPUB 3 file from book source HTML, stylesheet, and metadata.

Usage:
    python3 build_epub.py <book.html> <epub.css> <metadata.yaml> <output.epub>

Inputs:
    book.html      spec-conformant source/book.html
    epub.css       styles/epub.css
    metadata.yaml  source/metadata.yaml (title, contributors, language, rights, etc.)
    output.epub    destination path, e.g. output/book.epub

Images are loaded from a directory named "images" that sits alongside book.html.
"""

import sys
import os
import re
import io
import uuid
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("Error: pyyaml is required. Install with: pip install pyyaml")

try:
    from lxml import etree
except ImportError:
    sys.exit("Error: lxml is required. Install with: pip install lxml")

try:
    from ebooklib import epub
except ImportError:
    sys.exit("Error: ebooklib is required. Install with: pip install ebooklib")

try:
    from PIL import Image
except ImportError:
    sys.exit("Error: Pillow is required. Install with: pip install Pillow")


EPUB_TYPE_MAP = {
    'halftitlepage':   'halftitlepage',
    'titlepage':       'titlepage',
    'copyright-page':  'copyright-page',
    'dedication':      'dedication',
    'epigraph':        'epigraph',
    'foreword':        'foreword',
    'preface':         'preface',
    'introduction':    'introduction',
    'prologue':        'prologue',
    'part':            'part',
    'chapter':         'chapter',
    'epilogue':        'epilogue',
    'afterword':       'afterword',
    'conclusion':      'conclusion',
    'appendix':        'appendix',
    'glossary':        'glossary',
    'bibliography':    'bibliography',
    'index':           'index',
    'acknowledgments': 'acknowledgments',
    'toc':             'toc',
    'loi':             'loi',
    'lot':             'lot',
    'colophon':        'colophon',
    'adcard':          'backmatter',
    'cover':           'cover',
}

IMAGE_TYPES = {
    '.jpg':  'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.png':  'image/png',
    '.gif':  'image/gif',
    '.svg':  'image/svg+xml',
    '.webp': 'image/webp',
}


def load_metadata(path):
    with open(path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f) or {}


def parse_source_html(path):
    with open(path, 'rb') as f:
        content = f.read()
    parser = etree.HTMLParser(recover=True)
    return etree.fromstring(content, parser)


def get_body(tree):
    body = tree.find('.//body')
    if body is None:
        sys.exit('Error: no <body> element found in source HTML')
    return body


def get_top_level_sections(body):
    """Return direct children of body that are top-level book sections."""
    return [el for el in body if el.get('data-hederis-type', '').startswith('hsec')]


def make_xhtml_filename(section, index):
    htype = section.get('data-hederis-type', 'section')
    base = re.sub(r'^hsec', '', htype)
    base = re.sub(r'[^a-zA-Z0-9_-]', '', base) or 'section'
    return f'{base}{index:02d}.xhtml'


def build_id_to_file_map(sections, filenames):
    """Map every element id to the XHTML filename that will contain it."""
    id_map = {}
    for section, fname in zip(sections, filenames):
        for el in section.iter():
            el_id = el.get('id')
            if el_id:
                id_map[el_id] = fname
    return id_map


def fix_internal_links(sections, filenames, id_map):
    """Rewrite fragment-only hrefs to cross-file refs when needed."""
    for section, fname in zip(sections, filenames):
        for el in section.iter():
            href = el.get('href', '')
            if href.startswith('#'):
                target_id = href[1:]
                target_file = id_map.get(target_id)
                if target_file and target_file != fname:
                    el.set('href', f'{target_file}#{target_id}')


def strip_broken_fragment_links(sections, id_map):
    """Remove href from fragment-only links whose target ID does not exist."""
    for section in sections:
        for el in section.iter():
            href = el.get('href', '')
            if href.startswith('#') and href[1:] not in id_map:
                del el.attrib['href']


def fix_image_src_paths(sections):
    """Rewrite img src values to use the EPUB Images/ path."""
    for section in sections:
        for img in section.iter('img'):
            src = img.get('src', '')
            if src and not src.startswith('http') and not src.startswith('../Images/'):
                img.set('src', f'../Images/{Path(src).name}')


def fix_css_image_urls(css_content):
    """Rewrite url() image references in CSS to use the EPUB Text/Images/ path.

    CSS lives at Text/Styles/epub.css, so '../Images/' resolves to Text/Images/.
    """
    def repl(match):
        raw = match.group(1).strip().strip('"\'')
        if raw.startswith('http') or raw.startswith('../Images/'):
            return match.group(0)
        return f"url('../Images/{Path(raw).name}')"
    return re.sub(r'url\(([^)]+)\)', repl, css_content)


def add_epub_type_attribute(section):
    data_type = section.get('data-type', '')
    epub_type = EPUB_TYPE_MAP.get(data_type)
    if epub_type:
        section.set('{http://www.idpf.org/2007/ops}type', epub_type)


def serialize_to_xhtml(section, css_filename):
    """Render a section element as a complete XHTML document string."""
    add_epub_type_attribute(section)

    # Collect inner HTML
    parts = []
    if section.text:
        parts.append(section.text)
    for child in section:
        parts.append(etree.tostring(child, encoding='unicode', method='html'))
        if child.tail:
            parts.append(child.tail)
    inner = ''.join(parts)

    # Build attribute string, converting lxml namespace notation to prefix notation
    attrs = []
    for key, val in section.attrib.items():
        if key.startswith('{http://www.idpf.org/2007/ops}'):
            key = 'epub:' + key[len('{http://www.idpf.org/2007/ops}'):]
        val = val.replace('&', '&amp;').replace('"', '&quot;')
        attrs.append(f'{key}="{val}"')
    attr_str = (' ' + ' '.join(attrs)) if attrs else ''

    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<!DOCTYPE html>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml"'
        ' xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en">\n'
        '<head>\n'
        '  <meta charset="utf-8"/>\n'
        f'  <link rel="stylesheet" type="text/css" href="../Styles/{css_filename}"/>\n'
        '</head>\n'
        '<body>\n'
        f'<section{attr_str}>\n'
        f'{inner}\n'
        '</section>\n'
        '</body>\n'
        '</html>\n'
    )


def get_section_title(section, index):
    """Extract the most prominent heading text from a section."""
    for tag in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
        el = section.find(f'.//{tag}')
        if el is not None:
            text = ''.join(el.itertext()).strip()
            if text:
                return text
    data_type = section.get('data-type', '')
    if data_type:
        return data_type.replace('-', ' ').title()
    htype = section.get('data-hederis-type', '')
    base = re.sub(r'^hsec', '', htype)
    return base.title() or f'Section {index}'


def collect_image_files(images_dir):
    if not os.path.isdir(images_dir):
        return []
    return [p for p in Path(images_dir).iterdir()
            if p.is_file() and p.suffix.lower() in IMAGE_TYPES]


def load_image_bytes(img_path, max_pixels=4_000_000):
    """Load image bytes, resizing raster images that exceed max_pixels."""
    if img_path.suffix.lower() == '.svg':
        return img_path.read_bytes()
    with Image.open(img_path) as im:
        w, h = im.size
        fmt = im.format or 'JPEG'
        if w * h > max_pixels:
            ratio = (max_pixels / (w * h)) ** 0.5
            im = im.resize((int(w * ratio), int(h * ratio)), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format=fmt)
        return buf.getvalue()


def build_epub(html_path, css_path, meta_path, output_path):
    source_dir = Path(html_path).resolve().parent
    images_dir = source_dir / 'images'

    metadata = load_metadata(meta_path)

    with open(css_path, 'r', encoding='utf-8') as f:
        css_content = f.read()
    css_content = fix_css_image_urls(css_content)

    tree = parse_source_html(html_path)
    body = get_body(tree)
    sections = get_top_level_sections(body)
    if not sections:
        sys.exit('Error: no top-level sections found. '
                 'Ensure source/book.html has elements with data-hederis-type starting with "hsec".')

    filenames = [make_xhtml_filename(sec, i + 1) for i, sec in enumerate(sections)]
    id_map = build_id_to_file_map(sections, filenames)
    fix_internal_links(sections, filenames, id_map)
    strip_broken_fragment_links(sections, id_map)
    fix_image_src_paths(sections)

    book = epub.EpubBook()

    identifier = (metadata.get('isbn_epub')
                  or metadata.get('isbn_print')
                  or metadata.get('isbn')
                  or str(uuid.uuid4()))
    book.set_identifier(identifier)
    book.set_title(metadata.get('title', 'Untitled'))
    book.set_language(metadata.get('language', 'en'))

    for contributor in metadata.get('contributors', []):
        name = contributor.get('name', '')
        role = contributor.get('role', 'aut')
        if not name:
            continue
        if role == 'aut':
            book.add_author(name)
        else:
            book.add_metadata('DC', 'contributor', name)

    if metadata.get('rights'):
        book.add_metadata('DC', 'rights', metadata['rights'])
    if metadata.get('publisher'):
        book.add_metadata('DC', 'publisher', metadata['publisher'])

    # EPUB 3 <meta property="…"> carries its value as text content, not as a
    # 'content' attribute.  Pass value as the positional arg, not in others.
    for prop, value in [
        ('schema:accessMode',               'textual'),
        ('schema:accessModeSufficient',     'textual'),
        ('schema:accessibilityFeature',     'structuralNavigation'),
        ('schema:accessibilityHazard',      'none'),
        ('schema:accessibilitySummary',     'This publication conforms to WCAG 2.0 Level A.'),
    ]:
        book.add_metadata(None, 'meta', value, {'property': prop})

    css_item = epub.EpubItem(
        uid='epub-css',
        file_name='Styles/epub.css',
        media_type='text/css',
        content=css_content.encode('utf-8'),
    )
    book.add_item(css_item)

    for img_path in collect_image_files(images_dir):
        try:
            img_data = load_image_bytes(img_path)
        except Exception as e:
            print(f'Warning: skipping image {img_path.name}: {e}', file=sys.stderr)
            continue
        book.add_item(epub.EpubItem(
            uid=f'img-{img_path.stem}',
            file_name=f'Images/{img_path.name}',
            media_type=IMAGE_TYPES.get(img_path.suffix.lower(), 'image/jpeg'),
            content=img_data,
        ))

    epub_chapters = []
    for i, (sec, fname) in enumerate(zip(sections, filenames)):
        title = get_section_title(sec, i + 1)
        xhtml = serialize_to_xhtml(sec, 'epub.css')
        chapter = epub.EpubHtml(
            title=title,
            file_name=f'Text/{fname}',
            lang=metadata.get('language', 'en'),
        )
        chapter.set_content(xhtml.encode('utf-8'))
        # Do NOT call chapter.add_item(css_item): ebooklib's get_content()
        # would inject a second <link> tag using the file_name as a root-relative
        # path, which readers incorrectly resolve relative to the XHTML file.
        # The <link href="../Styles/epub.css"> written by serialize_to_xhtml is
        # the authoritative, correctly resolved reference.
        book.add_item(chapter)
        epub_chapters.append((title, fname, chapter))

    book.toc = tuple(
        epub.Link(f'Text/{fname}', title, f'navpoint-{fname}')
        for title, fname, _ in epub_chapters
    )
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    book.spine = ['nav'] + [ch for _, _, ch in epub_chapters]

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    epub.write_epub(str(out), book)

    print(f'EPUB written to: {output_path}')
    print(f'Sections packaged: {len(sections)}')
    print(f'Next step: run book-epub-validate on {output_path}')


def main():
    if len(sys.argv) < 5:
        print('Usage: build_epub.py <book.html> <epub.css> <metadata.yaml> <output.epub>',
              file=sys.stderr)
        sys.exit(1)
    html_path, css_path, meta_path, output_path = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
    for p in (html_path, css_path, meta_path):
        if not os.path.exists(p):
            sys.exit(f'Error: file not found: {p}')
    build_epub(html_path, css_path, meta_path, output_path)


if __name__ == '__main__':
    main()
