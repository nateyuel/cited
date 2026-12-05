"""Text normalization shared by the eval and citation checks."""

import re
import unicodedata

# Named escapes keep the curly quotes visible in the source.
_CURLY = "\N{LEFT SINGLE QUOTATION MARK}\N{RIGHT SINGLE QUOTATION MARK}"
_CURLY += "\N{LEFT DOUBLE QUOTATION MARK}\N{RIGHT DOUBLE QUOTATION MARK}"
_QUOTES = str.maketrans(_CURLY, "''\"\"")
# Models often write a typographic hyphen or dash where the PDF has a plain hyphen.
_DASHES = "\N{HYPHEN}\N{NON-BREAKING HYPHEN}\N{FIGURE DASH}\N{EN DASH}\N{EM DASH}\N{MINUS SIGN}"
_HYPHENS = str.maketrans(_DASHES, "-" * len(_DASHES))


def plain_hyphens(text: str) -> str:
    return text.translate(_HYPHENS)


def normalize(text: str) -> str:
    """Casefold, straighten quotes and dashes, and collapse whitespace, for comparing quotes."""
    text = plain_hyphens(unicodedata.normalize("NFKC", text).translate(_QUOTES))
    return re.sub(r"\s+", " ", text).strip().casefold()
