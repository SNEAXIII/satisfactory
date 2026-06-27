from __future__ import annotations

from dataclasses import dataclass

from satisfactory.fuzzy import closest, exact


def add_unique(name: str, existing: list[str]) -> tuple[bool, list[str]]:
    if name in existing:
        return False, closest(name, existing)
    return True, []


@dataclass
class ResolveResult:
    ok: bool
    name: str | None
    suggestions: list[str]


def resolve_ref(name: str, candidates: list[str]) -> ResolveResult:
    if exact(name, candidates):
        return ResolveResult(True, name, [])
    return ResolveResult(False, None, closest(name, candidates))
