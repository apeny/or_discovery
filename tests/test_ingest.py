import hashlib
import importlib.util
from datetime import date
from types import SimpleNamespace
from unittest import skipUnless
from unittest.mock import MagicMock, patch

from or_discovery.errors import DataImportError, OptionalDependencyError
from or_discovery.ingest import import_dataset

from tests.helpers import FileTestCase


class CsvImportTests(FileTestCase):
    def test_bom_unicode_quotes_newlines_and_fingerprint(self):
        path = self.write("input.csv", '城市,说明\n上海,"含逗号,内容"\n北京,"第一行\n第二行"\n', "utf-8-sig")
        before = path.read_bytes()
        result = import_dataset(path)
        self.assertEqual(result.row_count, 2)
        self.assertEqual(result.columns, ["城市", "说明"])
        self.assertEqual(result.metadata["sample_rows"][1]["说明"], "第一行\n第二行")
        self.assertEqual(result.sha256, hashlib.sha256(before).hexdigest())
        self.assertEqual(result.size_bytes, len(before))
        self.assertEqual(result.path, str(path.resolve()))
        self.assertEqual(path.read_bytes(), before)

    def test_preview_is_bounded_but_all_rows_are_counted(self):
        path = self.write("large.CSV", "name,value\n" + "".join(f"item-{i},{i}\n" for i in range(50)))
        result = import_dataset(path, name="custom asset")
        self.assertEqual(result.row_count, 50)
        self.assertEqual(len(result.metadata["sample_rows"]), 5)
        self.assertEqual(result.name, "custom asset")

    def test_crlf_inside_quoted_fields_is_preserved(self):
        path = self.write("crlf.csv", 'a,b\r\n1,"first\r\nsecond"\r\n')
        result = import_dataset(path)
        self.assertEqual(result.metadata["sample_rows"][0]["b"], "first\r\nsecond")

    def test_empty_and_duplicate_headers_are_rejected(self):
        for content in ("", "\n", "a,\n1,2\n", "a, a \n1,2\n"):
            with self.subTest(content=content), self.assertRaises(DataImportError):
                import_dataset(self.write("bad.csv", content))

    def test_ragged_records_and_broken_quotes_are_rejected(self):
        for content in ("a,b\n1\n", "a,b\n1,2,3\n", 'a,b\n1,"unclosed\n'):
            with self.subTest(content=content), self.assertRaises(DataImportError):
                import_dataset(self.write("bad.csv", content))

    def test_header_only_and_empty_records(self):
        empty = import_dataset(self.write("empty.csv", " a , b \n\n"))
        self.assertEqual(empty.row_count, 0)
        self.assertEqual(empty.columns, ["a", "b"])
        record = import_dataset(self.write("record.csv", "a,b\n,\n\n"))
        self.assertEqual(record.row_count, 1)
        self.assertEqual(record.metadata["sample_rows"], [{"a": "", "b": ""}])

    def test_gb18030_and_custom_delimiter(self):
        path = self.write("input.csv", "城市;数量\n上海;10\n", "gb18030")
        result = import_dataset(path, encoding="gb18030", delimiter=";")
        self.assertEqual(result.metadata["sample_rows"][0]["城市"], "上海")
        with self.assertRaisesRegex(DataImportError, "encoding"):
            import_dataset(path)

    def test_invalid_delimiter_or_encoding(self):
        path = self.write("input.csv", "a,b\n1,2\n")
        for delimiter in ("", "||", "\n", '"'):
            with self.subTest(delimiter=delimiter), self.assertRaises(DataImportError):
                import_dataset(path, delimiter=delimiter)
        with self.assertRaises(DataImportError):
            import_dataset(path, encoding="invalid-encoding-name")

    def test_missing_directory_or_unsupported_file(self):
        for path in (self.root / "missing.csv", self.root, self.write("unsupported.txt", "a,b\n")):
            with self.subTest(path=path), self.assertRaises(DataImportError):
                import_dataset(path)

    def test_csv_does_not_import_optional_dependencies(self):
        with patch("or_discovery.ingest.importlib.import_module") as optional:
            result = import_dataset(self.write("input.csv", "a\n1\n"))
        optional.assert_not_called()
        self.assertEqual(result.row_count, 1)


