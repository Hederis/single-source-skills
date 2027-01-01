#!/usr/bin/env python3
"""
preprocess_html.py  INPUT_HTML OUTPUT_HTML

Preprocess book HTML before PDF rendering. Apply this to source/book.html
before passing it to WeasyPrint or pagedjs-cli.

Operations (applied in order):
  1. URL break points — insert <wbr> after each '/' in long bare URLs inside
     <a> elements so they wrap at slash boundaries without altering the href.

Usage:
    python3 preprocess_html.py source/book.html /tmp/book-for-pdf.html
"""

import re
import sys
from pathlib import Path


# URLs shorter than this are left untouched.
MIN_URL_LEN = 40


# ---------------------------------------------------------------------------
# Individual preprocessing operations
# ---------------------------------------------------------------------------

def insert_url_breaks(html: str) -> str:
    """
    Insert <wbr> after each '/' in long URLs that appear as the visible text
    of <a> elements (the common case: <a href="url">url</a>).

    The href attribute is not modified — only the display text between the
    opening and closing <a> tags.
    """
    def _break(m: re.Match) -> str:
        tag, text, close = m.group(1), m.group(2), m.group(3)
        if len(text) < MIN_URL_LEN:
            return m.group(0)
        broken = re.sub(r'/', '/<wbr>', text)
        return f'{tag}{broken}{close}'

    # Match <a ...>http(s)://.....</a> where the text is ≥ MIN_URL_LEN chars.
    # The character class excludes '<' so we don't accidentally swallow nested tags.
    pattern = (
        r'(<a\b[^>]*>)'
        r'(https?://[^<]{' + str(MIN_URL_LEN) + r',})'
        r'(</a>)'
    )
    return re.sub(pattern, _break, html)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    if len(sys.argv) != 3:
        print('Usage: preprocess_html.py <input.html> <output.html>', file=sys.stderr)
        sys.exit(1)

    in_path = Path(sys.argv[1])
    out_path = Path(sys.argv[2])

    if not in_path.exists():
        sys.exit(f'Error: file not found: {in_path}')

    html = in_path.read_text(encoding='utf-8')

    ops = [
        ('URL break points', insert_url_breaks),
    ]

    for label, fn in ops:
        before = html
        html = fn(html)
        changed = html != before
        print(f'  {label}: {"applied" if changed else "no changes"}')

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding='utf-8')
    print(f'Preprocessed HTML written to: {out_path}')


if __name__ == '__main__':
    main()
