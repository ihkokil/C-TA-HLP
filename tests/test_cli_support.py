import pytest

from experiments.cli_support import parse_cell_selector, select_cells, select_topologies


def test_select_cells_filters_before_stable_sharding():
    cells = [
        {"topology": name, "failure_model": model}
        for name in ("alpha", "beta", "gamma", "delta")
        for model in ("SLF", "SRLG")
    ]

    selected = select_cells(cells, selector="failure_model=SRLG", shard="2/2")

    assert selected == [
        {"topology": "beta", "failure_model": "SRLG"},
        {"topology": "delta", "failure_model": "SRLG"},
    ]


@pytest.mark.parametrize(
    "selector",
    ["topology", "=alpha", "topology=", "topology=alpha,topology=beta"],
)
def test_cell_selector_rejects_malformed_or_duplicate_fields(selector):
    with pytest.raises(ValueError):
        parse_cell_selector(selector)


def test_topology_selection_rejects_empty_shards():
    with pytest.raises(ValueError, match="no experiment cells"):
        select_topologies(["alpha"], shard="2/2")
