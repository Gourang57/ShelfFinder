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
    """McNemar's test comparing the two methods on one type of query."""
    by_query = {}
    for row in rows:
        if row["query_type"] == query_type:
            by_query.setdefault(row["query_id"], {})[row["method"]] = row["success_at_3"]
    pairs = list(by_query.values())
    table = {
        "both_succeeded": sum(p["exact"] and p["tolerant"] for p in pairs),
        "only_exact": sum(p["exact"] and not p["tolerant"] for p in pairs),
        "only_tolerant": sum(p["tolerant"] and not p["exact"] for p in pairs),
        "both_failed": sum(not p["exact"] and not p["tolerant"] for p in pairs),
    }
    test = mcnemar_test(table["only_exact"], table["only_tolerant"])
    return {**table, **test}


def failure_reason(query, row, engine):
    """Explain in one sentence why a search missed the intended book."""
    rank = row["rank"]
    if query["query_type"] == "misspelled":
        typed, original = query["typed_word"], query["original_word"]
        if query["real_word_error"] == "yes":
            return f'"{typed}" is itself a word in the catalog, so it was trusted as typed'
        changes = edit_distance(typed, original, engine.count_swaps)
        limit = engine.edit_rule(typed)
        if changes > limit:
            return (
                f'"{typed}" is {changes} changes from "{original}", but a '
                f"{len(typed)}-letter word is allowed only {limit}"
            )
    if rank is None:
        return "the intended book was not among the results"
    return f"found at rank {rank}: other books matched with fewer changes or shorter titles"


def evaluate_variants(books, queries):
    """Sensitivity analysis: typo-tolerant search under different settings."""
    summaries = []
    for name, description, rule, count_swaps in VARIANTS:
        engine = SearchEngine(books, edit_rule=rule, count_swaps=count_swaps)
        rows = run_queries(engine, queries, methods=["tolerant"], measure_time=False)
        misspelled = summarize([r for r in rows if r["query_type"] == "misspelled"])
        correct = summarize([r for r in rows if r["query_type"] == "correct"])
        absent = summarize_absent([r for r in rows if r["query_type"] == "absent"])
        by_type = {}
        for row in rows:
            if row["query_type"] == "misspelled":
                by_type.setdefault(row["typo_type"], 0)
                by_type[row["typo_type"]] += row["success_at_3"]
        summaries.append(
            {
                "name": name,
                "description": description,
                "misspelled": misspelled,
                "correct": correct,
                "absent": absent,
                "success_at_3_by_typo_type": by_type,
            }
        )
    return summaries


def percent(count, total):
    return f"{count} ({100 * count / total:.1f}%)" if total else "0"


