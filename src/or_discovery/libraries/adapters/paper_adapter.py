"""Local text/document retrieval; PDF extraction is an optional dependency."""

from __future__ import annotations

from pathlib import Path

from .base import KnowledgeItem, ResourceAdapter, UnsupportedCapability
from ..models import LibraryResource


class PaperAdapter(ResourceAdapter):
    suffixes = {".md", ".txt", ".pdf"}

    def __init__(self, resource: LibraryResource) -> None:
        if resource.resource_type != "paper":
            raise UnsupportedCapability("PaperAdapter requires a paper/document resource.")
        super().__init__(resource)

    def _read(self, path: Path) -> str:
        if path.suffix.lower() != ".pdf":
            return super()._read(path)
        if path.stat().st_size > self.MAX_FILE_BYTES:
            raise ValueError("PDF exceeds the static reader's 2 MiB size limit.")
        try:
            from pypdf import PdfReader
        except ImportError:
            raise UnsupportedCapability('PDF text extraction needs the optional pdf extra: python -m pip install -e ".[pdf]"') from None
        try:
            with path.open("rb") as source:
                reader = PdfReader(source)
                if reader.is_encrypted:
                    raise UnsupportedCapability("Encrypted PDFs are not supported.")
                return "\n\n".join(page.extract_text() or "" for page in reader.pages)
        except UnsupportedCapability:
            raise
        except Exception:
            raise ValueError("PDF text extraction failed; check the document format and integrity.") from None

    def index(self) -> list[KnowledgeItem]:
        items = []
        for path in self._paths():
            lines = self._read(path).splitlines(keepends=True)
            start, paragraph = 1, []
            for number, line in enumerate([*lines, "\n"], 1):
                if line.strip():
                    if not paragraph:
                        start = number
                    paragraph.append(line)
                elif paragraph:
                    text = "".join(paragraph).strip()
                    context = {"locator": "extracted text lines; not physical PDF lines" if path.suffix.lower() == ".pdf" else "source lines"}
                    items.append(self._item(path, name=path.stem + f":{start}", kind="document", line_start=start, line_end=number - 1,
                                            text=text, context=context))
                    paragraph = []
        return items

