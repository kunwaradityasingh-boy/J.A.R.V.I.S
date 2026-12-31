"""Tests for Step 3: RAG 2.0 DOCX/PPTX/CSV extraction, hybrid IDF scoring, and mtime cache."""

import zipfile

from jarvis.memory.rag import LocalRAGv2


def test_rag_v2_reads_docx_pptx_and_csv_with_citations(tmp_path):
    # Minimal .docx
    docx_path = tmp_path / "notes.docx"
    with zipfile.ZipFile(docx_path, "w") as zf:
        zf.writestr(
            "word/document.xml",
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            "<w:body><w:p><w:r><w:t>Binary search runs in logarithmic time.</w:t></w:r></w:p></w:body>"
            "</w:document>",
        )

    # Minimal .pptx
    pptx_path = tmp_path / "slides.pptx"
    with zipfile.ZipFile(pptx_path, "w") as zf:
        zf.writestr(
            "ppt/slides/slide2.xml",
            '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
            'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            "<a:t>Normalization reduces database redundancy.</a:t></p:sld>",
        )

    # CSV
    csv_path = tmp_path / "metrics.csv"
    csv_path.write_text("service,latency_ms\ngateway,42\n", encoding="utf-8")

    rag = LocalRAGv2(tmp_path)

    r_docx = rag.search("logarithmic binary search")
    assert r_docx and r_docx[0].source == "notes.docx"

    r_pptx = rag.search("database redundancy normalization")
    assert r_pptx and r_pptx[0].source == "slides.pptx"
    assert r_pptx[0].page == 2
    assert r_pptx[0].citation() == "slides.pptx#page-2"

    r_csv = rag.search("gateway latency")
    assert r_csv and r_csv[0].source == "metrics.csv"

    # Incremental cache populated
    assert len(rag._cache) == 3
