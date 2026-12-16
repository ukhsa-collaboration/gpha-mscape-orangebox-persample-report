import pandas as pd
import plotly.express as px

from modules import charts, formatters

# (6 * 16) + 6 = 102
rgb_1 = "#660000"
# (9 * 16) + 9 = 153 so rgb(153,153,0)
rgb_2 = "#999900"
# 0,0,153 so rgb(0,0,153)
rgb_3 = "#000099"


def test_lighten():
    c = charts.lighten(rgb_1, 0.5)
    assert c.startswith("#")
    # (153 + (255 - 153) *0.5) = 204
    assert c == "#b28080"
    c2 = charts.lighten(rgb_2, 0.5)
    assert c2.startswith("#")
    assert c2 == "#cccc80"

    c3 = charts.lighten(rgb_3, 0.5)
    assert c3.startswith("#")
    assert c3 == "#8080cc"


def test_node_paths():
    # "a" has children "b" and "c"; "b" has child "d"
    table = pd.DataFrame({"top": ["a", "a"], "mid": ["b", "c"], "low": ["d", None], "value": [1, 1]})
    trace = px.sunburst(table, path=["top", "mid", "low"], values="value").data[0]
    paths = charts.node_paths(trace)
    assert ["a", "b", "d"] in paths
    assert ["a", "c"] in paths
    assert ["a"] in paths


def small_kraken_table():
    # Make the fake pd, saves using the real thing
    return pd.DataFrame(
        {
            "human_readable": ["Roseburia", "Blautia"],
            "parent_human_readable": ["Lachnospiraceae", "Lachnospiraceae"],
            "percentage": [4.11, 2.0],
        }
    )


def test_kraken_genus_sunburst_has_genera():
    fig = charts.plot_kraken_genus_sunburst(small_kraken_table())
    trace = fig.data[0]
    assert "Roseburia" in trace.labels
    assert "Lachnospiraceae" in trace.labels


def test_kraken_genus_sunburst_nests_genus_in_family():
    trace = charts.plot_kraken_genus_sunburst(small_kraken_table()).data[0]
    parents = dict(zip(trace.labels, trace.parents, strict=True))
    assert parents["Lachnospiraceae"] == ""
    assert parents["Roseburia"] != ""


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


def test_sylph_sunburst():
    section = formatters.summarize_sylph_taxonomy(small_sylph_table())
    fig = charts.plot_sylph_sunburst(section)
    trace = fig.data[0]
    assert "Bacillota" in trace.labels
    assert "Blautia faecis" in trace.labels
    assert "Bacteroides fragilis" in trace.labels
