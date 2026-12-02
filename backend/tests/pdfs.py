"""Build small PDFs for tests."""

import pymupdf


def make_pdf(pages: list[list[str]]) -> bytes:
    """One PDF page per entry; each string becomes a separate text block."""
    doc = pymupdf.open()
    for blocks in pages:
        page = doc.new_page()
        y = 72.0
        for text in blocks:
            rect = pymupdf.Rect(72, y, 520, y + 60)
            page.insert_textbox(rect, text, fontsize=11)
            y += 80
    data: bytes = doc.tobytes()
    doc.close()
    return data
