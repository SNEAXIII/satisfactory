from __future__ import annotations

from rapidfuzz import fuzz, process


def exact(name: str, candidates: list[str]) -> bool:
    return name in candidates


def closest(name: str, candidates: list[str], limit: int = 3) -> list[str]:
    if not candidates:
        return []
    matches = process.extract(
        name, candidates, scorer=fuzz.ratio, limit=limit
    )
    return [m[0] for m in matches]
