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

These are the default limits of the commercial search service Algolia. Short words get no tolerance because many
short words look alike (cat, car, bat).

### `SearchEngine.__init__(books)`

Builds the **word index**: a dictionary from each word to the set of book ids that contain it, like the index at the back
of a textbook. It also stores each book’s words and title length. This is done once, at start-up.

### `SearchEngine.candidate_words(typed, tolerant)`

Returns the catalog words that the typed word may mean, with their edit counts:

1. If `typed` is in the index → `{typed: 0}`. Correct words are **trusted as typed**, so typo tolerance can never change
   the results of a correctly spelled query.
2. Exact mode → `{}` (no candidates).
3. Typo-tolerant mode → every index word within `allowed_edits(typed)` changes. Words whose length differs by more than
   the limit are skipped without computing the table (if two words differ in length by 3 letters, at least 3 changes
   are needed).

### `SearchEngine.search(query, tolerant=True)`

1. `split_words(query)`, keeping at most six words.
2. `candidate_words()` for each word.
3. For each word, the union of the books containing any of its candidates; then the **intersection** across words,
   so a book must match every typed word (AND logic, as most library catalogs do).
4. For each matching book, record which spelling matched each typed word (`WordMatch`), then sort by total changes,
   title length, and title. Return the top 10 as `SearchResult` objects.

Exact and typo-tolerant search share all of this code; only step 2 differs. That is what makes the comparison fair.

### `did_you_mean(query, results)`

Rewrites the query with the corrections used by the best result, keeping stop words: `wings of fier` → `wings of fire`.
It is shown as a suggestion link rather than applied silently, because a typo can turn one real word into another.

## 6. `app.py`: the web application

| Route                            | Function                | Shows                                                                           |
| -------------------------------- | ----------------------- | ------------------------------------------------------------------------------- |
| `/`                            | `search_page()`       | the search form, exact and typo-tolerant results side by side, “Did you mean” |
| `/how-it-works`                | `how_it_works_page()` | the four steps, the limits, and the edit-distance table for two words           |
| `/evaluation`                  | `evaluation_page()`   | the experiment results from `evaluation/results/summary.json`                 |
| `/api/search?q=...&mode=exact` | `search_api()`        | the same search as JSON                                                         |
| any other path                   | `page_not_found()`    | a 404 page                                                                      |

Points worth knowing:

- `engine = SearchEngine(load_books())` runs once, when the module is loaded, not per request.
- `read_text()` trims input and limits it to 100 characters; `first_word()` limits the table to 20 letters.
- Templates use Jinja2, which **escapes** everything it prints, so a query such as `<script>` is shown as text and not
  run (protection against cross-site scripting). A test checks this.
- `static_folder="public"` lets Flask serve `public/style.css` on your computer; on Vercel the CDN serves it.
- `STUDENT_NAME` at the top of the file is shown in the page footer.

## 7. Templates and style

- `templates/base.html`: the layout shared by all pages (header, navigation, footer).
- `templates/_results.html`: a *macro* (a reusable piece of template) that draws a list of books.
- `templates/index.html`, `how_it_works.html`, `evaluation.html`, `not_found.html`: one file per page.
- `public/style.css`: all styling. The site uses no JavaScript, so it works on any device and is easy to explain.

## 8. `evaluation/`: the experiment

| File                     | Role                                                                                                                                                                                                                                                                                                                                                                                                        |
| ------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `make_test_queries.py` | Draws 60 books by simple random sampling (seed 2026). For each: a correct query (first three significant title words) and a misspelled copy with one kind of typing mistake: missing, extra (neighboring key), wrong (neighboring key), swapped letters, or two mistakes, 12 books each. Adds 30 real books the library does not have. Each typo is checked to have exactly the intended number of changes. |
| `run_evaluation.py`    | Runs all 150 queries through both methods (300 searches), records the rank of the intended book, Success@1, Success@3, results shown, false matches and time (mean of 20 repetitions). Runs McNemar’s test and a sensitivity analysis of four settings. Writes `results/`.                                                                                                                               |
| `significance.py`      | `wilson_interval()` (95% confidence interval for a proportion) and `mcnemar_test()` (paired comparison of two methods on the same queries).                                                                                                                                                                                                                                                             |

**McNemar’s test in one sentence:** only the queries where the two methods disagree matter; if both methods were equally
good, those disagreements would split about 50–50, so a 53–0 split is extremely unlikely to be chance (p < .001).

## 9. `tests/`: automated tests

Run `python -m unittest discover tests -v`. The 35 tests check: text cleaning, edit distance (including the
textbook example kitten → sitting = 3, empty words, symmetry), search behavior (AND logic, author search, ranking,
no-tolerance for 3-letter words, correct words never corrected), statistics, every page and the API, HTML escaping,
and the 404 page.

## 10. Performance

- Exact search: a dictionary lookup per word, about 0.01 ms.
- Typo-tolerant search for a misspelled word: up to one table per catalog word (796 distinct words), reduced by the
  length filter; about 7 ms on a laptop. Each table costs `O(m × n)` for words of length m and n.
- For catalogs of hundreds of thousands of books, the next step would be an index of letter groups (n-grams) or a
  BK-tree, so that most words are never compared (see the report’s recommendations).

## 11. Common changes

| Change                                | Where                                                         |
| ------------------------------------- | ------------------------------------------------------------- |
| Add or edit books                     | `data/books.csv`, then `python scripts/build_database.py` |
| Change how many mistakes are forgiven | `allowed_edits()` in `shelffinder/search.py`              |
| Turn the swap rule off                | `SearchEngine(books, count_swaps=False)` in `app.py`      |
| Change example queries or footer name | constants at the top of `app.py`                            |
| Rerun the experiment                  | `python evaluation/run_evaluation.py`                       |
