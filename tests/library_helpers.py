from or_discovery.libraries.models import LibraryResource


def resource(name="Example", **changes):
    values = {"name": name, "description": "Offline test resource", "repository_url": "https://example.test/repo", "domain": ["game-theory"], "resource_type": "lean", "programming_language": "Lean4"}
    values.update(changes)
    return LibraryResource(**values)

