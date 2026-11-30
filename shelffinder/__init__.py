"""ShelfFinder: a library catalog search that still finds books when the
reader makes a typing mistake.

The package is split into four small modules, each with one job:

    text_utils.py     turns raw text into clean, comparable words
    edit_distance.py  counts the letter changes between two words
    catalog.py        reads the books from the SQLite database
    search.py         finds and ranks books for a query (exact or typo-tolerant)
"""
