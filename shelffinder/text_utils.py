"""Turning raw text into clean, comparable words.

Both the catalog (titles and authors) and the reader's query pass through
the same steps, so that "Brontë", "BRONTE" and "bronte" all become the same
word before any comparison happens.
"""

import re
import unicodedata

# Very common words that do not help identify a book. A reader who types
# "the guide" and a reader who types "guide" are looking for the same thing.
STOP_WORDS = frozenset(
    {"a", "an", "and", "at", "by", "for", "from", "in", "is", "of", "on", "or", "the", "to", "with"}
)

# Anything that is not a letter, a digit, "+" or "#" separates two words.
# "+" and "#" are kept so that "C++" and "C#" stay different from "C".
_SEPARATORS = re.compile(r"[^a-z0-9+#]+")


def normalize(text):
    """Return lower-case text with accents and apostrophes removed.

    >>> normalize("Gulliver's Travels: Brontë")
    'gullivers travels bronte'
    """
    # NFKD splits "ë" into "e" + a separate accent mark, which we then drop.
    decomposed = unicodedata.normalize("NFKD", text)
    without_accents = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    lowered = without_accents.lower().replace("'", "").replace("\u2019", "")
    return _SEPARATORS.sub(" ", lowered).strip()


def split_words(text):
    """Split text into searchable words, leaving out stop words.

    >>> split_words("The C++ Programming Language")
    ['c++', 'programming', 'language']
    """
    words = []
    for word in normalize(text).split():
        has_letter_or_digit = any(ch.isalnum() for ch in word)
        if word not in STOP_WORDS and has_letter_or_digit:
            words.append(word)
    return words
