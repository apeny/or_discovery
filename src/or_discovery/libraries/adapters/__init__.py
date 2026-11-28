"""Resource routing by technical type, without loading third-party packages."""

from .base import ResourceAdapter, SourceAdapter
from .lean_adapter import LeanAdapter
from .paper_adapter import PaperAdapter
from .python_adapter import PythonAdapter
from ..models import LibraryResource


def get_adapter(resource: LibraryResource) -> ResourceAdapter:
    if resource.resource_type == "lean":
        return LeanAdapter(resource)
    if resource.resource_type == "python":
        return PythonAdapter(resource)
    if resource.resource_type == "paper":
        return PaperAdapter(resource)
    if resource.resource_type == "algorithm-code":
        if resource.programming_language.casefold().startswith("python"):
            return PythonAdapter(resource)
        if resource.programming_language.casefold().startswith("lean"):
            return LeanAdapter(resource)
    return SourceAdapter(resource)

