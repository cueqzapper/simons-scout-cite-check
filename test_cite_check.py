import json, os, tempfile, unittest
import cite_check as c


class T(unittest.TestCase):
    def test_canon(self):
        for raw, want in [("7,500", "7500"), ("7.500", "7500"), ("7 500", "7500"), ("1'000'000", "1000000"),
                          ("2,5", "2.5"), ("2.50", "2.5"), ("0.600", "0.6"), ("44.00", "44")]:
            self.assertEqual(c.canon(raw), want, raw)

    def test_numbers_skip_small_integers_urls_and_words(self):
        got = c.numbers_in("1. Over 7,500 files, 90+% of them, EUR 2.5, GS1 and J582, https://x.example/2024/99")
        self.assertEqual(got, ["7500", "90", "2.5"])

    def test_urls_trailing_punctuation_and_duplicates(self):
        self.assertEqual(c.urls_in("([a](https://a.example/x)). https://a.example/x, http://no.example"),
                         ["https://a.example/x"])

    def test_check_maps_numbers_to_sources(self):
        pages = {"https://a.example": (200, "price 29 EUR", ""), "https://b.example": (404, "", "HTTPError")}
        r = c.check("costs 29 for 3000 firms", list(pages), fetcher=pages.get)
        self.assertEqual(r["numbers"], {"29": [1], "3000": []})
        self.assertEqual(r["not_found"], ["3000"])

    def test_refuses_http_and_private_addresses(self):
        for u in ("http://example.org", "https://127.0.0.1/", "https://10.0.0.1/", "https://[::1]/",
                  "https://169.254.169.254/latest", "file:///etc/passwd"):
            with self.assertRaises(ValueError, msg=u):
                c.public_https(u)
            self.assertEqual(c.fetch(u)[1], "")

    def test_html_scripts_are_removed(self):
        t = c.to_text(b"<html><script>var a=12345</script><p>12 &amp; 34</p></html>", "text/html")
        self.assertNotIn("12345", t)
        self.assertIn("12 & 34", t)

    def test_bot_wall_pages(self):
        self.assertTrue(c.bot_wall("Validating your request ... set up Anubis to protect the server"))
        self.assertTrue(c.bot_wall("Verifying your connection..."))
        self.assertFalse(c.bot_wall("Prices: 29 EUR a month"))
        self.assertFalse(c.bot_wall("checking your browser " + "x " * 5000))

    def test_json_input_and_calc(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "r.json")
            with open(p, "w") as f:
                json.dump({"customers": 3000, "wtp_usd_month": 29, "cost_usd_month": 8, "lease_token": "lt_999999",
                           "sources": [{"url": "https://a.example", "title": "t 77777"}]}, f)
            text, urls, calc = c.load(p)
        self.assertEqual(urls, ["https://a.example"])
        self.assertNotIn("999999", text)
        self.assertEqual(calc["size_usd_year"], 1044000)
        self.assertEqual(calc["margin_10pct_usd_year"], 75600)


if __name__ == "__main__":
    unittest.main()
