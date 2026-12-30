"""Tests for the search engine, using a tiny catalog made just for testing."""

import unittest

from evaluation.significance import mcnemar_test, wilson_interval
from shelffinder.catalog import Book, load_books
from shelffinder.search import SearchEngine, allowed_edits, did_you_mean

TEST_BOOKS = [
    Book(1, "Python Crash Course", "Eric Matthes", "Programming", "PRG-001"),
    Book(2, "Head First Python", "Paul Barry", "Programming", "PRG-002"),
    Book(3, "Animal Farm", "George Orwell", "World Literature", "LIT-001"),
    Book(4, "Clean Code", "Robert C. Martin", "Software Engineering", "SWE-001"),
    Book(5, "Wings of Fire", "A. P. J. Abdul Kalam", "Indian Writing", "IND-001"),
    Book(6, "Learning Python", "Mark Lutz", "Programming", "PRG-003"),
]


class AllowedEditsTests(unittest.TestCase):
    def test_limits_grow_with_word_length(self):
        self.assertEqual(allowed_edits("cat"), 0)
        self.assertEqual(allowed_edits("code"), 1)
        self.assertEqual(allowed_edits("pythons"), 1)
        self.assertEqual(allowed_edits("database"), 2)


class SearchEngineTests(unittest.TestCase):
    def setUp(self):
        self.engine = SearchEngine(TEST_BOOKS)

    def titles(self, query, tolerant=True):
        return [result.book.title for result in self.engine.search(query, tolerant=tolerant)]

    def test_exact_search_misses_a_misspelled_word(self):
        self.assertEqual(self.titles("pythn crash course", tolerant=False), [])

    def test_tolerant_search_forgives_one_missing_letter(self):
        self.assertEqual(self.titles("pythn crash course"), ["Python Crash Course"])

    def test_tolerant_search_forgives_swapped_letters(self):
        self.assertEqual(self.titles("wings of fier"), ["Wings of Fire"])

    def test_every_word_must_match(self):
        self.assertEqual(self.titles("python farm"), [])

    def test_author_names_are_searchable(self):
        self.assertEqual(self.titles("orwell"), ["Animal Farm"])

    def test_shorter_titles_rank_first_when_corrections_are_equal(self):
        self.assertEqual(
            self.titles("python"),
            ["Learning Python", "Head First Python", "Python Crash Course"],
        )

    def test_correctly_spelled_words_are_never_corrected(self):
        # "code" exists in the catalog, so it is not also read as "core", "cove", etc.
        self.assertEqual(self.engine.candidate_words("code", tolerant=True), {"code": 0})

    def test_three_letter_words_get_no_tolerance(self):
        # "fir" is one letter short of "fire", but words of 1-3 letters must be exact.
        self.assertEqual(self.titles("wings fir"), [])

    def test_empty_and_stop_word_queries_return_nothing(self):
        self.assertEqual(self.titles(""), [])
        self.assertEqual(self.titles("the of and"), [])

    def test_corrections_explain_the_match(self):
        result = self.engine.search("pythn crash course")[0]
        self.assertEqual([(fix.typed, fix.matched, fix.edits) for fix in result.corrections], [("pythn", "python", 1)])

    def test_did_you_mean_keeps_stop_words(self):
        results = self.engine.search("wings of fier")
        self.assertEqual(did_you_mean("wings of fier", results), "wings of fire")
        self.assertIsNone(did_you_mean("wings of fire", self.engine.search("wings of fire")))


class CatalogTests(unittest.TestCase):
    def test_database_contains_the_full_catalog(self):
        books = load_books()
        self.assertEqual(len(books), 200)
        self.assertEqual(len({book.shelf for book in books}), 200)


class StatisticsTests(unittest.TestCase):
    def test_mcnemar_with_no_disagreements(self):
        self.assertEqual(mcnemar_test(0, 0)["p_exact"], 1.0)

    def test_mcnemar_exact_p_value(self):
        # 10 disagreements, all in one direction: p = 2 x 0.5^10
        self.assertAlmostEqual(mcnemar_test(0, 10)["p_exact"], 2 / 1024)

    def test_wilson_interval_stays_between_0_and_1(self):
        low, high = wilson_interval(60, 60)
        self.assertLessEqual(high, 1.0)
        self.assertGreater(low, 0.9)


if __name__ == "__main__":
    unittest.main()
