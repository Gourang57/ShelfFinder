"""Edit distance: the smallest number of single-letter changes that turn
one word into another.

ShelfFinder counts four kinds of change, each costing 1. They match the four
kinds of typing mistake that Damerau (1964) found behind most misspellings:

    missing letter    "pythn"   -> "python"   (insert the letter)
    extra letter      "pythoon" -> "python"   (delete the letter)
    wrong letter      "pyrhon"  -> "python"   (replace the letter)
    swapped letters   "pyhton"  -> "python"   (swap two neighboring letters)

Without the fourth rule this is the classic Levenshtein distance
(Levenshtein, 1966), in which a swap costs 2. With it, it is the "optimal
string alignment" form of the Damerau-Levenshtein distance. Both are computed
with dynamic programming (Wagner & Fischer, 1974): we fill a table in which
every cell reuses the answers of its neighbors instead of trying every
possible sequence of changes.

The evaluation script also runs the search with count_swaps=False to measure
how much the fourth rule helps.
"""


def distance_table(typed, target, count_swaps=True):
    """Build the dynamic-programming table for two words.

    table[i][j] is the number of changes needed to turn the first i letters
    of `typed` into the first j letters of `target`. The bottom-right cell is
    therefore the distance between the two complete words.
    """
    rows = len(typed) + 1
    cols = len(target) + 1
    table = [[0] * cols for _ in range(rows)]

    # First column: turning i typed letters into an empty word = i deletions.
    for i in range(rows):
        table[i][0] = i
    # First row: turning an empty word into j target letters = j insertions.
    for j in range(cols):
        table[0][j] = j

    for i in range(1, rows):
        for j in range(1, cols):
            same_letter = typed[i - 1] == target[j - 1]
            table[i][j] = min(
