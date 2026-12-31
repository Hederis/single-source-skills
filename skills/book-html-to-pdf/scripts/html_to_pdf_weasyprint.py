#!/usr/bin/env python3
"""
html_to_pdf_weasyprint.py  INPUT_HTML [PRINT_CSS] [OUTPUT_PDF] [--marks {crop,cross,crop-cross}]

Converts a print-layout HTML file to PDF using WeasyPrint.

Arguments:
  INPUT_HTML   Path to source/book.html (or any spec-conformant HTML file)
  PRINT_CSS    Path to styles/print.css (optional; defaults to styles/print.css
               if it exists alongside the HTML)
  OUTPUT_PDF   Output path (optional; defaults to output/<stem>.pdf)
  --marks      Add printer's marks: crop (trim marks), cross (registration marks),
               or crop-cross (both). Omit for no marks.
  --bleed N    Bleed amount in inches (default 0.125). Only used when --marks is set.
"""
import sys
import os
import argparse


def resolve_defaults(input_html, print_css, output_pdf):
    input_dir = os.path.dirname(os.path.abspath(input_html))
    book_dir = os.path.dirname(input_dir)  # assumes source/ is one level down

    if print_css is None:
        # Look for styles/print.css relative to the book root
        candidate = os.path.join(book_dir, "styles", "print.css")
        if os.path.exists(candidate):
            print_css = candidate

    if output_pdf is None:
        stem = os.path.splitext(os.path.basename(input_html))[0]
        output_dir = os.path.join(book_dir, "output")
        output_pdf = os.path.join(output_dir, stem + ".pdf")

    return print_css, output_pdf


def main():
    parser = argparse.ArgumentParser(
        description="Convert book HTML to PDF using WeasyPrint."
    )
    parser.add_argument("input_html", help="Path to source HTML file")
    parser.add_argument("print_css", nargs="?", default=None, help="Path to print CSS file")
    parser.add_argument("output_pdf", nargs="?", default=None, help="Output PDF path")
    parser.add_argument(
        "--marks",
        choices=["crop", "cross", "crop-cross"],
        default=None,
        help="Add printer's marks (crop=trim marks, cross=registration, crop-cross=both)",
    )
    parser.add_argument(
        "--bleed",
        type=float,
        default=0.125,
        help="Bleed area in inches (default 0.125). Only applied when --marks is set.",
    )
    args = parser.parse_args()

    if not os.path.exists(args.input_html):
        print(f"Error: input file not found: {args.input_html}", file=sys.stderr)
        sys.exit(1)

    print_css, output_pdf = resolve_defaults(args.input_html, args.print_css, args.output_pdf)

    if print_css and not os.path.exists(print_css):
        print(f"Error: CSS file not found: {print_css}", file=sys.stderr)
        sys.exit(1)

    output_dir = os.path.dirname(output_pdf)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    try:
        from weasyprint import HTML, CSS
    except ImportError:
        print("Error: WeasyPrint is not installed. Run: pip install weasyprint", file=sys.stderr)
        sys.exit(1)

    stylesheets = []

    if print_css:
        stylesheets.append(CSS(filename=print_css))
        print(f"Using CSS: {print_css}")
    else:
        print("No print CSS found; HTML embedded styles will be used.")

    if args.marks:
        marks_value = args.marks.replace("-", " ")  # "crop-cross" -> "crop cross"
        bleed_css = f"@page {{ marks: {marks_value}; bleed: {args.bleed}in; }}"
        stylesheets.append(CSS(string=bleed_css))
        print(f"Printer's marks: {marks_value}, bleed: {args.bleed}in")

    print(f"Rendering: {args.input_html} → {output_pdf}")

    HTML(filename=args.input_html).write_pdf(output_pdf, stylesheets=stylesheets)

    size = os.path.getsize(output_pdf)
    print(f"Done. PDF written to: {output_pdf} ({size:,} bytes)")


if __name__ == "__main__":
    main()
