from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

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


def confirm_craft(
    name: str, candidates: list[str], ask: Callable[[str], str]
) -> str | None:
    """Resolve a typed craft name, asking the user to confirm a fuzzy match.

    - Exact match -> return it (no prompt).
    - Otherwise present the closest matches and let the user pick by index.
      Pressing Enter accepts the best (first) match; entering ``n`` cancels.
    - Returns the chosen craft name, or ``None`` to cancel / re-type.

    ``ask(prompt)`` reads one line of user input (e.g. the builtin ``input``).
    """
    if exact(name, candidates):
        return name
    suggestions = closest(name, candidates)
    if not suggestions:
        return None
    lines = [f"No exact match for {name!r}. Did you mean:"]
    for i, s in enumerate(suggestions):
        lines.append(f"  [{i}] {s}" + ("  (best)" if i == 0 else ""))
    prompt = "\n".join(lines) + "\nPick number, Enter for [0], n to re-type: "
    raw = ask(prompt).strip()
    if raw == "":
        return suggestions[0]
    if raw.isdigit() and int(raw) < len(suggestions):
        return suggestions[int(raw)]
    return None
