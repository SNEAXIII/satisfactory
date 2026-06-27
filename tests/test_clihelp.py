from satisfactory.clihelp import add_unique, resolve_ref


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
