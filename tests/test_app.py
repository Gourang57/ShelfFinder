"""Tests for the web pages and the JSON API, using Flask's test client."""

import unittest

from app import app


class WebAppTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_home_page_loads(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Find library books", response.data)

    def test_search_shows_both_columns_and_a_suggestion(self):
        page = self.client.get("/?q=pythn+crash+course").get_data(as_text=True)
        self.assertIn("Exact search", page)
        self.assertIn("Typo-tolerant search", page)
        self.assertIn("Python Crash Course", page)
        self.assertIn("Did you mean", page)

    def test_user_input_is_escaped(self):
        page = self.client.get("/?q=<script>alert(1)</script>").get_data(as_text=True)
        self.assertNotIn("<script>alert(1)</script>", page)

    def test_api_returns_json(self):
        data = self.client.get("/api/search?q=pythn&mode=tolerant").get_json()
        self.assertEqual(data["mode"], "tolerant")
        self.assertGreater(data["count"], 0)
        self.assertEqual(data["results"][0]["corrections"][0]["matched"], "python")

    def test_api_exact_mode(self):
        data = self.client.get("/api/search?q=pythn&mode=exact").get_json()
        self.assertEqual(data["count"], 0)

    def test_how_it_works_page_draws_the_table(self):
        page = self.client.get("/how-it-works?typed=fier&target=fire").get_data(as_text=True)
        self.assertIn("dp-table", page)
        self.assertIn("would match", page)

    def test_evaluation_page_loads(self):
        response = self.client.get("/evaluation")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Success@3", response.data)

    def test_stylesheet_is_served(self):
        response = self.client.get("/style.css")
        self.assertEqual(response.status_code, 200)
        response.close()

    def test_unknown_page_returns_404(self):
        self.assertEqual(self.client.get("/no-such-page").status_code, 404)


if __name__ == "__main__":
    unittest.main()
