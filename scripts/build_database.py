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
        if missing:
            raise ValueError(f"books.csv line {line_number}: empty {', '.join(missing)}")
    return rows


def build_database(rows, db_path=DB_PATH):
    """Create a fresh database file containing the given book rows."""
    db_path = Path(db_path)
    if db_path.exists():
        db_path.unlink()  # start from an empty file every time

    # Each subject gets a number; its shelf prefix is the part of the shelf
    # code before the dash ("PRG-014" -> "PRG").
    subject_ids = {}
    for row in rows:
        if row["subject"] not in subject_ids:
            subject_ids[row["subject"]] = (len(subject_ids) + 1, row["shelf"].split("-")[0])

    with closing(sqlite3.connect(db_path)) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(SCHEMA)
        # "?" placeholders let SQLite insert the values safely, which
        # prevents SQL injection even if a title contains quote marks.
        connection.executemany(
            "INSERT INTO subjects (subject_id, name, shelf_prefix) VALUES (?, ?, ?)",
            [(number, name, prefix) for name, (number, prefix) in subject_ids.items()],
        )
        connection.executemany(
            "INSERT INTO books (book_id, title, author, subject_id, shelf) VALUES (?, ?, ?, ?, ?)",
            [
                (
                    int(row["book_id"]),
                    row["title"].strip(),
                    row["author"].strip(),
                    subject_ids[row["subject"]][0],
                    row["shelf"].strip(),
                )
                for row in rows
            ],
        )
        connection.commit()
    return len(rows), len(subject_ids)


if __name__ == "__main__":
    book_count, subject_count = build_database(read_books())
    print(f"Created {DB_PATH.name}: {book_count} books in {subject_count} subjects.")
