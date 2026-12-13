"""Regression tests: country mapping, comparability, raw-file tampering and code columns."""
import logging
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pandas as pd

from src import provenance
from src.analyze import analyze
from src.common import load_config, read_table
from src.team_mapping import build_team_mapping

LOG = logging.getLogger("tests")
LOG.addHandler(logging.NullHandler())
LOG.propagate = False


def mapping_for(*teams: str) -> pd.DataFrame:
    countries = pd.DataFrame([
        {"cca3": "VGB", "name_common": "British Virgin Islands", "name_official": "Virgin Islands", "cioc": "IVB"},
        {"cca3": "VIR", "name_common": "United States Virgin Islands",
         "name_official": "Virgin Islands of the United States", "cioc": "ISV"},
        {"cca3": "RUS", "name_common": "Russia", "name_official": "Russian Federation", "cioc": "RUS"},
    ])
    medals = pd.DataFrame([{"team_name": t, "team_raw": t, "games_year": 1988} for t in teams])
    return build_team_mapping(medals, countries, load_config(), LOG).set_index("team_name")


class TeamMappingTest(unittest.TestCase):
    def test_virgin_islands_is_the_us_team(self):
        self.assertEqual(mapping_for("Virgin Islands").loc["Virgin Islands", "mapped_cca3"], "VIR")

    def test_soviet_union_maps_to_russia_but_is_not_comparable(self):
        row = mapping_for("Soviet Union").loc["Soviet Union"]
        self.assertEqual((row["mapped_cca3"], row["mapping_type"]), ("RUS", "successor"))
        medals = pd.DataFrame([{
            "games_year": 1980, "mapped_cca3": row["mapped_cca3"], "mapping_type": row["mapping_type"],
            "team_name": "Soviet Union", "country_name": "Russia", "region": "Europe",
            "subregion": "Eastern Europe", "flag_emoji": "", "gold": 80, "silver": 69, "bronze": 46,
            "total_calc": 195, "population_year": 139e6, "gdp_year": 1e12,
        }])
        eff = analyze(medals, load_config(), LOG)["efficiency_ranking"].iloc[0]
        self.assertFalse(eff["efficiency_comparable"])
        self.assertTrue(pd.isna(eff["medals_per_million"]))
        self.assertTrue(pd.isna(eff["rank_per_million"]))


class ManifestTest(unittest.TestCase):
    def test_tampered_raw_file_is_detected_and_hash_is_not_rewritten(self):
        cfg = load_config()
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(provenance, "ROOT", Path(tmp)):
            path = provenance.save_raw(cfg, "countries", "countries", b"[1]", "json", "http://example.test")
            provenance.set_raw_rows(cfg, path, 1)
            self.assertTrue(provenance.verify_manifest(cfg)["hash_ok"].all())
            path.write_bytes(b"[2]")
            provenance.set_raw_rows(cfg, path, 2)
            provenance.save_raw(cfg, "countries", "countries", b"[2]", "json", "http://example.test")
            self.assertFalse(provenance.verify_manifest(cfg)["hash_ok"].any())


class CodeColumnTest(unittest.TestCase):
    def test_round_trip_keeps_namibia_and_leading_zeros(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "countries.csv"
            pd.DataFrame([{"cca2": "NA", "ccn3": "516", "area": 1.0},
                          {"cca2": "AF", "ccn3": "004", "area": None}]).to_csv(path, index=False)
            back = read_table(path)
        self.assertEqual(back["cca2"].tolist(), ["NA", "AF"])
        self.assertEqual(back["ccn3"].tolist(), ["516", "004"])
        self.assertTrue(pd.isna(back["area"].iloc[1]))


if __name__ == "__main__":
    unittest.main()
