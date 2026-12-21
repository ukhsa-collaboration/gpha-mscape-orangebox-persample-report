"""
Plotly charts for the report: Kraken genus and species sunbursts, and the Sylph sunburst (GTDB lineage).

Charts return figures; make_html turns them into HTML with include_plotlyjs=False, as Plotly loads once per page.
"""

import zlib

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from modules import formatters

# grey for the middle
# TODO: chjeck for expected archea resultls, currently not handled. Ask maybe Deb.
DOMAIN_COLOUR = "#c8c8c8"
# ugly bugly hex colours - made prettier, might adjust more later, add swamp themes for fungi.
PALETTE = [
    "#8dd3c7",
    "#c6aa63",
    "#bebada",
    "#fb8072",
    "#80b1d3",
    "#fdb462",
    "#b3de69",
    "#fccde5",
    "#bc80bd",
    "#ccebc5",
    "#3fa33f",
]
# Fixed colours for specific phyla; any phylum not listed gets a palette colour. (moslty because the biggest phyla kept getting the ugly yellow.)
PHYLUM_COLOURS = {
    "Bacillota": "#43b185",
}


def lighten(hex_colour: str, amount: float) -> str:
    """Mix a hex colour with white; amount 0 = unchanged, 1 = white.
    Taking each hex colour as a string, slicing the string into the rgb elements (red, green, blue) (two by two).
    Take each and use int to read as a hex number (a1 == 161 for instane as a = 10 * 16 then add the one; 3f is 3 * 16 + 15, so 63).
    """
    rgb = [int(hex_colour[i : i + 2], 16) for i in (1, 3, 5)]
    # colour gets closer to 255 (white) with amount, so the lower the amount, the darker it stays (the original colour in PALETTE)
    return "#" + "".join(f"{round(c + (255 - c) * amount):02x}" for c in rgb)


def node_paths(trace: go.Sunburst) -> list[list[str]]:
    """Labels from the top ring down to each node, e.g. ["Bacteria", "Bacillota"].
    The func finds the paths for the nodes in the sunburst (so we don't have to do any annoying calculations of lineages)

    Built from the parent links rather than splitting ids on "/", because taxon
    names can contain a "/" themselves (edge case found, may be others we will see). In essence it references the location of the current node in refertence to the root.

    Args:
        trace: sunburst trace object
    Returns:
        list of paths to each node
    """
    # make dicts for labels and parents for easy lookup
    labels = dict(zip(trace.ids, trace.labels, strict=True))
    parents = dict(zip(trace.ids, trace.parents, strict=True))
    paths = []
    for node_id in trace.ids:
        path = []
        # lopps through the ancestors of this node, until the root is reached.
        while node_id:
            # write this node to the path
            path.insert(0, labels[node_id])
            # move to parent next
            node_id = parents[node_id]
            # repeat until root
        paths.append(path)
    return paths


def phylum_colour(phylum: str) -> str:
    """Fixed colour if defined, otherwise a stable pick from the palette.
    Args:
        phylum: name of phylum
    Returns:
        hex colour string
    """
    # either assign the phylum colour or pick from the palette. zlib.crc32 gives a stable index. by dividing it by len(PALETTE) we get a valid index position out of 11.
    return PHYLUM_COLOURS.get(phylum) or PALETTE[zlib.crc32(phylum.encode()) % len(PALETTE)]


NO_HIGH_CONFIDENCE_MESSAGE = "No high confidence sylph assignments - (check button for All Results)"


def sylph_sunburst_trace(table: pd.DataFrame) -> px.sunburst:
    """One styled Sylph sunburst trace (Domain to Species), sized by taxonomic abundance.

    Args:
        table: formatted Sylph table
    Returns:
        sunburst trace
    """
    # RANK_COLUMNS are derived from SYLPH_TAXON, the taxonomic ranks that are decoded from the csv by fromatters.split_sylph_lineage().

    fig = px.sunburst(table, path=formatters.RANK_COLUMNS, values="Taxonomic abundance (%)")
    trace = fig.data[0]
    colors = []
    ranks = []
    for parts in node_paths(trace):
        # depth of this node in the hierarchy
        depth = len(parts) - 1
        # get the rank for this depth, rank columns gives position to the sylph lineage levels
        ranks.append([formatters.RANK_COLUMNS[depth]])
        # bottom layer is grey
        if depth == 0:
            colors.append(DOMAIN_COLOUR)
            # if not grey
        else:
            # Lower ranks get a lighter shade of their phylum's colour. parts[1] is the phylum level and each level down gets a whiter shade.
            colors.append(lighten(phylum_colour(parts[1]), 0.12 * (depth - 1)))

    trace.customdata = ranks
    # assign the rings to the colour dict and the outlines as white
    trace.marker = {"colors": colors, "line": {"color": "white", "width": 1}}
    # hover display will show the label, Rank: and abundance
    trace.hovertemplate = "%{label}<br>Rank: %{customdata[0]}<br>Taxonomic abundance (%): %{value:.2f}%<extra></extra>"
    return trace


