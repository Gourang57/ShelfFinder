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
