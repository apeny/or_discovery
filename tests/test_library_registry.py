import json

from or_discovery.libraries.registry import LibraryRegistry, ResourceNotFound
from tests.helpers import FileTestCase
from tests.library_helpers import resource


class LibraryRegistryTests(FileTestCase):
    def setUp(self):
        super().setUp()
        self.directory = self.root / "registry"
        self.registry = LibraryRegistry(self.directory)

    def test_registration_persists_across_instances(self):
        original = resource()
        self.registry.register(original)
        loaded = LibraryRegistry(self.directory).get("example")
        self.assertEqual(loaded.to_dict(), original.to_dict())
        self.assertEqual(len(list(self.directory.glob("*.json"))), 1)

    def test_empty_registry_is_read_only(self):
        self.assertEqual(self.registry.list(), [])
        self.assertFalse(self.directory.exists())

    def test_duplicate_case_insensitive_name_cannot_overwrite(self):
        self.registry.register(resource())
        original = next(self.directory.glob("*.json")).read_bytes()
        with self.assertRaises(FileExistsError):
            self.registry.register(resource(name="EXAMPLE", version="2"))
        self.assertEqual(next(self.directory.glob("*.json")).read_bytes(), original)

    def test_query_and_combined_domain_type_filtering(self):
        self.registry.register(resource(name="LeanGame"))
        self.registry.register(resource(name="PythonStock", domain=["inventory-management", "stochastic-optimization"], resource_type="python", programming_language="Python"))
        self.registry.register(resource(name="GamePaper", resource_type="paper", programming_language="unknown"))
        self.assertEqual(len(self.registry.list()), 3)
        self.assertEqual([r.name for r in self.registry.search(domain="GAME-THEORY", resource_type="lean")], ["LeanGame"])
        self.assertEqual([r.name for r in self.registry.search(domain="stochastic-optimization")], ["PythonStock"])
        self.assertEqual([r.name for r in self.registry.search(resource_type="paper")], ["GamePaper"])
        self.assertEqual(self.registry.search(domain="nonexistent"), [])

    def test_unknown_resource_raises_clear_error(self):
        with self.assertRaises(ResourceNotFound):
            self.registry.get("missing")

    def test_corrupt_registry_file_is_not_silently_ignored(self):
        self.registry.register(resource())
        next(self.directory.glob("*.json")).write_text("[]", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.registry.list()

    def test_unknown_license_survives_persistence_without_permission(self):
        self.registry.register(resource())
        item = self.registry.get("Example")
        self.assertEqual(item.license, "unknown")
        self.assertFalse(item.reuse_permitted)

