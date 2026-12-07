"""Finding and ranking books for a query, with or without typo tolerance.

How a search works (the same four steps are shown on the website's
"How it works" page):

1. Clean the query and split it into words (text_utils.split_words).
2. For every typed word, find the catalog words it could mean:
   - if the word exists in the catalog exactly, use it as typed;
   - otherwise, in typo-tolerant mode only, accept catalog words that are
     within a small number of letter changes (edit_distance.edit_distance).
3. Keep only the books that contain every typed word (or a close spelling).
4. Rank the books: fewest letter changes first, then shorter (more specific)
   titles, then alphabetical order.

Exact search uses the same steps but skips the "close spelling" part, so the
only difference between the two modes is how a single word is compared.
"""

from collections import defaultdict
from dataclasses import dataclass

from .edit_distance import edit_distance
from .text_utils import normalize, split_words

MAX_QUERY_WORDS = 6  # longer queries are cut, which keeps every search fast
MAX_RESULTS = 10


def allowed_edits(word):
    """Return how many letter mistakes to forgive in a typed word.

    Short words get no tolerance because many short words look alike
    ("cat", "car", "bat"). The limits used here (one change from 4 letters,
    two changes from 8 letters) follow the default typo-tolerance settings
    of the commercial search service Algolia.
    """
    if len(word) >= 8:
        return 2
    if len(word) >= 4:
        return 1
    return 0


@dataclass(frozen=True)
class WordMatch:
    """How one typed word was matched to a word of a book."""

    typed: str  # what the reader typed, for example "pythn"
    matched: str  # the catalog word it was matched to, for example "python"
    edits: int  # letter changes between the two; 0 means an exact match


@dataclass(frozen=True)
class SearchResult:
    """A book found by a search, with an explanation of why it matched."""

    book: object  # a catalog.Book
    matches: tuple  # one WordMatch per typed word

    @property
    def total_edits(self):
        return sum(match.edits for match in self.matches)

    @property
    def corrections(self):
        """Only the typed words that were matched to a different spelling."""
        return [match for match in self.matches if match.edits > 0]


class SearchEngine:
    """Holds the catalog and a word index, and answers search queries."""

    def __init__(self, books, edit_rule=allowed_edits, count_swaps=True):
        """Build the word index once, so that each search is fast.

        edit_rule and count_swaps can be changed to test other settings;
        the evaluation script uses this to compare alternatives.
        """
        self.books = list(books)
        self.edit_rule = edit_rule
        self.count_swaps = count_swaps

        self.book_by_id = {}
        self.words_of_book = {}  # book id -> set of words in its title and author
        self.title_length = {}  # book id -> number of words in its title
        # The word index works like the index at the back of a textbook:
