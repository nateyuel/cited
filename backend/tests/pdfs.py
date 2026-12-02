"""Build small PDFs for tests."""

import pymupdf


def make_pdf(
    pages: list[list[str]], *, header: str | None = None, page_numbers: bool = False
) -> bytes:
    """One PDF page per entry; each string becomes a separate text block.

    `header` is repeated at the top of every page and `page_numbers` adds a
    "Page N" footer, like the running headers and footers of a report.
    """
    doc = pymupdf.open()
    for number, blocks in enumerate(pages, start=1):
        page = doc.new_page()
        if header:
            page.insert_textbox(pymupdf.Rect(72, 20, 520, 45), header, fontsize=9)
        if page_numbers:
            page.insert_textbox(pymupdf.Rect(72, 800, 520, 825), f"Page {number}", fontsize=9)
        y = 72.0
        for text in blocks:
            rect = pymupdf.Rect(72, y, 520, y + 60)
            page.insert_textbox(rect, text, fontsize=11)
            y += 80
    data: bytes = doc.tobytes()
    doc.close()
    return data
