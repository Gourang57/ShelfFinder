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
                table[i - 1][j] + 1,  # delete an extra typed letter
                table[i][j - 1] + 1,  # insert a missing letter
                table[i - 1][j - 1] + (0 if same_letter else 1),  # keep or replace
            )
            if (
                count_swaps
                and i > 1
                and j > 1
                and typed[i - 1] == target[j - 2]
                and typed[i - 2] == target[j - 1]
            ):
                table[i][j] = min(table[i][j], table[i - 2][j - 2] + 1)  # swapped pair
    return table


def edit_distance(typed, target, count_swaps=True):
    """Return the number of single-letter changes between two words.

    >>> edit_distance("pythn", "python")
    1
    >>> edit_distance("pyhton", "python")
    1
    >>> edit_distance("pyhton", "python", count_swaps=False)
    2
    """
    return distance_table(typed, target, count_swaps)[-1][-1]


def edit_steps(typed, target, count_swaps=True):
    """Return the cheapest sequence of changes, first to last.

    Each step is a tuple (action, i, j): the action ("keep", "insert",
    "delete", "replace" or "swap") and the table cell it leads to, where i
    letters of `typed` have become j letters of `target`.

    It starts at the bottom-right corner of the table and walks backwards,
    each time moving to the neighboring cell the current value came from.
    """
    table = distance_table(typed, target, count_swaps)
    steps = []
    i, j = len(typed), len(target)

    while i > 0 or j > 0:
        current = table[i][j]
        if i > 0 and j > 0 and typed[i - 1] == target[j - 1] and current == table[i - 1][j - 1]:
            action, back_i, back_j = "keep", 1, 1  # letters already match
        elif (
            count_swaps
            and i > 1
            and j > 1
            and typed[i - 1] == target[j - 2]
            and typed[i - 2] == target[j - 1]
            and current == table[i - 2][j - 2] + 1
        ):
            action, back_i, back_j = "swap", 2, 2
        elif i > 0 and j > 0 and current == table[i - 1][j - 1] + 1:
            action, back_i, back_j = "replace", 1, 1
        elif j > 0 and current == table[i][j - 1] + 1:
            action, back_i, back_j = "insert", 0, 1
        else:
            action, back_i, back_j = "delete", 1, 0
        steps.append((action, i, j))
        i, j = i - back_i, j - back_j

    steps.reverse()  # we collected the steps from the end of the word
    return steps


def explain_edits(typed, target, count_swaps=True):
    """Describe, in plain English, the changes that turn `typed` into `target`.

    >>> explain_edits("pythn", "python")
    ["Insert the missing letter 'o' (letter 5 of 'python')"]
    >>> explain_edits("pyhton", "python")
    ["Swap 'ht' to 'th' (letters 3-4 of 'pyhton')"]
    """
    messages = []
    for action, i, j in edit_steps(typed, target, count_swaps):
        if action == "insert":
            messages.append(f"Insert the missing letter '{target[j - 1]}' (letter {j} of '{target}')")
        elif action == "delete":
            messages.append(f"Delete the extra letter '{typed[i - 1]}' (letter {i} of '{typed}')")
        elif action == "replace":
            messages.append(f"Replace '{typed[i - 1]}' with '{target[j - 1]}' (letter {i} of '{typed}')")
        elif action == "swap":
            messages.append(
                f"Swap '{typed[i - 2]}{typed[i - 1]}' to '{target[j - 2]}{target[j - 1]}' "
                f"(letters {i - 1}-{i} of '{typed}')"
            )
    return messages
