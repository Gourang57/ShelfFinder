"""Create the test queries used to evaluate ShelfFinder.

Run from the project folder:

    python evaluation/make_test_queries.py

What it does
1. Picks 60 books from the catalog by simple random sampling. The random
   generator starts from a fixed seed, so anyone who runs this script gets
   exactly the same sample and the same typing mistakes.
2. For each book, writes a correctly spelled query: the first three
   significant words of its title (as a reader would usually type them).
3. Writes a misspelled copy of that query by putting one kind of typing
   mistake into one of its words, chosen at random among the words that have
   at least four letters. Each of the five kinds is used for 12 books.
4. Adds one query for each of 30 well-known books that this library does
   NOT have. The right answer for these is "no books found"; they show
   whether forgiving mistakes makes the search invent matches.

Output: evaluation/test_queries.csv (150 queries)
"""

import csv
import random
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))  # lets Python find the shelffinder package

from shelffinder.catalog import load_books  # noqa: E402
from shelffinder.edit_distance import edit_distance  # noqa: E402
from shelffinder.search import SearchEngine  # noqa: E402
from shelffinder.text_utils import normalize, split_words  # noqa: E402

SEED = 2026
SAMPLE_SIZE = 60
WORDS_PER_QUERY = 3
OUTPUT_PATH = PROJECT_ROOT / "evaluation" / "test_queries.csv"

# Keys next to each other on a QWERTY keyboard. Extra and wrong letters are
# taken from a key's neighbors, because that is how most slips of the finger happen.
KEYBOARD_NEIGHBORS = {
    "q": "wa", "w": "qeas", "e": "wrsd", "r": "etdf", "t": "ryfg",
    "y": "tugh", "u": "yihj", "i": "uojk", "o": "ipkl", "p": "ol",
    "a": "qwsz", "s": "awedxz", "d": "serfcx", "f": "drtgvc", "g": "ftyhbv",
    "h": "gyujnb", "j": "huikmn", "k": "jiolm", "l": "kop",
    "z": "asx", "x": "zsdc", "c": "xdfv", "v": "cfgb", "b": "vghn",
    "n": "bhjm", "m": "njk",
}


def letter_positions(word):
    return [i for i, letter in enumerate(word) if letter in KEYBOARD_NEIGHBORS]


def missing_letter(word, rng):
    i = rng.randrange(len(word))
    return word[:i] + word[i + 1 :]


def extra_letter(word, rng):
    i = rng.choice(letter_positions(word))  # the key the reader meant to press
    extra = rng.choice(KEYBOARD_NEIGHBORS[word[i]])  # a neighboring key, pressed as well
    return word[: i + 1] + extra + word[i + 1 :]


def wrong_letter(word, rng):
    i = rng.choice(letter_positions(word))
    return word[:i] + rng.choice(KEYBOARD_NEIGHBORS[word[i]]) + word[i + 1 :]


def swapped_letters(word, rng):
    positions = [i for i in range(len(word) - 1) if word[i] != word[i + 1]]
    i = rng.choice(positions)
    return word[:i] + word[i + 1] + word[i] + word[i + 2 :]


SINGLE_MISTAKES = [missing_letter, extra_letter, wrong_letter, swapped_letters]


def two_mistakes(word, rng):
    first, second = rng.sample(SINGLE_MISTAKES, 2)  # two different kinds of mistake
    return second(first(word, rng), rng)


# Real, popular books that are not in the demo catalog (title, author).
ABSENT_BOOKS = [
    ("Harry Potter and the Chamber of Secrets", "J. K. Rowling"),
    ("The Da Vinci Code", "Dan Brown"),
    ("Gone Girl", "Gillian Flynn"),
    ("The Hunger Games", "Suzanne Collins"),
    ("The Fault in Our Stars", "John Green"),
    ("The Girl on the Train", "Paula Hawkins"),
    ("The Hitchhiker's Guide to the Galaxy", "Douglas Adams"),
    ("A Thousand Splendid Suns", "Khaled Hosseini"),
    ("The Book Thief", "Markus Zusak"),
    ("Becoming", "Michelle Obama"),
    ("Educated", "Tara Westover"),
    ("The Silent Patient", "Alex Michaelides"),
    ("Where the Crawdads Sing", "Delia Owens"),
    ("The Midnight Library", "Matt Haig"),
    ("The Monk Who Sold His Ferrari", "Robin Sharma"),
    ("2 States", "Chetan Bhagat"),
    ("The Palace of Illusions", "Chitra Banerjee Divakaruni"),
    ("The Immortals of Meluha", "Amish Tripathi"),
    ("The Secret", "Rhonda Byrne"),
    ("Eat That Frog!", "Brian Tracy"),
    ("The Power of Now", "Eckhart Tolle"),
    ("Dune", "Frank Herbert"),
    ("The Martian", "Andy Weir"),
    ("Ready Player One", "Ernest Cline"),
    ("Norwegian Wood", "Haruki Murakami"),
    ("Shantaram", "Gregory David Roberts"),
    ("Ikigai", "Héctor García, Francesc Miralles"),
    ("Sophie's World", "Jostein Gaarder"),
    ("The Little Prince", "Antoine de Saint-Exupéry"),
    ("The Shadow Lines", "Amitav Ghosh"),
]

