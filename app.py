"""ShelfFinder web application, built with Flask.

Pages
    /               search: exact and typo-tolerant results side by side
    /how-it-works   explains the method and draws the edit-distance table
    /evaluation     results of the experiment in the evaluation/ folder
    /api/search     the same search as JSON, for use by other programs

Run it on your own computer:
    pip install -r requirements.txt
    python app.py            then open http://127.0.0.1:5000

On Vercel nothing needs to be started: Vercel finds the `app` object below.
"""

import json
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from shelffinder.catalog import load_books
from shelffinder.edit_distance import distance_table, edit_steps, explain_edits
from shelffinder.search import SearchEngine, allowed_edits, did_you_mean
from shelffinder.text_utils import normalize

# Shown in the footer of every page.
STUDENT_NAME = "Gourang Kumar"
PROGRAM_NAME = "BCA Major Project, Amity University Online"

MAX_QUERY_LENGTH = 100  # characters; longer input is cut off
MAX_WORD_LENGTH = 20  # keeps the table on the "How it works" page readable

EXAMPLE_QUERIES = [
    "pythn crash course",
    "opertaing system concepts",
    "wings of fier",
    "atomic habbits",
    "malgudi dyas",
]

SUMMARY_PATH = Path(__file__).resolve().parent / "evaluation" / "results" / "summary.json"

# On your computer, Flask serves the stylesheet from public/. On Vercel,
# files in public/ are served directly by Vercel's content delivery network.
app = Flask(__name__, static_folder="public", static_url_path="")

# Load the catalog and build the word index once, when the app starts,
# instead of repeating that work for every search.
engine = SearchEngine(load_books())


def read_text(name, default=""):
    """Read a value from the URL (for example ?q=python), trimmed and length-limited."""
    return request.args.get(name, default).strip()[:MAX_QUERY_LENGTH]


def first_word(text):
    """Clean the text the same way as the search does and keep its first word."""
    words = normalize(text).split()
    return words[0][:MAX_WORD_LENGTH] if words else ""


def result_to_dict(result):
    """Convert a SearchResult into plain data that can be sent as JSON."""
    book = result.book
    return {
        "book_id": book.book_id,
        "title": book.title,
        "author": book.author,
        "subject": book.subject,
        "shelf": book.shelf,
        "corrections": [
            {"typed": fix.typed, "matched": fix.matched, "edits": fix.edits}
            for fix in result.corrections
        ],
    }


@app.context_processor
def page_details():
    """Values available in every template (used by the footer)."""
    return {
        "student_name": STUDENT_NAME,
        "program_name": PROGRAM_NAME,
        "book_count": len(engine.books),
    }


@app.route("/")
def search_page():
    query = read_text("q")
    exact_results = engine.search(query, tolerant=False) if query else []
    tolerant_results = engine.search(query, tolerant=True) if query else []
    return render_template(
        "index.html",
        active="search",
        query=query,
        exact_results=exact_results,
        tolerant_results=tolerant_results,
        suggestion=did_you_mean(query, tolerant_results),
        examples=EXAMPLE_QUERIES,
    )


@app.route("/how-it-works")
def how_it_works_page():
    typed = first_word(read_text("typed", "pythn"))
    target = first_word(read_text("target", "python"))
    table = distance_table(typed, target)
    steps = edit_steps(typed, target)
    path = {(0, 0)} | {(i, j) for _action, i, j in steps}
    return render_template(
        "how_it_works.html",
        active="how",
        typed=typed,
        target=target,
        table=table,
        path=path,
        distance=table[-1][-1],
        explanations=explain_edits(typed, target),
        limit=allowed_edits(typed),
    )


@app.route("/evaluation")
def evaluation_page():
    summary = None
    if SUMMARY_PATH.exists():
        summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    return render_template("evaluation.html", active="evaluation", summary=summary)


@app.route("/api/search")
def search_api():
    """Example: /api/search?q=pythn&mode=exact  (mode defaults to tolerant)."""
    query = read_text("q")
    tolerant = request.args.get("mode", "tolerant") != "exact"
    results = engine.search(query, tolerant=tolerant)
    return jsonify(
        {
            "query": query,
            "mode": "tolerant" if tolerant else "exact",
            "count": len(results),
            "did_you_mean": did_you_mean(query, results),
            "results": [result_to_dict(result) for result in results],
        }
    )


@app.errorhandler(404)
def page_not_found(_error):
    return render_template("not_found.html"), 404


if __name__ == "__main__":
    # debug=True reloads the app when you save a file. Use it only on your own computer.
    app.run(debug=True)
