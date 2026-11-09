"""Run the experiment: every test query through exact and typo-tolerant search.

Run from the project folder (after make_test_queries.py):

    python evaluation/run_evaluation.py

For every query and method it records:
    rank         position of the intended book in the results (blank = not found)
    success@1    the intended book is the first result
    success@3    the intended book is among the first three results
    results      how many books were shown (at most 10)
    false_match  for a book the library does not have: some book was shown anyway
    time_ms      average time of one search, measured over 20 repetitions

Outputs, in evaluation/results/:
    query_results.csv   one row per query and method
    summary.json        all summary tables (also shown on the website)
    summary.md          the same tables, readable in any text editor
"""

import csv
import json
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))  # lets Python find the project's packages

from evaluation.significance import format_p, mcnemar_test, wilson_interval  # noqa: E402
from shelffinder.catalog import load_books  # noqa: E402
from shelffinder.edit_distance import edit_distance  # noqa: E402
from shelffinder.search import SearchEngine, allowed_edits  # noqa: E402

QUERIES_PATH = PROJECT_ROOT / "evaluation" / "test_queries.csv"
RESULTS_DIR = PROJECT_ROOT / "evaluation" / "results"
REPETITIONS = 20  # each search is timed this many times and averaged
METHODS = ["exact", "tolerant"]
METHOD_NAMES = {"exact": "Exact search", "tolerant": "Typo-tolerant search"}


def strict_rule(word):
    """Alternative setting: never more than one change, whatever the length."""
    return 1 if len(word) >= 4 else 0


def loose_rule(word):
    """Alternative setting: two changes for every word of four letters or more."""
    return 2 if len(word) >= 4 else 0


# Settings compared in the sensitivity analysis. Only one thing changes at a time.
VARIANTS = [
    ("ShelfFinder default", "1 change in 4-7 letter words, 2 in longer words; a swap counts as 1",
     allowed_edits, True),
    ("Without the swap rule", "Same limits, but a swap counts as 2 changes (plain Levenshtein)",
     allowed_edits, False),
    ("Strict limit", "At most 1 change in any word of 4+ letters", strict_rule, True),
    ("Loose limit", "Up to 2 changes in any word of 4+ letters", loose_rule, True),
]


def read_queries():
    with open(QUERIES_PATH, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def find_rank(results, book_id):
    """1-based position of the book in the results, or None if it is missing."""
    for position, result in enumerate(results, start=1):
        if result.book.book_id == book_id:
            return position
    return None


def time_search(engine, query, tolerant):
    start = time.perf_counter()
    for _ in range(REPETITIONS):
        engine.search(query, tolerant=tolerant)
    return (time.perf_counter() - start) * 1000 / REPETITIONS


def run_queries(engine, queries, methods=METHODS, measure_time=True):
    """Search every query with every method and return one row per search."""
    rows = []
    for query in queries:
        # Queries for books the library does not have carry no book id.
        target = int(query["book_id"]) if query["book_id"] else None
        for method in methods:
            results = engine.search(query["query"], tolerant=(method == "tolerant"))
            rank = find_rank(results, target) if target else None
            rows.append(
                {
                    "query_id": query["query_id"],
                    "query_type": query["query_type"],
                    "typo_type": query["typo_type"],
                    "method": method,
                    "query": query["query"],
                    "book_title": query["book_title"],
                    "rank": rank,
                    "success_at_1": rank == 1,
                    "success_at_3": rank is not None and rank <= 3,
                    "results": len(results),
                    "wrong_first_result": target is not None and bool(results) and rank != 1,
                    "false_match": target is None and bool(results),
                    "top_result": results[0].book.title if results else "",
                    "time_ms": time_search(engine, query["query"], method == "tolerant")
                    if measure_time
                    else None,
                }
            )
    return rows


def summarize(rows):
    """Counts and percentages for a group of searches."""
    n = len(rows)
    hits_1 = sum(row["success_at_1"] for row in rows)
    hits_3 = sum(row["success_at_3"] for row in rows)
    low, high = wilson_interval(hits_3, n)
    timed = [row["time_ms"] for row in rows if row["time_ms"] is not None]
    return {
        "n": n,
        "success_at_1": hits_1,
        "success_at_3": hits_3,
        "success_at_3_pct": 100 * hits_3 / n if n else 0.0,
        "ci_low_pct": 100 * low,
        "ci_high_pct": 100 * high,
        "zero_results": sum(row["results"] == 0 for row in rows),
        "wrong_first_result": sum(row["wrong_first_result"] for row in rows),
        "mean_results": sum(row["results"] for row in rows) / n if n else 0.0,
        "mean_time_ms": sum(timed) / len(timed) if timed else None,
    }


def summarize_absent(rows):
    """For books the library does not have, the right answer is no results."""
    n = len(rows)
    return {
        "n": n,
        "false_matches": sum(row["false_match"] for row in rows),
        "mean_results": sum(row["results"] for row in rows) / n if n else 0.0,
    }


def paired_test(rows, query_type):
