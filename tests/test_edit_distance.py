"""Tests for text cleaning and edit distance."""

import unittest

from shelffinder.edit_distance import edit_distance, edit_steps, explain_edits
from shelffinder.text_utils import normalize, split_words


class TextUtilsTests(unittest.TestCase):
    def test_normalize_removes_case_accents_and_apostrophes(self):
        self.assertEqual(normalize("Gulliver's Travels: BRONTË"), "gullivers travels bronte")

    def test_split_words_drops_stop_words_but_keeps_cpp(self):
        self.assertEqual(split_words("The C++ Programming Language"), ["c++", "programming", "language"])

    def test_split_words_of_only_punctuation_is_empty(self):
        self.assertEqual(split_words(" -- ! "), [])


class EditDistanceTests(unittest.TestCase):
    def test_each_kind_of_typing_mistake_costs_one(self):
        self.assertEqual(edit_distance("pythn", "python"), 1)  # missing letter
        self.assertEqual(edit_distance("pythoon", "python"), 1)  # extra letter
        self.assertEqual(edit_distance("pyrhon", "python"), 1)  # wrong letter
        self.assertEqual(edit_distance("pyhton", "python"), 1)  # swapped letters

    def test_swap_costs_two_without_the_swap_rule(self):
        self.assertEqual(edit_distance("pyhton", "python", count_swaps=False), 2)

    def test_classic_textbook_example(self):
        self.assertEqual(edit_distance("kitten", "sitting"), 3)

    def test_empty_words(self):
        self.assertEqual(edit_distance("", "abc"), 3)
        self.assertEqual(edit_distance("abc", ""), 3)
        self.assertEqual(edit_distance("", ""), 0)

    def test_distance_is_symmetric(self):
        for a, b in [("fier", "fire"), ("datbase", "database"), ("martian", "martin")]:
            self.assertEqual(edit_distance(a, b), edit_distance(b, a))

    def test_steps_add_up_to_the_distance(self):
        for typed, target in [("kitten", "sitting"), ("opertaing", "operating"), ("abc", "")]:
            changes = [step for step in edit_steps(typed, target) if step[0] != "keep"]
            self.assertEqual(len(changes), edit_distance(typed, target))

    def test_explanations_are_readable(self):
        self.assertEqual(explain_edits("pythn", "python"), ["Insert the missing letter 'o' (letter 5 of 'python')"])
        self.assertEqual(explain_edits("python", "python"), [])


if __name__ == "__main__":
    unittest.main()
