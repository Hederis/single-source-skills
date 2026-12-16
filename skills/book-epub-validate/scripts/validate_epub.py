#!/usr/bin/env python3
"""
Validate an EPUB file using EPUBCheck and write a Markdown report.

Usage:
    python3 validate_epub.py <path/to/book.epub> <path/to/report.md>

Requires the epubcheck Python package (which bundles EPUBCheck and Java):
    pip install epubcheck

Java must be installed and on PATH.
"""

import sys
import os
from datetime import datetime
from pathlib import Path

try:
    from epubcheck import EpubCheck
except ImportError:
    sys.exit("Error: epubcheck is required. Install with: pip install epubcheck")


def severity_emoji(level):
    return {'FATAL': 'FATAL', 'ERROR': 'ERROR', 'WARNING': 'WARNING', 'USAGE': 'USAGE'}.get(level, level)


def build_report(epub_path, result):
    checker = result.checker
    meta = result.meta
    messages = result.messages or []

    fatals   = [m for m in messages if m.level == 'FATAL']
    errors   = [m for m in messages if m.level == 'ERROR']
    warnings = [m for m in messages if m.level == 'WARNING']
    usages   = [m for m in messages if m.level == 'USAGE']

    status = 'PASS' if result.valid else 'FAIL'
    checked_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    lines = [
        f'# EPUB Validation Report',
        f'',
        f'| | |',
        f'|---|---|',
        f'| **File** | `{checker.filename}` |',
        f'| **Status** | **{status}** |',
        f'| **EPUBCheck version** | {checker.checkerVersion} |',
        f'| **EPUB version** | {meta.ePubVersion} |',
        f'| **Checked** | {checked_at} |',
        f'| **Fatal errors** | {checker.nFatal} |',
        f'| **Errors** | {checker.nError} |',
        f'| **Warnings** | {checker.nWarning} |',
        f'| **Usage notes** | {checker.nUsage} |',
        f'',
    ]

    if meta.title:
        lines += [
            f'## Metadata',
            f'',
            f'| | |',
            f'|---|---|',
            f'| **Title** | {meta.title} |',
            f'| **Language** | {meta.language} |',
            f'| **Identifier** | {meta.identifier} |',
            f'| **EPUB version** | {meta.ePubVersion} |',
            f'',
        ]

    if result.valid:
        lines += [
            f'## Result',
            f'',
            f'No errors or fatal errors found. This EPUB is valid.',
            f'',
        ]

    def message_section(title, items):
        if not items:
            return []
        out = [f'## {title}', f'']
        for m in items:
            out.append(f'- **{m.id}** `{m.location}`')
            out.append(f'  {m.message}')
            if m.suggestion:
                out.append(f'  *Suggestion: {m.suggestion}*')
            out.append('')
        return out

    lines += message_section(f'Fatal Errors ({len(fatals)})', fatals)
    lines += message_section(f'Errors ({len(errors)})', errors)
    lines += message_section(f'Warnings ({len(warnings)})', warnings)
    lines += message_section(f'Usage Notes ({len(usages)})', usages)

    return '\n'.join(lines)


def main():
    if len(sys.argv) < 3:
        print('Usage: validate_epub.py <book.epub> <report.md>', file=sys.stderr)
        sys.exit(1)

    epub_path, report_path = sys.argv[1], sys.argv[2]

    if not os.path.exists(epub_path):
        sys.exit(f'Error: file not found: {epub_path}')

    print(f'Validating: {epub_path}')
    result = EpubCheck(epub_path)

    report = build_report(epub_path, result)

    Path(report_path).parent.mkdir(parents=True, exist_ok=True)
    Path(report_path).write_text(report, encoding='utf-8')

    print(f'Report written to: {report_path}')
    print(f'Status: {"PASS" if result.valid else "FAIL"}')
    print(f'  Fatal: {result.checker.nFatal}  Errors: {result.checker.nError}  '
          f'Warnings: {result.checker.nWarning}  Usage: {result.checker.nUsage}')

    sys.exit(0 if result.valid else 1)


if __name__ == '__main__':
    main()