# Kind of mistake -> (function that makes it, letter changes it should cause)
TYPO_TYPES = {
    "missing letter": (missing_letter, 1),
    "extra letter": (extra_letter, 1),
    "wrong letter": (wrong_letter, 1),
    "swapped letters": (swapped_letters, 1),
    "two mistakes": (two_mistakes, 2),
}


def make_typo(word, typo_type, rng):
    """Apply one kind of typing mistake, retrying until it has the intended size."""
    make, expected_changes = TYPO_TYPES[typo_type]
    for _attempt in range(100):
        typo = make(word, rng)
        if typo != word and edit_distance(typo, word) == expected_changes:
            return typo
    raise ValueError(f"could not make a '{typo_type}' typo for {word!r}")


def build_queries(books, rng):
    """Return the list of query rows (two per sampled book)."""
    engine = SearchEngine(books)  # used only to check whether a typo is a real catalog word
    sample = rng.sample(books, SAMPLE_SIZE)  # simple random sampling without replacement
    type_names = list(TYPO_TYPES)
    rows = []

    for position, book in enumerate(sample):
        words = split_words(book.title)[:WORDS_PER_QUERY]
        typo_type = type_names[position % len(type_names)]  # 12 books per kind of mistake

        long_words = [word for word in words if len(word) >= 4 and letter_positions(word)]
        original = rng.choice(long_words) if long_words else max(words, key=len)
        typo = make_typo(original, typo_type, rng)
        misspelled = list(words)
        misspelled[words.index(original)] = typo

        common = {"book_id": book.book_id, "book_title": book.title}
        rows.append(
            {
                **common,
                "query_id": f"Q{len(rows) + 1:03d}",
                "query_type": "correct",
                "typo_type": "none",
                "original_word": "",
                "typed_word": "",
                "real_word_error": "",
                "query": " ".join(words),
            }
        )
        rows.append(
            {
                **common,
                "query_id": f"Q{len(rows) + 1:03d}",
                "query_type": "misspelled",
                "typo_type": typo_type,
                "original_word": original,
                "typed_word": typo,
                # A typo that happens to be another catalog word cannot be
                # caught, because correctly spelled words are trusted as typed.
                "real_word_error": "yes" if typo in engine.word_index else "no",
                "query": " ".join(misspelled),
            }
        )

    catalog_titles = {normalize(book.title) for book in books}
    for title, _author in ABSENT_BOOKS:
        if normalize(title) in catalog_titles:
            raise ValueError(f"'{title}' is in the catalog, so it cannot be an absent book")
        rows.append(
            {
                "query_id": f"Q{len(rows) + 1:03d}",
                "book_id": "",
                "book_title": title,
                "query_type": "absent",
                "typo_type": "none",
                "original_word": "",
                "typed_word": "",
                "real_word_error": "",
                "query": " ".join(split_words(title)[:WORDS_PER_QUERY]),
            }
        )
    return rows


COLUMNS = [
    "query_id", "book_id", "query_type", "typo_type", "original_word",
    "typed_word", "real_word_error", "query", "book_title",
]


def main():
    rows = build_queries(load_books(), random.Random(SEED))
    with open(OUTPUT_PATH, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(
        f"Wrote {len(rows)} queries ({SAMPLE_SIZE} sampled books x 2, "
        f"plus {len(ABSENT_BOOKS)} books the library does not have) to {OUTPUT_PATH.name}."
    )


if __name__ == "__main__":
    main()
