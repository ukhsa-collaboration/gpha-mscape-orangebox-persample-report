"""
Mock per-sample report driven by report_config.json.

Run from the project root:
    PYTHONPATH=src python -m modules.mock_report -i tests/data -s C-9CFBA3A157 -o mock_report.html
"""
import argparse
import datetime
import json
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from plotly.offline import get_plotlyjs_version

from modules import formatters, input_loaders, make_html, plotly_test

TEMPLATE_DIR = Path(__file__).resolve().parents[1] / "reports" / "templates"

# chart name in the config -> (input it needs, function that draws it)
CHARTS = {
    "sylph_sunburst": ("sylph", lambda data: plotly_test.plot_sylph_sunburst(formatters.summarize_sylph_taxonomy(data))),
    "kraken_genus_sunburst": ("kraken_genera", plotly_test.plot_kraken_genus_sunburst),
    "kraken_species_sunburst": ("kraken_species", plotly_test.plot_kraken_species_sunburst),
}


def chart_html(name: str, inputs: dict) -> str:
    """The chart as an HTML fragment, or "" when the sample has no data for it."""
    input_key, draw = CHARTS[name]
    data = inputs[input_key]
    if data is None or data.empty:
        return ""
    return draw(data).update_layout(height=650).to_html(full_html=False, include_plotlyjs=False)


def render_report(config: dict, sample_id: str, inputs: dict) -> str:
    """Render the sections listed in the config, in the config's order, for one sample."""
    formatted = make_html.build_sections(inputs)
    sections = []
    for number, entry in enumerate(config["sections"], start=1):
        sections.append(
            {
                "number": number,
                "title": entry["title"],
                "description": entry["description"],
                "html": formatted[entry["key"]].to_html(datatable=entry.get("datatable", True)),
                "chart_html": chart_html(entry["chart"], inputs) if "chart" in entry else "",
            }
        )

    env = Environment(loader=FileSystemLoader(TEMPLATE_DIR), autoescape=select_autoescape(["html"]))
    return env.get_template("mock_report.html").render(
        report_title=config["report_title"],
        report_description=config["report_description"],
        report_info=config["project"],
        report_owner=f"{config['author']} | {config['contact']}",
        sample_id=sample_id,
        report_date=datetime.datetime.now().strftime("%Y.%m.%d"),
        plotly_version=get_plotlyjs_version(),
        sections=sections,
    )


def main(folder: str, sample_id: str, output: str, config_path: str, metadata_path: str | None = None) -> None:
    config = json.loads(Path(config_path).read_text(encoding="utf-8"))
    metadata = Path(metadata_path) if metadata_path else None
    inputs = input_loaders.load_sample_inputs(Path(folder), sample_id, metadata)
    Path(output).write_text(render_report(config, sample_id, inputs), encoding="utf-8")


def get_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Make a mock per-sample HTML report from report_config.json.")
    parser.add_argument("--input", "-i", required=True, help="Folder holding the sample's output files")
    parser.add_argument("--sample-id", "-s", required=True, help="CLIMB ID, used as the file name prefix")
    parser.add_argument("--output", "-o", required=True, help="HTML file to write")
    parser.add_argument("--config", "-c", default="report_config.json", help="Report config (default: %(default)s)")
    parser.add_argument("--metadata", "-m", default=None, help="Sample metadata JSON, if there is one")
    return parser.parse_args()


if __name__ == "__main__":
    args = get_args()
    main(args.input, args.sample_id, args.output, args.config, args.metadata)
