from satisfactory.fuzzy import closest, exact


def test_exact():
    assert exact("Assembler", ["Assembler", "Constructor"]) is True
    assert exact("assembler", ["Assembler"]) is False


def test_closest_ranks_by_similarity():
    candidates = ["Assembler", "Constructor", "Smelter", "Foundry"]
    result = closest("Assemblr", candidates, limit=2)
    assert result[0] == "Assembler"
    assert len(result) == 2


def test_closest_empty_candidates():
    assert closest("anything", []) == []
