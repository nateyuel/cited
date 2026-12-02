"""Text normalization shared by the eval and citation checks."""

import re
import unicodedata

# Named escapes keep the curly quotes visible in the source.
_CURLY = "\N{LEFT SINGLE QUOTATION MARK}\N{RIGHT SINGLE QUOTATION MARK}"
_CURLY += "\N{LEFT DOUBLE QUOTATION MARK}\N{RIGHT DOUBLE QUOTATION MARK}"
_QUOTES = str.maketrans(_CURLY, "''\"\"")


def normalize(text: str) -> str:
    """Casefold, straighten curly quotes and collapse whitespace, for comparing quotes."""
    text = unicodedata.normalize("NFKC", text).translate(_QUOTES)
    return re.sub(r"\s+", " ", text).strip().casefold()
