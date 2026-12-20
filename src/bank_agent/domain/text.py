"""Normalización de texto compartida por ámbito, embeddings falsos y pruebas."""

import re
import unicodedata

_NON_ALNUM = re.compile(r"[^0-9a-z]+")


def normalize_words(text: str) -> tuple[str, ...]:
    """Minúsculas, sin tildes ni puntuación; palabras separadas por espacios."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    without_marks = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return tuple(word for word in _NON_ALNUM.split(without_marks) if word)
