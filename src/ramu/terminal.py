"""Shared terminal-safe text presentation."""
import unicodedata


def safe_preview(text: str) -> str:
    return "".join(
        c if unicodedata.category(c) != "Cc" or c in "\n\t" else repr(c)[1:-1]
        for c in text
    )
