# ShelfFinder: typo-tolerant library book search

ShelfFinder is a small library catalog search, written in Python, that still finds a book when the title is misspelled.
Type `pythn crash course` and an ordinary exact search finds nothing; ShelfFinder finds **Python Crash Course** and tells
you that it read “pythn” as “python”.

It has three parts:

1. **A web app** (Flask) that shows exact search and typo-tolerant search side by side.
2. **A teaching page** that draws the edit-distance table for any two words, so we can see how the method works.
3. **An experiment** that measures how much typo tolerance helps, using 150 test queries and McNemar’s test.

![Search page: exact search finds nothing for ](docs/screenshot.jpg)

## Key results

| Queries                                                  | Exact search    | Typo-tolerant search |
| -------------------------------------------------------- | --------------- | -------------------- |
| 60 correctly spelled                                     | 60 found (100%) | 60 found (100%)      |
| 60 misspelled (one typing mistake)                       | 0 found (0%)    | 53 found (88.3%)     |
| 30 books the library does not have (should find nothing) | 0 wrong matches | 1 wrong match        |

“Found” means the intended book was among the first three results. McNemar’s exact test on the misspelled
queries: p < .001. Full tables are on the website’s **Evaluation** page and in
[evaluation/results/summary.md](evaluation/results/summary.md).

## How it works, in four steps

1. **Clean the query:** lower-case, remove accents and punctuation, split into words, drop words such as “the” and “of”.
2. **Look up each word:** a word that exists in the catalog is used as typed. A word that does not exist is compared with
   every catalog word using the **Damerau–Levenshtein edit distance**: the number of missing, extra, wrong, or swapped
   letters between two words. Up to 1 change is allowed in words of 4–7 letters and 2 changes in longer words.
3. **Keep books that match every word**, exactly or through a close spelling.
4. **Rank the books:** fewest changes first, then shorter titles, then alphabetical order.

Project structure

```
app.py                     Flask web app: pages and the JSON API (Vercel runs this file)
shelffinder/
    text_utils.py          cleaning text and splitting it into words
    edit_distance.py       edit-distance table, distance, and plain-English explanation
    catalog.py             reads books from the SQLite database
    search.py              word index, exact and typo-tolerant search, ranking
templates/                 HTML pages (Jinja2)
public/style.css           the stylesheet (served by Vercel's CDN)
data/
    books.csv              the catalog: 200 real books (shelf codes are invented)
    library.db             SQLite database built from books.csv
scripts/build_database.py  creates library.db from books.csv
evaluation/
    make_test_queries.py   creates the 150 test queries (fixed random seed)
    test_queries.csv       the test queries
    run_evaluation.py      runs the experiment and writes results/
    significance.py        McNemar's test and confidence intervals
    results/               query_results.csv, summary.json, summary.md
tests/                     35 automated tests (unittest)
docs/                      code walkthrough and deployment guide
requirements.txt           Python packages needed (Flask)
```

## Run it on your computer

You need Python 3.9 or newer.

**Windows (Command Prompt or PowerShell)**

```
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

**macOS or Linux**

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Then open [http://127.0.0.1:5000](http://127.0.0.1:5000). Press `Ctrl+C` in the terminal to stop the server.
If port 5000 is busy (common on macOS, where AirPlay uses it), run `flask --app app run --port 5001` instead.

## Run the tests and the experiment

```
python -m unittest discover tests -v        # 35 tests, takes under a second
python evaluation/make_test_queries.py      # recreates test_queries.csv (same result every time)
python evaluation/run_evaluation.py         # reruns the experiment and rewrites evaluation/results/
```

After changing `data/books.csv`, rebuild the database with `python scripts/build_database.py`.

## Deploy

The app deploys to Vercel without any configuration file: Vercel detects the Flask `app` in
`app.py`, installs `requirements.txt`, and serves `public/` from its CDN.

## Tech stack

Python 3 · Flask 3 · SQLite · Jinja2 templates · HTML and CSS (no JavaScript) · unittest · Vercel

## Data and references

Book titles and authors are real bibliographic data; subjects and shelf codes were assigned for this demo.
The method builds on Levenshtein (1966), Damerau (1964), and Wagner and Fischer (1974); the word-length limits follow
the default typo-tolerance settings of Algolia (`minWordSizefor1Typo = 4`, `minWordSizefor2Typos = 8`).
The full reference list is in the project report.
