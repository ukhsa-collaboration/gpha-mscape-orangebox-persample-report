from modules import formatters
import plotly.express as px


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

            