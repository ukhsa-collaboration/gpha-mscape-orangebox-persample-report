"""
The build html report for a sample script exists to create an HTML page from sample outputs.

This module uses the formatters to take the raw data from input_loaders and builds the report section by section,
in the order the report config (report_config.json) lists them.

Like a booklet: the config is the contents page, the formatters write each section, the template is the
blank layout, and this file puts them together.

Order of calls (make_sample_report, at the bottom, runs everything):
    load_config -> load_sample_inputs -> build_sections -> make_html -> write the file
    make_html runs check_config, then render_sections, which calls chart_html for any section with a chart.

IMPORTANT INFORMATION - every "key" in the config's sections must be a key that build_sections returns, and every
"chart" must be a name in CHARTS. check_config stops the report with a clear error if they don't match.
"""

import datetime
import json
import logging
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from plotly.offline import get_plotlyjs_version

from modules import charts, formatters
from modules.input_loaders import load_sample_inputs

logger = logging.getLogger(__name__)

# The templates and the default config are installed with the package (see package-data in pyproject.toml),
# so they are found next to this file wherever the code runs, including inside the container.
TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"
TEMPLATE_NAME = "sample_report.html"
DEFAULT_CONFIG = Path(__file__).resolve().parent / "report_config.json"

# chart name in the config -> (input it needs, function that draws it)
CHARTS = {
    "sylph_sunburst": ("sylph", lambda data: charts.plot_sylph_sunburst(formatters.summarize_sylph_taxonomy(data))),
    "kraken_genus_sunburst": ("kraken_genera", charts.plot_kraken_genus_sunburst),
    "kraken_species_sunburst": ("kraken_species", charts.plot_kraken_species_sunburst),
}


def load_config(config_path: Path | None = None) -> dict:
    """
    Read the report config. ie. reads the contents page.

    Args:
        config_path (Path | None): A report config JSON. None uses the report_config.json installed with the code.

    Returns:
        dict: the report title, description, author details and the list of sections.
    """
    path = Path(config_path) if config_path else DEFAULT_CONFIG
    logger.info("Using report config %s", path)
    return json.loads(path.read_text(encoding="utf-8"))


def check_config(config: dict, section_keys) -> None:
    """
    Raise a ValueError if the config names a section or chart the code doesn't have, so a typo in the config
    is caught before any HTML is written.

    Args:
        config (dict): The report config.
        section_keys: The keys that build_sections returns.
    """
    for entry in config["sections"]:
        if entry["key"] not in section_keys:
            raise ValueError(
                f"Config section '{entry['key']}' has no formatter. Known sections: {sorted(section_keys)}"
            )
        if "chart" in entry and entry["chart"] not in CHARTS:
            raise ValueError(f"Config chart '{entry['chart']}' is not defined. Known charts: {sorted(CHARTS)}")


def build_sections(inputs: dict) -> dict[str, formatters.FormattedSection]:
    """
    Run every formatter on the loaded inputs. Each formatter will return a formatted section.

    Args:
        inputs (dict): the output of input_loaders.load_sample_inputs.

    Returns:
        dict mapping each section key (as used in the config) to its FormattedSection.
    """
    return {
        "metadata": formatters.format_metadata(inputs["metadata"]),
        "qc": formatters.format_qc(inputs["qc"]),
        # HCID is the only formatted section which will take two inputs, based on the hcid flags I found before. It takes counts and warnings.
        #  TODO: check rachael is happy with warning status when done.
        "hcid": formatters.format_hcid(inputs["hcid_counts"], inputs["hcid_warnings"]),
        "kraken_genera": formatters.format_kraken_genera(inputs["kraken_genera"]),
        "kraken_species": formatters.format_kraken_species(inputs["kraken_species"]),
        "sylph": formatters.format_sylph_results(inputs["sylph"]),
        "viral_aligner": formatters.format_viral_aligner(inputs["viral_aligner"]),
    }


def chart_html(name: str, inputs: dict) -> str:
    """The chart as an HTML fragment, or "" when the sample has no data for it."""
    input_key, draw = CHARTS[name]
    data = inputs[input_key]
    if data is None or data.empty:
        logger.info("Chart %s skipped: no %s data", name, input_key)
        return ""
    # plotly.js is loaded once by the template, so each chart leaves it out.
    #########################
    # EDIT HERE: If you want to include plotly.js in each chart, change include_plotlyjs to True.
    # This increases the size of the output, but will enable internet free viewing of the report. (sans logos at top)
    #########################
    return draw(data).update_layout(height=650).to_html(full_html=False, include_plotlyjs=False)


def render_sections(config: dict, sections: dict[str, formatters.FormattedSection], inputs: dict) -> list[dict]:
    """
    Turn the formatted sections into the title / description / HTML / chart fragments the template loops over.

    Args:
        config (dict): The report config. Its "sections" list sets the order of the report.
        sections (dict): The formatted sections, from build_sections.
        inputs (dict): The loaded inputs, needed to draw the charts.

    Returns:
        list of dicts (number, title, description, html, chart_html), one per section.
    """
    rendered = []
    # Loop over sections in the order the config lists them
    for number, entry in enumerate(config["sections"], start=1):
        rendered.append(
            {
                "number": number,
                "title": entry["title"],
                "description": entry["description"],
                "html": sections[entry["key"]].to_html(datatable=entry.get("datatable", True)),
                "chart_html": chart_html(entry["chart"], inputs) if "chart" in entry else "",
            }
        )
    return rendered


def make_html(config: dict, sample_id: str, sections: dict[str, formatters.FormattedSection], inputs: dict) -> str:
    """
    Create the HTML report for one sample.

    Args:
        config (dict): The report config.
        sample_id (str): The CLIMB ID shown in the report heading.
        sections (dict): The formatted sections, from build_sections.
        inputs (dict): The loaded inputs, needed to draw the charts.

    Returns:
        str: the full HTML page.
    """
    check_config(config, sections.keys())
    env = Environment(loader=FileSystemLoader(TEMPLATE_DIR), autoescape=select_autoescape(["html"]))
    template = env.get_template(TEMPLATE_NAME)
    return template.render(
        report_title=config["report_title"],
        report_description=config["report_description"],
        report_info=config["project"],
        report_owner=f"{config['author']} | {config['contact']}",
        sample_id=sample_id,
        report_date=datetime.datetime.now().strftime("%Y.%m.%d"),
        plotly_version=get_plotlyjs_version(),
        sections=render_sections(config, sections, inputs),
    )


def make_sample_report(
    folder: Path,
    sample_id: str,
    output_path: Path,
    config_path: Path | None = None,
    metadata_path: Path | None = None,
) -> Path:
    """
    Load one sample's outputs and write its HTML report.

    Args:
        folder (Path): The sample's output folder.
        sample_id (str): The CLIMB ID.
        output_path (Path): Where to write the HTML file.
        config_path (Path | None): A report config JSON. None uses the report_config.json installed with the code.
        metadata_path (Path | None): Path to the sample metadata JSON, if there is one.

    Returns:
        Path: the report that was written.
    """
    config = load_config(config_path)
    inputs = load_sample_inputs(folder, sample_id, metadata_path)
    report = make_html(config, sample_id, build_sections(inputs), inputs)
    output_path = Path(output_path)
    output_path.write_text(report, encoding="utf-8")
    logger.info("Wrote report for %s to %s", sample_id, output_path)
    return output_path
