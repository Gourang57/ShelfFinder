"""Create the SQLite database (data/library.db) from data/books.csv.

Run this from the project folder whenever you change books.csv:

    python scripts/build_database.py

The database has two tables:

    subjects (subject_id PK, name, shelf_prefix)
    books    (book_id PK, title, author, subject_id FK -> subjects, shelf)

Keeping subjects in their own table means each subject name is stored once,
and every book points to it with a foreign key.
"""

import csv
import sqlite3
from contextlib import closing
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = PROJECT_ROOT / "data" / "books.csv"
DB_PATH = PROJECT_ROOT / "data" / "library.db"

SCHEMA = """
CREATE TABLE subjects (
    subject_id   INTEGER PRIMARY KEY,
    name         TEXT NOT NULL UNIQUE,
    shelf_prefix TEXT NOT NULL UNIQUE      -- for example PRG for Programming
);

CREATE TABLE books (
    book_id    INTEGER PRIMARY KEY,
    title      TEXT NOT NULL,
    author     TEXT NOT NULL,
    subject_id INTEGER NOT NULL REFERENCES subjects (subject_id),
    shelf      TEXT NOT NULL UNIQUE         -- for example PRG-014
);
"""


def read_books(csv_path=CSV_PATH):
    """Read books.csv and check that every row is complete."""
    with open(csv_path, newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    for line_number, row in enumerate(rows, start=2):  # line 1 is the header
        missing = [column for column, value in row.items() if not (value or "").strip()]
