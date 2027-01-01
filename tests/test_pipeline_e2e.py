"""
End-to-end pipeline test.

Runs the full book pipeline on examples/sample-manuscript/ through a
temporary book project directory and asserts that each stage produces the
expected outputs. The EPUB branch is validated with EPUBCheck; the PDF branch
is skipped when WeasyPrint is not installed.

Run with:
    pytest tests/test_pipeline_e2e.py -v
"""

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).parent.parent
SAMPLE_DOCX = REPO_ROOT / "examples" / "sample-manuscript" / "sample.docx"

SCRIPTS = {
    "convert":       REPO_ROOT / "skills/book-docx-to-html/scripts/convert.py",
    "annotate":      REPO_ROOT / "skills/book-html-cleanup/scripts/annotate.py",
    "restructure":   REPO_ROOT / "skills/book-html-cleanup/scripts/restructure.py",
    "build_epub":    REPO_ROOT / "skills/book-html-to-epub/scripts/build_epub.py",
    "validate_epub": REPO_ROOT / "skills/book-epub-validate/scripts/validate_epub.py",
    "html_to_pdf":   REPO_ROOT / "skills/book-html-to-pdf/scripts/html_to_pdf_weasyprint.py",
}

# ---------------------------------------------------------------------------
# Capability flags
# ---------------------------------------------------------------------------

def _importable(module: str) -> bool:
    import importlib.util
    return importlib.util.find_spec(module) is not None

WEASYPRINT_AVAILABLE = _importable("weasyprint")

# ---------------------------------------------------------------------------
# Fixture data
# ---------------------------------------------------------------------------

METADATA_YAML = """\
title: "The Wonderful Wizard of Oz"
language: en
contributors:
  - name: "L. Frank Baum"
    role: aut
publisher: "George M. Hill Company"
rights: "Public domain"
"""

# Minimal stylesheet sufficient for EPUB rendering.
EPUB_CSS = """\
body { font-family: Georgia, serif; font-size: 1em; line-height: 1.5; }
p { text-indent: 1.2em; margin: 0; }
h1 { font-size: 1.8em; text-align: center; page-break-before: always; }
h2 { font-size: 1.3em; }
blockquote { margin: 1em 2em; }
img { max-width: 100%; height: auto; display: block; margin: 0.75em auto; }
"""

# Minimal stylesheet sufficient for PDF rendering via WeasyPrint.
PRINT_CSS = """\
@page { size: 6in 9in; margin: 1in; }
body { font-family: Georgia, "Times New Roman", serif; font-size: 11pt; line-height: 1.5; }
p { text-indent: 1.2em; margin: 0; }
h1 { font-size: 1.8em; text-align: center; page-break-before: always; }
h2 { font-size: 1.3em; }
blockquote { margin: 1em 2em; }
img { max-width: 100%; height: auto; display: block; }
"""

# ---------------------------------------------------------------------------
# Pipeline fixture
# ---------------------------------------------------------------------------

def _run(script: Path, *args) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script)] + [str(a) for a in args],
        capture_output=True,
        text=True,
    )


@pytest.fixture(scope="module")
def pipeline(tmp_path_factory):
    """
    Set up a book project in a temp dir, run every scriptable pipeline stage,
    and return a dict with the project path and each stage's CompletedProcess.

    Stages 3 (metadata) and 6 (print layout) have no script — fixture data is
    written directly to the expected paths, just as the AI skill would do.
    """
    project = tmp_path_factory.mktemp("book")

    for d in ["manuscript", "source/images", "styles", "output/reports"]:
        (project / d).mkdir(parents=True, exist_ok=True)

    shutil.copy(SAMPLE_DOCX, project / "manuscript" / "sample.docx")

    results = {"project": project}

    # Stage 1 — DOCX → draft HTML
    results["stage1"] = _run(
        SCRIPTS["convert"],
        project / "manuscript",
        project / "source",
    )
    # Save a snapshot before stage 2 overwrites book.html.
    draft_html = project / "source" / "book.html"
    if draft_html.exists():
        shutil.copy(draft_html, project / "source" / "book-stage1.html")

    # Stage 2a — annotate
    results["stage2_annotate"] = _run(
        SCRIPTS["annotate"],
        project / "source" / "book.html",
        project / "source" / "book-annotated.html",
    )

    # Stage 2b — restructure
    results["stage2_restructure"] = _run(
        SCRIPTS["restructure"],
        project / "source" / "book-annotated.html",
        project / "source" / "book.html",
    )

    # Stage 3 — metadata (AI-driven; fixture writes the file directly)
    (project / "source" / "metadata.yaml").write_text(METADATA_YAML)

    # Stage 4 — HTML → EPUB
    (project / "styles" / "epub.css").write_text(EPUB_CSS)
    results["stage4"] = _run(
        SCRIPTS["build_epub"],
        project / "source" / "book.html",
        project / "styles" / "epub.css",
        project / "source" / "metadata.yaml",
        project / "output" / "book.epub",
    )

    # Stage 5 — EPUB validation
    results["stage5"] = _run(
        SCRIPTS["validate_epub"],
        project / "output" / "book.epub",
        project / "output" / "reports" / "epub-validation.md",
    )

    # Stage 6 — print layout (AI-driven; fixture writes the CSS directly)
    (project / "styles" / "print.css").write_text(PRINT_CSS)

    # Stage 7 — HTML → PDF (skipped when WeasyPrint is not installed)
    if WEASYPRINT_AVAILABLE:
        results["stage7"] = _run(
            SCRIPTS["html_to_pdf"],
            project / "source" / "book.html",
            project / "styles" / "print.css",
            project / "output" / "book-print.pdf",
        )

    return results


