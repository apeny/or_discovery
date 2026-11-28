"""AST-only Python inspection plus host-supplied, explicitly approved calls."""

from __future__ import annotations

import ast
from typing import Any, Callable, Mapping

from .base import AdapterCapabilities, KnowledgeItem, ResourceAdapter, UnsupportedCapability
from ..models import LibraryResource


class PythonAdapter(ResourceAdapter):
    suffixes = {".py"}

    def __init__(self, resource: LibraryResource, *, trusted_callables: Mapping[str, Callable[..., Any]] | None = None) -> None:
        if resource.resource_type != "python" and not (resource.resource_type == "algorithm-code" and resource.programming_language.casefold().startswith("python")):
            raise UnsupportedCapability("PythonAdapter requires a Python resource.")
        super().__init__(resource)
        self._trusted = dict(trusted_callables or {})
        if any(not isinstance(name, str) or not callable(function) for name, function in self._trusted.items()):
            raise ValueError("Trusted operations must be named host-supplied callables.")

    @property
    def capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(can_execute=self.resource.review_status == "execution-approved" and bool(self._trusted))

    def index(self) -> list[KnowledgeItem]:
        items = []
        root, _ = self._location()
        for path in self._paths():
            raw = self._read(path)
            try:
                tree = ast.parse(raw, filename=str(path))
            except SyntaxError:
                raise ValueError("Python source could not be parsed statically; no code was executed.") from None
            lines = raw.splitlines(keepends=True)
            module = path.relative_to(root).with_suffix("").as_posix().replace("/", ".")
            for node in ast.walk(tree):
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    continue
                text = "".join(lines[node.lineno - 1:node.end_lineno])
                signature = ("class " + node.name) if isinstance(node, ast.ClassDef) else ("def " + node.name + "(" + ast.unparse(node.args) + ")")
                items.append(self._item(path, name=module + "." + node.name, kind="class" if isinstance(node, ast.ClassDef) else "function",
                                        line_start=node.lineno, line_end=node.end_lineno or node.lineno, text=text,
                                        signature=signature, context={"inspection": "Python AST only; source was not imported"}))
        return items

    def execute(self, operation: str, *args: Any, **kwargs: Any) -> Any:
        if not self.capabilities.can_execute or operation not in self._trusted:
            raise UnsupportedCapability("Python execution requires execution-approved review and a host-supplied callable allowlist.")
        return self._trusted[operation](*args, **kwargs)

