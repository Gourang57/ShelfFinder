# Code info

This guide explains every part of ShelfFinder in the order a request travels through it.  

1. The big picture

```
Browser ──HTTP GET /?q=pythn──▶ app.py (Flask) ──▶ search.py ──▶ text_utils.py
   ▲                                │                 │      └─▶ edit_distance.py
   └──────── HTML page ◀────────────┘                 └─ word index built at start-up from
                                                         catalog.py ◀── data/library.db (SQLite)
```

- When the app starts, `catalog.py` reads all 200 books from SQLite **once**, and `search.py` builds a **word index**.
- Every search then works in memory, which is why a search takes milliseconds.
- The `evaluation/` scripts use the same `SearchEngine` class as the website, so the measured results describe the real app.

## 2. `shelffinder/text_utils.py`: cleaning text

| Function              | What it does                                                                         | Example                                                                      |
| --------------------- | ------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------- |
| `normalize(text)`   | lower-case, remove accents (é → e) and apostrophes, turn other symbols into spaces | `"Gulliver's Travels: Brontë"` → `"gullivers travels bronte"`          |
| `split_words(text)` | normalize, split into words, drop stop words                                         | `"The C++ Programming Language"` → `["c++", "programming", "language"]` |

**Why:** the catalog and the query must be cleaned the same way, otherwise “Brontë” would never equal “bronte”.
`+` and `#` are kept so that “C++” and “C#” are not confused with “C”.

## 3. `shelffinder/edit_distance.py`: counting letter changes

The **edit distance** between two words is the smallest number of single-letter changes that turn one into the other.
ShelfFinder counts four kinds of change, each costing 1: a missing letter, an extra letter, a wrong letter, and two
neighboring letters swapped. Without the swap rule this is the Levenshtein distance; with it, it is the
*optimal string alignment* form of the Damerau–Levenshtein distance.

### `distance_table(typed, target, count_swaps=True)`

Builds a table with one row per letter of `typed` and one column per letter of `target` (plus an empty row and
column). `table[i][j]` = changes needed to turn the first `i` typed letters into the first `j` target letters.

```
table[i][j] = smallest of
    table[i-1][j]   + 1          delete an extra typed letter
    table[i][j-1]   + 1          insert a missing letter
    table[i-1][j-1] + 0 or 1     keep the letter (if equal) or replace it
    table[i-2][j-2] + 1          swap, only if the last two letters are reversed
```

Worked example, “fier” → “fire” (the bottom-right cell is the answer, 1):

|    | – | f           | i           | r | e           |
| -- | -- | ----------- | ----------- | - | ----------- |
| – | 0  | 1           | 2           | 3 | 4           |
| f  | 1  | **0** | 1           | 2 | 3           |
| i  | 2  | 1           | **0** | 1 | 2           |
| e  | 3  | 2           | 1           | 1 | 1           |
| r  | 4  | 3           | 2           | 1 | **1** |

Without the swap rule the answer would be 2 (replace “e” with “r”, then “r” with “e”), and a 4-letter word is allowed
only 1 change, so “wings of fier” would fail. You can draw this table for any two words on the website’s
**How it works** page.

**Why dynamic programming:** each cell reuses three or four cells that are already filled, so the work is one pass over
the table: `(len(typed) + 1) × (len(target) + 1)` cells. Trying every possible sequence of changes would grow
exponentially.

### `edit_steps()` and `explain_edits()`

`edit_steps` walks back from the bottom-right corner to the top-left, each time moving to the cell the current value
came from. This recovers the actual changes, for example `Swap 'er' to 're'`. The website uses the path to highlight cells.

## 4. `shelffinder/catalog.py`: reading the database

- `Book` is a small *dataclass* with `book_id`, `title`, `author`, `subject`, `shelf`.
- `load_books()` opens `data/library.db` **read-only** (`mode=ro`), runs one `SELECT ... JOIN` query, and returns a list
  of `Book` objects. Read-only matters because Vercel’s file system cannot be written to, and search never needs to write.

The database (created by `scripts/build_database.py`) has two tables, linked by a foreign key:

```
subjects(subject_id PK, name UNIQUE, shelf_prefix UNIQUE)
books(book_id PK, title, author, subject_id FK → subjects.subject_id, shelf UNIQUE)
```

Storing each subject once and pointing to it from `books` avoids repeating subject names (normalization).
The build script uses `?` placeholders in its `INSERT` statements, which prevents SQL injection.

## 5. `shelffinder/search.py`: the search engine

### `allowed_edits(word)`

| Typed word length | Changes allowed |
| ----------------- | --------------- |
| 1–3 letters      | 0               |
| 4–7 letters      | 1               |
| 8 or more letters | 2               |

