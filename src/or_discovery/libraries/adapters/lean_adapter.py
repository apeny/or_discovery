"""Static Lean declaration retrieval, never proof verification or execution.

The scanner masks nested comments and strings and records lexical namespace
and scope information. It is deliberately not a Lean elaborator or an AST.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
import re
from typing import Any

from .base import KnowledgeItem, ResourceAdapter, UnsupportedCapability
from ..models import LibraryResource


def mask_lean(text: str) -> str:
    chars = list(text)
    index, depth, string = 0, 0, False
    while index < len(text):
        if depth:
            if text.startswith("/-", index):
                depth += 1
                chars[index:index + 2] = "  "
                index += 2
            elif text.startswith("-/", index):
                depth -= 1
                chars[index:index + 2] = "  "
                index += 2
            else:
                if text[index] != "\n":
                    chars[index] = " "
                index += 1
        elif string:
            if text[index] == "\\" and index + 1 < len(text):
                chars[index] = " "
                if text[index + 1] != "\n":
                    chars[index + 1] = " "
                index += 2
            else:
                string = text[index] != '"'
                if text[index] != "\n":
                    chars[index] = " "
                index += 1
        elif text.startswith("/-", index):
            depth = 1
            chars[index:index + 2] = "  "
            index += 2
        elif text.startswith("--", index):
            end = text.find("\n", index)
            end = len(text) if end < 0 else end
            chars[index:end] = " " * (end - index)
            index = end
        elif text[index] == '"':
            string = True
            chars[index] = " "
            index += 1
        else:
            index += 1
    return "".join(chars)


def signature_end(code: str) -> int:
    """Find a declaration body, keeping := inside named arguments/binders."""
    stack = []
    quoted_identifier = False
    closing = {")": "(", "]": "[", "}": "{", "⦄": "⦃"}
    for index, char in enumerate(code):
        if char == "«":
            quoted_identifier = True
        elif char == "»":
            quoted_identifier = False
        elif quoted_identifier:
            continue
        elif char in "([{⦃":
            stack.append(char)
        elif char in closing and stack and stack[-1] == closing[char]:
            stack.pop()
        elif not stack and (code.startswith(":=", index) or (char == "w" and re.compile(r"\bwhere\b").match(code, index))):
            return index
    return len(code)


DECLARATION = re.compile(
    r"^[ \t]*(?:@\[[^\]\n]*\][ \t]*)*(?:(?:private|protected|noncomputable|unsafe|partial|local|scoped)[ \t]+)*"
    r"(?P<kind>theorem|lemma|def|abbrev|structure|class|inductive|opaque|axiom|instance|example)\b[ \t]*"
    r"(?P<name>«[^»\n]+»|[^\W\d][\w'.]*)?", re.MULTILINE,
)
SCOPE = re.compile(r"^[ \t]*(?:(?:noncomputable)[ \t]+)?(?P<kind>namespace|section|end)\b(?P<name>[^\n]*)", re.MULTILINE)
CONTEXT = re.compile(r"^[ \t]*(?:variable|variables|universe|universes|open|include|omit)\b[^\n]*", re.MULTILINE)
IMPORTS = re.compile(r"^[ \t]*import[ \t]+([^\n]+)", re.MULTILINE)


class LeanAdapter(ResourceAdapter):
    suffixes = {".lean"}

    def __init__(self, resource: LibraryResource, *, include_experimental: bool = False) -> None:
        if resource.resource_type != "lean" and not (resource.resource_type == "algorithm-code" and resource.programming_language.casefold().startswith("lean")):
            raise UnsupportedCapability("LeanAdapter requires a Lean source resource.")
        super().__init__(resource)
        self.include_experimental = include_experimental

    def stable_files(self) -> set[Path]:
        root, single = self._location()
        entry = single or root / (self.resource.name + ".lean")
        if not entry.is_file():
            return {path for path in self._paths() if not any(part in {"OpenProblem", "Examples"} for part in path.relative_to(root).parts) and path.name not in {"OpenProblem.lean", "Examples.lean"}}
        pending, visited = [entry], set()
        while pending:
            path = pending.pop()
            if path in visited:
                continue
            visited.add(path)
            for match in IMPORTS.finditer(mask_lean(self._read(path))):
                for module in match[1].split():
                    if re.fullmatch(r"[\w.]+", module) and ".." not in module:
                        relative = module.replace(".", "/") + ".lean"
                        candidate = root / relative
                        if candidate.is_file():
                            candidate = self._path(relative)
                            pending.append(candidate)
        return visited

    def index(self) -> list[KnowledgeItem]:
        stable = self.stable_files()
        paths = self._paths() if self.include_experimental else sorted(stable)
        items = []
        root, _ = self._location()
        for path in paths:
            raw = self._read(path)
            masked = mask_lean(raw)
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            imports = [name for match in IMPORTS.finditer(masked) for name in match[1].split()]
            declarations = list(DECLARATION.finditer(masked))
            events = [(m.start(), "scope", m) for m in SCOPE.finditer(masked)]
            events += [(m.start(), "context", m) for m in CONTEXT.finditer(masked)]
            events += [(m.start(), "declaration", (n, m)) for n, m in enumerate(declarations)]
            scopes: list[dict[str, Any]] = [{"kind": "root", "name": "", "declarations": [], "pending": []}]
            for _, event, match in sorted(events, key=lambda row: row[0]):
                if event == "scope":
                    kind, name = match["kind"], match["name"].strip()
                    if kind != "end":
                        scopes.append({"kind": kind, "name": name, "declarations": [], "pending": []})
                    elif len(scopes) > 1:
                        if name:
                            while len(scopes) > 1:
                                if scopes.pop()["name"] == name:
                                    break
                        else:
                            scopes.pop()
                    continue
                if event == "context":
                    start, end = match.start(), match.end()
                    # Preserve common multiline binder continuations.
                    tail = masked[end:].splitlines(keepends=True)
                    offset = end
                    for line in tail[:12]:
                        if not line.strip():
                            offset += len(line)
                            continue
                        if line.lstrip().startswith(("[", "{", "(")):
                            offset += len(line)
                            end = offset
                        else:
                            break
                    target = "pending" if masked[start:end].strip().endswith(" in") else "declarations"
                    scopes[-1][target].append(raw[start:end].strip())
                    continue
                position, declaration = match
                end = declarations[position + 1].start() if position + 1 < len(declarations) else len(raw)
                start = declaration.start()
                line = masked.count("\n", 0, start) + 1
                short = declaration["name"] or f'{declaration["kind"]}@{line}'
                namespace = ".".join(scope["name"] for scope in scopes if scope["kind"] == "namespace")
                name = namespace + "." + short if namespace else short
                text = raw[start:end].rstrip()
                code = masked[start:end]
                signature = raw[start:start + signature_end(code)].strip()
                proof = "axiom" if declaration["kind"] == "axiom" else "contains-placeholder" if re.search(r"\b(sorry|admit)\b", code) else "not-checked"
                relative = path.relative_to(root)
                surface = "stable" if path in stable else "experimental" if "OpenProblem" in relative.parts else "example" if "Examples" in relative.parts else "unexported"
                context = {
                    "imports": imports, "namespace": namespace,
                    "scope_declarations": [value for scope in scopes for value in [*scope["declarations"], *scope["pending"]]],
                    "visibility": "private" if re.match(r"[ \t]*private\b", code) else "source-declaration",
                    "parser": "lexical source scanner; not Lean elaboration",
                }
                items.append(self._item(path, name=name, kind=declaration["kind"], line_start=line,
                                        line_end=line + text.count("\n"), text=text, signature=signature,
                                        proof_status=proof, surface=surface, context=context, digest=digest))
                for scope in scopes:
                    scope["pending"].clear()
        return items

