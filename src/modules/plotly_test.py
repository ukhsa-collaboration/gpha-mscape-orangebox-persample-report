from pathlib import Path
import zlib
from modules import input_loaders
from modules import formatters
import pandas as pd
import plotly.express as px


DOMAIN_COLOUR = "#c8c8c8"
PALETTE = [
    "#8dd3c7", "#c6aa63", "#bebada", "#fb8072", "#80b1d3", "#fdb462",
    "#b3de69", "#fccde5", "#bc80bd", "#ccebc5", "#3fa33f",
]
# Fixed colours for specific phyla; any phylum not listed gets a palette colour.
PHYLUM_COLOURS = {
    "Bacillota": "#43b185",
}


def lighten(hex_colour: str, amount: float) -> str:
    """Mix a hex colour with white; amount 0 = unchanged, 1 = white."""
    rgb = [int(hex_colour[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(c + (255 - c) * amount):02x}" for c in rgb)


def node_paths(trace) -> list[list[str]]:
    """Labels from the top ring down to each node, e.g. ["Bacteria", "Bacillota"].

    Built from the parent links rather than splitting ids on "/", because taxon
    names can contain a "/" themselves.
    """
    labels = dict(zip(trace.ids, trace.labels))
    parents = dict(zip(trace.ids, trace.parents))
    paths = []
    for node_id in trace.ids:
        path = []
        while node_id:
            path.insert(0, labels[node_id])
            node_id = parents[node_id]
        paths.append(path)
    return paths


def phylum_colour(phylum: str) -> str:
    """Fixed colour if defined, otherwise a stable pick from the palette."""
    return PHYLUM_COLOURS.get(phylum) or PALETTE[zlib.crc32(phylum.encode()) % len(PALETTE)]


def plot_sylph_sunburst(taxonomy: formatters.FormattedSection):
    """Sunburst of Sylph taxonomy (Domain to Species), sized by taxonomic abundance."""
    fig = px.sunburst(
        taxonomy.table,
        path=formatters.RANK_COLUMNS,
        values="Taxonomic abundance (%)",
    )
    trace = fig.data[0]
    colors, ranks = [], []
    for parts in node_paths(trace):
        depth = len(parts) - 1
        ranks.append([formatters.RANK_COLUMNS[depth]])
        if depth == 0:
            colors.append(DOMAIN_COLOUR)
        else:
            # Lower ranks get a lighter shade of their phylum's colour.
            colors.append(lighten(phylum_colour(parts[1]), 0.12 * (depth - 1)))

    trace.customdata = ranks
    trace.marker = dict(colors=colors, line=dict(color="white", width=1))
    trace.hovertemplate = (
        "%{label}<br>Rank: %{customdata[0]}<br>Taxonomic abundance (%): %{value:.2f}%<extra></extra>"
    )
    fig.update_layout(margin=dict(t=30, l=0, r=0, b=0))
    return fig


def plot_kraken_sunburst(table: pd.DataFrame, ranks: list[str]):
    """Two-ring Kraken sunburst (parent rank inside, child rank outside), sized by percentage of reads.

    Expects the ClasPar Kraken table: human_readable is the child and
    parent_human_readable is the parent.
    """
    parent, child = ranks
    table = table.rename(
        columns={"parent_human_readable": parent, "human_readable": child, "percentage": "Reads (%)"}
    )
    fig = px.sunburst(table, path=ranks, values="Reads (%)")
    trace = fig.data[0]
    colors, node_ranks = [], []
    for parts in node_paths(trace):
        node_ranks.append([ranks[len(parts) - 1]])
        # The child ring is a lighter shade of its parent's colour.
        colors.append(lighten(phylum_colour(parts[0]), 0.15 * (len(parts) - 1)))

    trace.customdata = node_ranks
    trace.marker = dict(colors=colors, line=dict(color="white", width=1))
    trace.hovertemplate = "%{label}<br>Rank: %{customdata[0]}<br>Reads (%): %{value:.2f}%<extra></extra>"
    fig.update_layout(margin=dict(t=30, l=0, r=0, b=0))
    return fig


def plot_kraken_genus_sunburst(genera: pd.DataFrame):
    return plot_kraken_sunburst(genera, ["Family", "Genus"])


def plot_kraken_species_sunburst(species: pd.DataFrame):
    # Species rows whose parent is "unclassified <Genus>" are grouped under that genus.
    table = species.assign(parent_human_readable=species["parent_human_readable"].str.removeprefix("unclassified "))
    return plot_kraken_sunburst(table, ["Genus", "Species"])


def main():
    folder = Path("tests/data")
    sample = ""
    sylph = input_loaders.load_claspar_csv(folder / f"{sample}_sylph_processed.csv")
    genera = input_loaders.load_claspar_csv(folder / f"{sample}_kraken_processed_genera.csv")
    species = input_loaders.load_claspar_csv(folder / f"{sample}_kraken_processed_species.csv")

    plot_sylph_sunburst(formatters.summarize_sylph_taxonomy(sylph)).write_html("sylph_sunburst.html")
    plot_kraken_genus_sunburst(genera).write_html("kraken_genus_sunburst.html")
    plot_kraken_species_sunburst(species).write_html("kraken_species_sunburst.html")


if __name__ == "__main__":
    main()
