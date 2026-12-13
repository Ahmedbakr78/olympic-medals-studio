"""Unit tests for the two Wikipedia medal-table layouts (same output columns)."""
import unittest

from bs4 import BeautifulSoup

from src.clean_wikipedia import parse_rank_nation_table, parse_rank_noc_table

ROWS = """
<tr><td>1</td><th>United States</th><td>11</td><td>7</td><td>2</td><td>20</td></tr>
<tr><td rowspan="2">2</td><th>Greece *</th><td>10</td><td>18</td><td>19</td><td>47</td></tr>
<tr><th>Germany [ A ]</th><td>6</td><td>5</td><td>2</td><td>13</td></tr>
<tr><th>Totals (3 entries)</th><td>27</td><td>30</td><td>23</td><td>80</td></tr>
"""


def table(team_header: str):
    html = f"""
    <table>
      <tr><th>Rank</th><th>{team_header}</th><th>Gold</th><th>Silver</th><th>Bronze</th><th>Total</th></tr>
      {ROWS}
    </table>"""
    return BeautifulSoup(html, "lxml").find("table")


class MedalLayoutTest(unittest.TestCase):
    def test_rank_nation_layout(self):
        rows = parse_rank_nation_table(table("Nation"), 1896, "fixture.html")
        self.assertEqual(len(rows), 4)
        self.assertEqual([r["row_kind"] for r in rows], ["data", "data", "data", "summary"])
        self.assertEqual(rows[0]["team_name"], "United States")
        self.assertEqual(rows[1]["team_name"], "Greece")
        self.assertEqual(rows[1]["markers"], "*")
        # the rowspan rank is expanded instead of dropping the Germany row
        self.assertEqual(rows[2]["team_name"], "Germany")
        self.assertEqual(rows[2]["rank_official"], 2)
        self.assertIsNone(rows[3]["rank_official"])

    def test_rank_noc_layout(self):
        rows = parse_rank_noc_table(table("NOC"), 1896, "fixture.html")
        self.assertEqual(rows[0]["layout"], "rank_noc")
        self.assertEqual(len(rows), 4)

    def test_both_layouts_return_same_columns(self):
        a = parse_rank_nation_table(table("Nation"), 1896, "fixture.html")[0]
        b = parse_rank_noc_table(table("NOC"), 1896, "fixture.html")[0]
        self.assertEqual(set(a.keys()), set(b.keys()))

    def test_markers_removed_from_names(self):
        for row in parse_rank_nation_table(table("Nation"), 1896, "fixture.html"):
            self.assertNotIn("*", row["team_name"])
            self.assertNotIn("[", row["team_name"])


if __name__ == "__main__":
    unittest.main()
