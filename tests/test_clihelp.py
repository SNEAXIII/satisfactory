from satisfactory.clihelp import add_unique, confirm_craft, resolve_ref
from satisfactory.fuzzy import closest


def test_confirm_craft_exact_no_prompt():
    asked = []
    out = confirm_craft("Iron Plate", ["Iron Plate", "Iron Rod"],
                        lambda p: asked.append(p) or "")
    assert out == "Iron Plate"
    assert asked == []  # exact match never prompts


def test_confirm_craft_enter_accepts_best():
    out = confirm_craft("Iron Plat", ["Iron Plate", "Iron Rod"], lambda p: "")
    assert out == "Iron Plate"


def test_confirm_craft_pick_by_index():
    cands = ["Iron Plate", "Iron Rod"]
    expected = closest("Iron", cands)[1]
    out = confirm_craft("Iron", cands, lambda p: "1")
    assert out == expected


def test_confirm_craft_cancel():
    out = confirm_craft("Iron Plat", ["Iron Plate", "Iron Rod"], lambda p: "n")
    assert out is None


def test_confirm_craft_no_candidates():
    out = confirm_craft("Iron", [], lambda p: "")
    assert out is None


def test_add_unique_new():
    ok, suggestions = add_unique("Foundry", ["Assembler", "Constructor"])
    assert ok is True
    assert suggestions == []


def test_add_unique_duplicate_suggests():
    ok, suggestions = add_unique("Assembler", ["Assembler", "Constructor"])
    assert ok is False
    assert "Assembler" in suggestions


def test_resolve_exact():
    res = resolve_ref("Iron Plate", ["Iron Plate", "Iron Rod"])
    assert res.ok is True
    assert res.name == "Iron Plate"


def test_resolve_miss_suggests():
    res = resolve_ref("Iron Plat", ["Iron Plate", "Iron Rod"])
    assert res.ok is False
    assert res.suggestions[0] == "Iron Plate"