class OptionalImportTests(FileTestCase):
    def test_missing_dependencies_have_install_hints(self):
        for suffix in ("pdf", "parquet"):
            path = self.write(f"input.{suffix}", "sample")
            with self.subTest(suffix=suffix), patch("or_discovery.ingest.importlib.import_module", side_effect=ImportError):
                with self.assertRaisesRegex(OptionalDependencyError, rf"\[{suffix}\]"):
                    import_dataset(path)

    def test_pdf_metadata_and_text_preview_with_parser_double(self):
        page = SimpleNamespace(extract_text=lambda: "sample text")
        reader = SimpleNamespace(is_encrypted=False, pages=[page, page])
        module = SimpleNamespace(PdfReader=lambda source: reader)
        with patch("or_discovery.ingest.importlib.import_module", return_value=module):
            result = import_dataset(self.write("input.pdf", "%PDF-test"))
        self.assertEqual(result.format, "pdf")
        self.assertIsNone(result.row_count)
        self.assertEqual(result.metadata["page_count"], 2)
        self.assertIn("sample text", result.metadata["text_preview"])
        self.assertFalse(result.metadata["ocr_performed"])

    def test_encrypted_pdf_and_optional_parser_failures_are_handled(self):
        path = self.write("input.pdf", "%PDF-test")
        module = SimpleNamespace(PdfReader=lambda source: SimpleNamespace(is_encrypted=True))
        with patch("or_discovery.ingest.importlib.import_module", return_value=module):
            with self.assertRaisesRegex(DataImportError, "Encrypted"):
                import_dataset(path)
        with patch("or_discovery.ingest.importlib.import_module", side_effect=RuntimeError("parser internal")):
            with self.assertRaisesRegex(DataImportError, "optional parser"):
                import_dataset(path)

    def test_parquet_metadata_and_non_json_preview_with_parser_double(self):
        module = MagicMock()
        source = module.ParquetFile.return_value.__enter__.return_value
        source.metadata.num_rows = 100
        source.schema_arrow.names = ["day", "value"]
        source.iter_batches.return_value = iter([SimpleNamespace(to_pylist=lambda: [{"day": date(2026, 1, 1), "value": 4}])])
        with patch("or_discovery.ingest.importlib.import_module", return_value=module):
            result = import_dataset(self.write("input.parquet", "PAR1-test"))
        self.assertEqual(result.row_count, 100)
        self.assertEqual(result.columns, ["day", "value"])
        self.assertEqual(result.metadata["sample_rows"][0]["day"], "2026-01-01")
        source.iter_batches.assert_called_once_with(batch_size=5)

    def test_parquet_non_finite_preview_is_normalized_to_null(self):
        module = MagicMock()
        source = module.ParquetFile.return_value.__enter__.return_value
        source.metadata.num_rows = 2
        source.schema_arrow.names = ["x"]
        source.iter_batches.return_value = iter([SimpleNamespace(to_pylist=lambda: [{"x": float("nan")}, {"x": float("inf")}])])
        with patch("or_discovery.ingest.importlib.import_module", return_value=module):
            result = import_dataset(self.write("nonfinite.parquet", "PAR1-test"))
        self.assertEqual(result.metadata["sample_rows"], [{"x": None}, {"x": None}])

    @skipUnless(importlib.util.find_spec("pypdf"), "optional pypdf is not installed")
    def test_real_pdf_when_dependency_is_installed(self):
        from pypdf import PdfWriter

        path = self.root / "blank.pdf"
        writer = PdfWriter()
        writer.add_blank_page(width=72, height=72)
        with path.open("xb") as output:
            writer.write(output)
        self.assertEqual(import_dataset(path).metadata["page_count"], 1)

    @skipUnless(importlib.util.find_spec("pyarrow"), "optional pyarrow is not installed")
    def test_real_parquet_when_dependency_is_installed(self):
        import pyarrow as arrow
        import pyarrow.parquet as parquet

        path = self.root / "real.parquet"
        parquet.write_table(arrow.table({"x": list(range(8)), "y": ["a"] * 8}), path)
        result = import_dataset(path)
        self.assertEqual(result.row_count, 8)
        self.assertEqual(result.columns, ["x", "y"])
        self.assertEqual(len(result.metadata["sample_rows"]), 5)