# ---------------------------------------------------------------------------
# Stage 1: book-docx-to-html
# ---------------------------------------------------------------------------

def test_stage1_exits_cleanly(pipeline):
    r = pipeline["stage1"]
    assert r.returncode == 0, f"convert.py failed\nSTDOUT:\n{r.stdout}\nSTDERR:\n{r.stderr}"


def test_stage1_produces_html(pipeline):
    draft = pipeline["project"] / "source" / "book-stage1.html"
    assert draft.exists(), "book.html was not created by convert.py"
    content = draft.read_text()
    assert len(content) > 500
    assert "class=" in content, "Output HTML has no class attributes (DOCX style names expected)"


def test_stage1_extracts_images(pipeline):
    images_dir = pipeline["project"] / "source" / "images"
    images = list(images_dir.iterdir())
    assert len(images) > 0, "No images were extracted from the DOCX"


# ---------------------------------------------------------------------------
# Stage 2: book-html-cleanup
# ---------------------------------------------------------------------------

def test_stage2_annotate_exits_cleanly(pipeline):
    r = pipeline["stage2_annotate"]
    assert r.returncode == 0, f"annotate.py failed\nSTDOUT:\n{r.stdout}\nSTDERR:\n{r.stderr}"


def test_stage2_annotate_produces_output(pipeline):
    annotated = pipeline["project"] / "source" / "book-annotated.html"
    assert annotated.exists(), "book-annotated.html was not created"
    content = annotated.read_text()
    assert "data-hederis-type=" in content, "Annotated HTML has no data-hederis-type attributes"
    assert "data-auto-tagged=" in content, "Annotated HTML has no data-auto-tagged markers"


def test_stage2_restructure_exits_cleanly(pipeline):
    r = pipeline["stage2_restructure"]
    assert r.returncode == 0, f"restructure.py failed\nSTDOUT:\n{r.stdout}\nSTDERR:\n{r.stderr}"


def test_stage2_produces_spec_conformant_html(pipeline):
    html = pipeline["project"] / "source" / "book.html"
    assert html.exists()
    content = html.read_text()
    assert "data-hederis-type=" in content
    assert 'data-hederis-type="hsec' in content, "No section elements found in restructured HTML"
    assert "<section" in content, "No <section> elements — restructure may not have run"


def test_stage2_no_duplicate_ids(pipeline):
    from lxml import etree

    html_path = pipeline["project"] / "source" / "book.html"
    tree = etree.parse(str(html_path), etree.HTMLParser())
    ids = [el.get("id") for el in tree.iter() if el.get("id")]
    dupes = [i for i in set(ids) if ids.count(i) > 1]
    assert not dupes, f"Duplicate IDs in source HTML: {dupes}"


# ---------------------------------------------------------------------------
# Stage 4: book-html-to-epub
# ---------------------------------------------------------------------------

def test_stage4_exits_cleanly(pipeline):
    r = pipeline["stage4"]
    assert r.returncode == 0, f"build_epub.py failed\nSTDOUT:\n{r.stdout}\nSTDERR:\n{r.stderr}"


def test_stage4_produces_epub(pipeline):
    epub = pipeline["project"] / "output" / "book.epub"
    assert epub.exists(), "book.epub was not created"
    assert epub.stat().st_size > 1024, "book.epub is suspiciously small"


def test_stage4_epub_is_valid_zip(pipeline):
    epub = pipeline["project"] / "output" / "book.epub"
    assert zipfile.is_zipfile(epub), "book.epub is not a valid ZIP/EPUB container"


def test_stage4_epub_contains_opf(pipeline):
    epub = pipeline["project"] / "output" / "book.epub"
    with zipfile.ZipFile(epub) as z:
        names = z.namelist()
    opf_files = [n for n in names if n.endswith(".opf")]
    assert opf_files, f"No OPF file found in EPUB; contents: {names[:20]}"


# ---------------------------------------------------------------------------
# Stage 5: book-epub-validate
# ---------------------------------------------------------------------------

def test_stage5_validation_report_written(pipeline):
    report = pipeline["project"] / "output" / "reports" / "epub-validation.md"
    assert report.exists(), "epub-validation.md was not written"
    assert report.stat().st_size > 0


def test_stage5_epub_passes_epubcheck(pipeline):
    r = pipeline["stage5"]
    report_path = pipeline["project"] / "output" / "reports" / "epub-validation.md"
    report = report_path.read_text() if report_path.exists() else "(report not found)"
    assert r.returncode == 0, (
        f"EPUBCheck reported errors (exit {r.returncode}).\n"
        f"STDOUT:\n{r.stdout}\n"
        f"Report:\n{report}"
    )


# ---------------------------------------------------------------------------
# Stage 7: book-html-to-pdf (skipped without WeasyPrint)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not WEASYPRINT_AVAILABLE, reason="weasyprint not installed")
def test_stage7_exits_cleanly(pipeline):
    r = pipeline["stage7"]
    assert r.returncode == 0, f"html_to_pdf_weasyprint.py failed\nSTDOUT:\n{r.stdout}\nSTDERR:\n{r.stderr}"


@pytest.mark.skipif(not WEASYPRINT_AVAILABLE, reason="weasyprint not installed")
def test_stage7_produces_pdf(pipeline):
    pdf = pipeline["project"] / "output" / "book-print.pdf"
    assert pdf.exists(), "book-print.pdf was not created"
    assert pdf.stat().st_size > 1024, "book-print.pdf is suspiciously small"
    with open(pdf, "rb") as f:
        assert f.read(4) == b"%PDF", "Output file does not start with PDF header"
