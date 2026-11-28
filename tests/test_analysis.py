import json
import math
from unittest.mock import patch

from or_discovery.analysis import analyze_csv
from or_discovery.errors import DataImportError
from or_discovery.ingest import import_dataset

from tests.helpers import FileTestCase, asset


class AnalysisTests(FileTestCase):
    def profile(self, content, **options):
        path = self.write("input.csv", content, options.get("encoding", "utf-8"))
        return analyze_csv(import_dataset(path, **options))

    def test_statistics_use_all_rows_beyond_import_preview(self):
        path = self.write("input.csv", "x,label\n" + "".join(f"{i},row-{i}\n" for i in range(1, 11)))
        source = import_dataset(path)
        self.assertEqual(len(source.metadata["sample_rows"]), 5)
        result = analyze_csv(source)
        numeric = result["columns"]["x"]["numeric"]
        self.assertEqual(result["row_count"], 10)
        self.assertEqual(numeric["sum"], 55)
        self.assertEqual(numeric["mean"], 5.5)
        self.assertEqual((numeric["min"], numeric["max"]), (1, 10))
        self.assertAlmostEqual(numeric["population_stddev"], math.sqrt(8.25))
        self.assertEqual(result["columns"]["label"]["inferred_type"], "text")
        self.assertEqual(len(result["columns"]["label"]["examples"]), 5)

    def test_missing_cells_and_mixed_types_are_explicit(self):
        result = self.profile("a,b,c\n1,alpha,\n  ,beta,NA\n3, ,null\nbad,42, \n")
        self.assertEqual(result["missing_cells"], 4)
        a, c = result["columns"]["a"], result["columns"]["c"]
        self.assertEqual(a["inferred_type"], "mixed")
        self.assertEqual((a["numeric_count"], a["text_count"], a["missing_count"]), (2, 1, 1))
        self.assertEqual(a["missing_fraction"], 0.25)
        self.assertEqual(a["numeric"]["mean"], 2)
        self.assertEqual((c["text_count"], c["missing_count"]), (2, 2))

    def test_all_missing_columns(self):
        result = self.profile("a,b\n,\n")
        self.assertEqual(result["row_count"], 1)
        self.assertEqual(result["missing_cells"], 2)
        self.assertEqual(result["columns"]["a"]["inferred_type"], "empty")
        self.assertIsNone(result["columns"]["b"]["numeric"])

    def test_header_only_csv_is_valid_with_warning(self):
        result = self.profile("x\n")
        self.assertEqual(result["row_count"], 0)
        self.assertEqual(result["columns"]["x"]["missing_fraction"], 0)
        self.assertTrue(result["warnings"])

    def test_negative_decimal_and_scientific_values(self):
        result = self.profile("x,y\n-2.5,1e2\n2.5,\n")
        self.assertEqual(result["columns"]["x"]["numeric"]["mean"], 0)
        self.assertEqual(result["columns"]["x"]["numeric"]["population_stddev"], 2.5)
        self.assertEqual(result["columns"]["y"]["numeric"]["sum"], 100)
        self.assertEqual(result["columns"]["y"]["numeric"]["population_stddev"], 0)

    def test_non_finite_and_out_of_range_values_are_counted_and_excluded(self):
        result = self.profile("x\nNaN\nInfinity\n-inf\nsNaN\n1e99999\n1e-99999\n2\n4\n")
        column = result["columns"]["x"]
        self.assertEqual(result["invalid_numeric_cells"], 6)
        self.assertEqual(column["invalid_numeric_count"], 6)
        self.assertEqual(column["numeric"]["mean"], 3)
        self.assertEqual(column["numeric"]["population_stddev"], 1)
        self.assertTrue(column["warnings"])
        json.dumps(result, allow_nan=False)

    def test_large_sum_overflow_does_not_corrupt_json(self):
        result = self.profile("x\n1e308\n1e308\n")
        numeric = result["columns"]["x"]["numeric"]
        self.assertIsNone(numeric["sum"])
        self.assertEqual(numeric["mean"], 1e308)
        self.assertEqual(numeric["population_stddev"], 0)
        self.assertTrue(result["columns"]["x"]["warnings"])
        json.dumps(result, allow_nan=False)

    def test_variance_is_stable_for_large_integers_with_small_differences(self):
        result = self.profile("x\n1000000000000000000\n1000000000000000001\n1000000000000000002\n")
        self.assertAlmostEqual(result["columns"]["x"]["numeric"]["population_stddev"], math.sqrt(2 / 3))

    def test_changed_source_after_import_is_rejected(self):
        path = self.write("input.csv", "x\n1\n")
        source = import_dataset(path)
        path.write_text("x\n9\n", encoding="utf-8")
        with self.assertRaisesRegex(DataImportError, "changed since import"):
            analyze_csv(source)

    def test_source_change_during_analysis_is_rejected(self):
        source = import_dataset(self.write("input.csv", "x\n1\n"))
        with patch("or_discovery.analysis._fingerprint", side_effect=[source.sha256, "f" * 64]):
            with self.assertRaisesRegex(DataImportError, "changed during analysis"):
                analyze_csv(source)

    def test_inconsistent_import_preview_is_rejected(self):
        source = import_dataset(self.write("input.csv", "x\n1\n"))
        source.metadata["sample_rows"][0]["x"] = "999"
        with self.assertRaisesRegex(DataImportError, "preview differs"):
            analyze_csv(source)

    def test_import_encoding_and_delimiter_are_reused(self):
        result = self.profile("城市;数量\r\n上海;10\r\n北京;20\r\n", encoding="gb18030", delimiter=";")
        self.assertEqual(result["columns"]["数量"]["numeric"]["mean"], 15)

    def test_pdf_analysis_is_rejected_without_optional_dependencies(self):
        with self.assertRaisesRegex(DataImportError, "CSV"):
            analyze_csv(asset(format="pdf", path="/sample.pdf"))

