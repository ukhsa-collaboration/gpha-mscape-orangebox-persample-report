from modules import formatters
import plotly.express as px
import zlib

def lighten(hex_colour: str, amount: float) -> str:
    """Mix a hex colour with white; amount 0 = unchanged, 1 = white."""
    rgb = [int(hex_colour[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(c + (255 - c) * amount):02x}" for c in rgb)

def phylum_colour(phylum: str) -> str:
    """Fixed colour if defined, otherwise a stable pick from the palette."""
    return PHYLUM_COLOURS.get(phylum) or PALETTE[zlib.crc32(phylum.encode()) % len(PALETTE)]

DOMAIN_COLOUR = "#c8c8c8"
PALETTE = [
    "#8dd3c7", "#ffffb3", "#bebada", "#fb8072", "#80b1d3", "#fdb462",
    "#b3de69", "#fccde5", "#bc80bd", "#ccebc5", "#ffed6f",
]
# Fixed colours for specific phyla; any phylum not listed gets a palette colour.
PHYLUM_COLOURS = {
    "Bacillota": "#43b185",
}

def plot_sylph_sunburst(taxonomy: formatters.FormattedSection):
    """
    Plot a sunburst for the sylph taxonomy. 
    Uses the parsed sylph taxonomy from the summarize_sylph taxonomy function.. 

    Args:
        taxonomy (FormattedSection): FormattedSection with sylph taxonomy. seperated datastring for the sylph taxonomy.
    
    Returns:
        A sunburst plot object. (HTML)
    """
    fig = px.sunburst(
        taxonomy.table, 
        path=formatters.RANK_COLUMNS,
        values="Taxonomic Abundance (%)", 
        hover_data=["Taxonomic Abundance (%)", ]
    )
    fig.update_traces(hovertemplate="%{label}: %{value}")
    fig.update_layout(margin=dict(t=30, l=0, r=0, b=0))

    return fig

def plot_kraken_genus_sunburst(taxonomy: formatters.FormattedSection):
    fig = px.sunburst(
        taxonomy.table,
        path=["Genus"],
        values="Taxonomic Abundance (%)"
    )
    fig.update_layout(margin=dict(t=30, l=0, r=0, b=0))
    fig.update_traces(hovertemplate="%{label}: %{value}": )
    return fig

            