def write_markdown(summary, path):
    """Write the summary tables as a Markdown file."""
    lines = [
        "# Evaluation summary",
        "",
        f"Generated: {summary['generated']}  ",
        f"Computer: {summary['environment']}",
        "",
        f"Catalog: {summary['catalog_size']} books. Sample: {summary['sample_books']} books, "
        f"{summary['query_count']} queries ({summary['correct_queries']} correct + "
        f"{summary['misspelled_queries']} misspelled + {summary['absent_queries']} for books "
        f"the library does not have), {summary['search_count']} searches.",
        "",
        "## Results by query type and method",
        "",
        "| Query type | Method | n | Success@1 | Success@3 | 95% CI (Success@3) | Zero results | Wrong first result | Mean results shown | Mean time (ms) |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for group in summary["by_group"]:
        n = group["n"]
        lines.append(
            f"| {group['query_type']} | {METHOD_NAMES[group['method']]} | {n} | "
            f"{percent(group['success_at_1'], n)} | {percent(group['success_at_3'], n)} | "
            f"{group['ci_low_pct']:.1f}% to {group['ci_high_pct']:.1f}% | "
            f"{percent(group['zero_results'], n)} | {percent(group['wrong_first_result'], n)} | "
            f"{group['mean_results']:.2f} | {group['mean_time_ms']:.3f} |"
        )

    lines += [
        "",
        "## Books the library does not have (right answer: no results)",
        "",
        "| Method | n | False matches (some book shown) | Mean results shown |",
        "|---|---|---|---|",
    ]
    for group in summary["absent"]:
        lines.append(
            f"| {METHOD_NAMES[group['method']]} | {group['n']} | "
            f"{percent(group['false_matches'], group['n'])} | {group['mean_results']:.2f} |"
        )

    lines += [
        "",
        "## Misspelled queries: Success@3 by kind of mistake",
        "",
        "| Kind of mistake | n | Exact search | Typo-tolerant search | Without the swap rule |",
        "|---|---|---|---|---|",
    ]
    for item in summary["by_typo_type"]:
        n = item["n"]
        lines.append(
            f"| {item['typo_type']} | {n} | {percent(item['exact'], n)} | "
            f"{percent(item['tolerant'], n)} | {percent(item['without_swap_rule'], n)} |"
        )

    for query_type in ["misspelled", "correct"]:
        test = summary["mcnemar"][query_type]
        lines += [
            "",
            f"## McNemar's test: {query_type} queries (outcome: Success@3)",
            "",
            "| | Typo-tolerant succeeded | Typo-tolerant failed |",
            "|---|---|---|",
            f"| Exact succeeded | {test['both_succeeded']} | {test['only_exact']} |",
            f"| Exact failed | {test['only_tolerant']} | {test['both_failed']} |",
            "",
        ]
        if test["b"] + test["c"] == 0:
            lines.append("The methods never disagreed (b + c = 0), so there is no evidence of a difference (p = 1).")
        else:
            lines.append(
                f"b = {test['b']}, c = {test['c']}; chi-square (continuity corrected) = "
                f"{test['chi_square']:.3f}, df = 1, p {format_p(test['p_chi_square'])}; "
                f"exact binomial p {format_p(test['p_exact'])}."
            )

    lines += [
        "",
        "## Sensitivity analysis: typo-tolerant search with different settings",
        "",
        "| Setting | Rule | Misspelled Success@1 | Misspelled Success@3 | Wrong first result | Correct Success@3 | False matches (absent books) |",
        "|---|---|---|---|---|---|---|",
    ]
    for variant in summary["variants"]:
        mis, cor, absent = variant["misspelled"], variant["correct"], variant["absent"]
        lines.append(
            f"| {variant['name']} | {variant['description']} | {percent(mis['success_at_1'], mis['n'])} | "
            f"{percent(mis['success_at_3'], mis['n'])} | {percent(mis['wrong_first_result'], mis['n'])} | "
            f"{percent(cor['success_at_3'], cor['n'])} | {percent(absent['false_matches'], absent['n'])} |"
        )

    lines += [
        "",
        "## Searches that did not place the intended book in the top three",
        "",
        "(Exact search on misspelled queries is not listed: it fails by design.)",
        "",
        "| Query | Kind | Method | Typed query | Intended book | Rank | Reason |",
        "|---|---|---|---|---|---|---|",
    ]
    for item in summary["failures"]:
        lines.append(
            f"| {item['query_id']} | {item['kind']} | {METHOD_NAMES[item['method']]} | {item['query']} | "
            f"{item['book_title']} | {item['rank'] or 'not found'} | {item['reason']} |"
        )
    lines += [
        "",
        "## Books the library does not have, but a book was shown anyway",
        "",
        "| Query | Method | Typed query | Book searched for | First result shown | Results |",
        "|---|---|---|---|---|---|",
    ]
    for item in summary["false_matches"]:
        lines.append(
            f"| {item['query_id']} | {METHOD_NAMES[item['method']]} | {item['query']} | "
            f"{item['book_title']} | {item['top_result']} | {item['results']} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    books = load_books()
    queries = read_queries()
    engine = SearchEngine(books)
    rows = run_queries(engine, queries)

    by_group = []
    for query_type in ["correct", "misspelled"]:
        for method in METHODS:
            group = [r for r in rows if r["query_type"] == query_type and r["method"] == method]
            by_group.append({"query_type": query_type, "method": method, **summarize(group)})

    variants = evaluate_variants(books, queries)
    no_swap = next(v for v in variants if v["name"] == "Without the swap rule")
    by_typo_type = []
    for typo_type in ["missing letter", "extra letter", "wrong letter", "swapped letters", "two mistakes"]:
        group = [r for r in rows if r["typo_type"] == typo_type]
        by_typo_type.append(
            {
                "typo_type": typo_type,
                "n": len(group) // len(METHODS),
                "exact": sum(r["success_at_3"] for r in group if r["method"] == "exact"),
                "tolerant": sum(r["success_at_3"] for r in group if r["method"] == "tolerant"),
                "without_swap_rule": no_swap["success_at_3_by_typo_type"].get(typo_type, 0),
            }
        )

    absent = [
        {"method": method, **summarize_absent(
            [r for r in rows if r["query_type"] == "absent" and r["method"] == method])}
        for method in METHODS
    ]
    false_matches = [
        {key: row[key] for key in ["query_id", "method", "query", "book_title", "top_result", "results"]}
        for row in rows
        if row["false_match"]
    ]

    queries_by_id = {q["query_id"]: q for q in queries}
    failures = []
    for row in rows:
        if row["query_type"] == "absent":
            continue  # reported separately as false matches
        exact_on_typo = row["method"] == "exact" and row["query_type"] == "misspelled"
        if not row["success_at_3"] and not exact_on_typo:
            query = queries_by_id[row["query_id"]]
            kind = row["query_type"] if row["typo_type"] == "none" else f"misspelled ({row['typo_type']})"
            failures.append(
                {
                    "query_id": row["query_id"],
                    "kind": kind,
                    "method": row["method"],
                    "query": row["query"],
                    "book_title": row["book_title"],
                    "rank": row["rank"],
                    "reason": failure_reason(query, row, engine),
                }
            )

    summary = {
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "environment": f"{platform.system()} {platform.machine()}, Python {platform.python_version()}",
        "catalog_size": len(books),
        "sample_books": len({q["book_id"] for q in queries if q["book_id"]}),
        "query_count": len(queries),
        "correct_queries": sum(q["query_type"] == "correct" for q in queries),
        "misspelled_queries": sum(q["query_type"] == "misspelled" for q in queries),
        "absent_queries": sum(q["query_type"] == "absent" for q in queries),
        "real_word_errors": sum(q["real_word_error"] == "yes" for q in queries),
        "search_count": len(rows),
        "repetitions_per_timing": REPETITIONS,
        "by_group": by_group,
        "absent": absent,
        "by_typo_type": by_typo_type,
        "mcnemar": {
            "misspelled": paired_test(rows, "misspelled"),
            "correct": paired_test(rows, "correct"),
        },
        "variants": variants,
        "failures": failures,
        "false_matches": false_matches,
    }

    RESULTS_DIR.mkdir(exist_ok=True)
    with open(RESULTS_DIR / "query_results.csv", "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, "rank": row["rank"] or "", "time_ms": f"{row['time_ms']:.4f}"})
    (RESULTS_DIR / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    write_markdown(summary, RESULTS_DIR / "summary.md")

    for group in by_group:
        print(
            f"{group['query_type']:>10} | {METHOD_NAMES[group['method']]:<21} | "
            f"Success@3 {percent(group['success_at_3'], group['n']):>12} | "
            f"mean time {group['mean_time_ms']:.3f} ms"
        )
    for group in absent:
        print(
            f"{'absent':>10} | {METHOD_NAMES[group['method']]:<21} | "
            f"false matches {group['false_matches']} of {group['n']}"
        )
    test = summary["mcnemar"]["misspelled"]
    print(f"McNemar (misspelled): b = {test['b']}, c = {test['c']}, exact p {format_p(test['p_exact'])}")
    print(f"Results written to {RESULTS_DIR}")


if __name__ == "__main__":
    main()
