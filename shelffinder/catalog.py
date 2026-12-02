"""Reading the library catalog from the SQLite database.

The database file (data/library.db) is created from data/books.csv by
scripts/build_database.py. The web app only ever reads it.
"""

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "library.db"


@dataclass(frozen=True)
class Book:
    """One book in the library catalog."""

    book_id: int
    title: str
    author: str
    subject: str
    shelf: str  # where the book is kept, for example "PRG-014"


# A JOIN brings the subject name from the `subjects` table into each row.
_SELECT_BOOKS = """
    SELECT b.book_id, b.title, b.author, s.name, b.shelf
    FROM books AS b
    JOIN subjects AS s ON s.subject_id = b.subject_id
    ORDER BY b.book_id
"""


def load_books(db_path=DEFAULT_DB_PATH):
    """Return every book in the database as a list of Book objects."""
    db_path = Path(db_path).resolve()
    if not db_path.exists():
        raise FileNotFoundError(
            f"{db_path} not found. Create it with: python scripts/build_database.py"
        )
    # "mode=ro" opens the file read-only. On Vercel the server's files cannot
    # be changed, and a search engine never needs to write to the catalog.
    read_only_uri = f"{db_path.as_uri()}?mode=ro"
    with closing(sqlite3.connect(read_only_uri, uri=True)) as connection:
        rows = connection.execute(_SELECT_BOOKS).fetchall()
    return [Book(*row) for row in rows]
