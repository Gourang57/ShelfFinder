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
        # for every word, it lists the books in which that word appears.
        self.word_index = defaultdict(set)

        for book in self.books:
            title_words = split_words(book.title)
            words = set(title_words) | set(split_words(book.author))
            self.book_by_id[book.book_id] = book
            self.words_of_book[book.book_id] = words
            self.title_length[book.book_id] = len(title_words)
            for word in words:
                self.word_index[word].add(book.book_id)

    def candidate_words(self, typed, tolerant):
        """Return {catalog word: letter changes} for words `typed` may mean."""
        if typed in self.word_index:
            # Correctly spelled catalog words are trusted as typed. This is
            # why typo tolerance cannot change results for correct queries.
            return {typed: 0}
        if not tolerant:
            return {}

        limit = self.edit_rule(typed)
        candidates = {}
        for word in self.word_index:
            # If the lengths differ by more than the limit, the words need
            # more changes than allowed, so we can skip the full calculation.
            if abs(len(word) - len(typed)) > limit:
                continue
            edits = edit_distance(typed, word, self.count_swaps)
            if edits <= limit:
                candidates[word] = edits
        return candidates

    def search(self, query, tolerant=True, max_results=MAX_RESULTS):
        """Return a ranked list of SearchResult objects for the query."""
        typed_words = split_words(query)[:MAX_QUERY_WORDS]
        if not typed_words:
            return []

        # Step 2: possible meanings of every typed word.
        options = [(typed, self.candidate_words(typed, tolerant)) for typed in typed_words]

        # Step 3: books that contain every typed word (or a close spelling).
        matching_ids = None
        for _typed, candidates in options:
            books_with_word = set()
            for word in candidates:
                books_with_word |= self.word_index[word]
            if matching_ids is None:
                matching_ids = books_with_word
            else:
                matching_ids &= books_with_word  # set intersection = "AND"

        results = []
        for book_id in matching_ids:
            book_words = self.words_of_book[book_id]
            matches = []
            for typed, candidates in options:
                # If several spellings fit this book, keep the closest one.
                edits, word = min(
                    (count, word) for word, count in candidates.items() if word in book_words
                )
                matches.append(WordMatch(typed, word, edits))
            results.append(SearchResult(self.book_by_id[book_id], tuple(matches)))

        # Step 4: rank the books.
        results.sort(
            key=lambda result: (
                result.total_edits,
                self.title_length[result.book.book_id],
                result.book.title,
            )
        )
        return results[:max_results]


def did_you_mean(query, results):
    """Rewrite the query with the corrections used by the best result.

    Returns None when the best result needed no corrections. The website
    shows this as a suggestion instead of silently changing the search,
    because a typo can turn one real word into another ("form" / "farm").
    """
    if not results or not results[0].corrections:
        return None
    fixes = {match.typed: match.matched for match in results[0].corrections}
    return " ".join(fixes.get(word, word) for word in normalize(query).split())
