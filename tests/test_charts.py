import pandas as pd
import plotly.express as px
import pytest

from modules import charts, formatters


@pytest.mark.parametrize(
    ("colour", "amount", "expected"),
    [
        ("#660000", 0.5, "#b28080"),  # rgb(102, 0, 0): red moves halfway to 255
        ("#999900", 0.5, "#cccc80"),  # rgb(153, 153, 0): 153 + (255 - 153) * 0.5 = 204 = cc
        ("#000099", 0.5, "#8080cc"),  # rgb(0, 0, 153)
        ("#660000", 0, "#660000"),  # amount 0: no change
        ("#660000", 1, "#ffffff"),  # amount 1: all the way to white
    ],
)
def test_lighten(colour, amount, expected):
    """lighten mixes a colour with white, so outer rings of a sunburst are paler than the inner ones."""
    assert charts.lighten(colour, amount) == expected


def test_node_paths():
    """
    Test node_paths returns correct paths.
    The node paths func in charts line 48 labels down from the top ring to leaves/nodes.
    """
    # "a" has children "b" and "c"; "b" has child "d". a is the center here.
    table = pd.DataFrame({"top": ["a", "a"], "mid": ["b", "c"], "low": ["d", None], "value": [1, 1]})
    # plotly keeps charts in a list, take the first one as the trace
    trace = px.sunburst(table, path=["top", "mid", "low"], values="value").data[0]
    # work out the route from root/center at every node
    paths = charts.node_paths(trace)
    assert ["a", "b", "d"] in paths  # outer wedge will have a full path
    assert ["a", "c"] in paths  # middle wedge will contain the inner one
    assert ["a"] in paths  # AAAAAAAAAAAAAAAAA you are at the dentist for your root canal


@pytest.fixture
def small_kraken_table():
    # Make the fake pd, saves using the real thing
    return pd.DataFrame(
        {
            "human_readable": ["Roseburia", "Blautia"],
            "parent_human_readable": ["Lachnospiraceae", "Lachnospiraceae"],
            "percentage": [4.11, 2.0],
        }
    )


def test_kraken_genus_sunburst_has_genera(small_kraken_table):
    fig = charts.plot_kraken_genus_sunburst(small_kraken_table)
    # retrive the plot
    trace = fig.data[0]
    assert "Roseburia" in trace.labels  # make sure the leaf shows
    assert "Lachnospiraceae" in trace.labels  # make sure it has a branch


def test_kraken_genus_sunburst_nests_genus_in_family(small_kraken_table):
    # retrieve the test trace from the figure (first instance stored by plotly)
    trace = charts.plot_kraken_genus_sunburst(small_kraken_table).data[0]
    # look up each label's parent
    parents = dict(zip(trace.labels, trace.parents, strict=True))
    assert parents["Lachnospiraceae"] == ""  # top level has no parent
    assert parents["Roseburia"] != ""  # genus has a parent or fail


@pytest.fixture
def small_sylph_table():
    # Give it some sample strings from the sylph output. one high one low
    return pd.DataFrame(
        {
            "human_readable": ["x", "y"],
            "taxonomic_abundance": [1, 2],
            "gtdb_taxon_string": [
                "d__Bacteria;p__Bacillota;c__Clostridia;o__Lachnospirales;f__Lachnospiraceae;g__Blautia;s__Blautia faecis",
                "d__Bacteria;p__Bacteroidota;c__Bacteroidia;o__Bacteroidales;f__Bacteroidaceae;g__Bacteroides;s__Bacteroides fragilis",
            ],
            "sylph_confidence": ["low", "high"],
        }
    )


def test_sylph_sunburst(small_sylph_table):
    # retrive all the above info with the formatter
    section = formatters.summarize_sylph_taxonomy(small_sylph_table)
    fig = charts.plot_sylph_sunburst(section)
    # retrieve the trace
    trace = fig.data[0]
    assert "Bacillota" in trace.labels
    assert "Blautia faecis" in trace.labels
    assert "Bacteroides fragilis" in trace.labels
