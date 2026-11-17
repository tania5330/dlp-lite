from __future__ import annotations
from dataclasses import dataclass


@dataclass(slots=True)
class Page:
    items: list
    total: int
    page: int
    size: int


def paginate(items: list, total: int, page: int, size: int) -> dict:
    return {
        "items": items,
        "total": total,
        "page": page,
        "size": size,
        "pages": (total + size - 1) // size if size else 0,
    }