def plot_sylph_sunburst(taxonomy: formatters.FormattedSection) -> go.Figure:
    """Sunburst of Sylph taxonomy with buttons to switch between all results and high confidence only.

    Args:
        taxonomy: formatted Sylph section
    Returns:
        figure (graph object figure)
    """
    table = taxonomy.table
    # filter for high confidence claspar results from sylph.
    high = table[table["Confidence"] == "high"]

    fig = go.Figure(sylph_sunburst_trace(table))
    all_visible = [True]
    high_visible = [False]
    if high.empty:
        # Nothing to draw: show an annotation instead of an empty chart.
        high_layout = {
            "annotations": [
                {
                    "text": NO_HIGH_CONFIDENCE_MESSAGE,
                    "x": 0.5,
                    "y": 0.5,
                    "xref": "paper",
                    "yref": "paper",
                    "showarrow": False,
                    "font": {"size": 18},
                }
            ]
        }
    else:
        fig.add_trace(sylph_sunburst_trace(high).update(visible=False))
        all_visible.append(False)
        high_visible.append(True)
        high_layout = {"annotations": []}

    # Define the buttons for visible and invisible.
    buttons = [
        {"label": "All results", "method": "update", "args": [{"visible": all_visible}, {"annotations": []}]},
        {"label": "High confidence results", "method": "update", "args": [{"visible": high_visible}, high_layout]},
    ]
    # Add the buttons to the layout
    fig.update_layout(
        margin={"t": 30, "l": 0, "r": 0, "b": 0},
        updatemenus=[{"type": "buttons", "direction": "down", "showactive": True, "active": 0, "buttons": buttons}],
    )
    return fig


def plot_kraken_sunburst(table: pd.DataFrame, ranks: list[str]) -> go.Figure:
    """Two-ring Kraken sunburst (parent rank inside, child rank outside), sized by percentage of reads.

    Expects the ClasPar Kraken table: human_readable is the child and
    parent_human_readable is the parent. The function also expects percentage of reads in the table.

    Args:
        table (pd.DataFrame): Kraken table.
        ranks (list[str]): Two rank names, [parent, child], used as ring labels... eg. ["Family", "Genus"]

    Returns:
        go.Figure: Sunburst plot.
    """
    parent, child = ranks
    table = table.rename(columns={"parent_human_readable": parent, "human_readable": child, "percentage": "Reads (%)"})
    fig = px.sunburst(table, path=ranks, values="Reads (%)")
    trace = fig.data[0]
    colors, node_ranks = [], []
    for parts in node_paths(trace):
        node_ranks.append([ranks[len(parts) - 1]])
        # The child ring is a lighter shade of its parent's colour.
        colors.append(lighten(phylum_colour(parts[0]), 0.15 * (len(parts) - 1)))

    trace.customdata = node_ranks
    trace.marker = {"colors": colors, "line": {"color": "white", "width": 1}}
    trace.hovertemplate = "%{label}<br>Rank: %{customdata[0]}<br>Reads (%): %{value:.2f}%<extra></extra>"
    fig.update_layout(margin={"t": 30, "l": 0, "r": 0, "b": 0})
    return fig


### I know it could be implemented above but the species bit is finnicky, so seperate might be better?
def plot_kraken_genus_sunburst(genera: pd.DataFrame) -> go.Figure:
    """
    Plot Kraken sunburst for genera using the above function.
    Args:
        genera (pd.DataFrame): Genus table.

    Returns:
        go.Figure: Sunburst plot.
    """
    return plot_kraken_sunburst(genera, ["Family", "Genus"])


def plot_kraken_species_sunburst(species: pd.DataFrame) -> go.Figure:
    """
    Plot Kraken sunburst for species. Using the above function.

    Args:
        species (pd.DataFrame): Species table.

    Returns:
        go.Figure: Sunburst plot.
    """
    # Species rows whose parent is "unclassified <Genus>" are grouped under that genus.
    table = species.assign(parent_human_readable=species["parent_human_readable"].str.removeprefix("unclassified "))
    return plot_kraken_sunburst(table, ["Genus", "Species"])
