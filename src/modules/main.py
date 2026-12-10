#!/usr/bin/env python3

"""
main
"""

import argparse
import datetime
import json
import logging
import sys
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from plotly.offline import get_plotlyjs_version

from modules import charts, formatters, input_loaders, make_html

logger = logging.getLogger(__name__)


TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"
DEFAULT_CONFIG = Path(__file__).resolve().parent / "report_config.json"

# chart name in the config -> (input it needs, function that draws it)
CHARTS = {
    "sylph_sunburst": ("sylph", lambda data: charts.plot_sylph_sunburst(formatters.summarize_sylph_taxonomy(data))),
    "kraken_genus_sunburst": ("kraken_genera", charts.plot_kraken_genus_sunburst),
    "kraken_species_sunburst": ("kraken_species", charts.plot_kraken_species_sunburst),
}


def chart_html(name: str, inputs: dict) -> str:
    """The chart as an HTML fragment, or "" when the sample has no data for it."""
    input_key, draw = CHARTS[name]
    data = inputs[input_key]
    if data is None or data.empty:
        logger.info("Chart %s skipped: no %s data", name, input_key)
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
    return env.get_template("sample_report.html").render(
        report_title=config["report_title"],
        report_description=config["report_description"],
        report_info=config["project"],
        report_owner=f"{config['author']} | {config['contact']}",
        sample_id=sample_id,
        report_date=datetime.datetime.now().strftime("%Y.%m.%d"),
        plotly_version=get_plotlyjs_version(),
        sections=sections,
    )


def generate_report(
    folder: str, sample_id: str, output: Path, config_path: str | None = None, metadata_path: str | None = None
) -> None:
    config_path = Path(config_path) if config_path else DEFAULT_CONFIG
    config = json.loads(config_path.read_text(encoding="utf-8"))
    metadata = Path(metadata_path) if metadata_path else Path(folder) / f"{sample_id}_metadata.json"
    inputs = input_loaders.load_sample_inputs(Path(folder), sample_id, metadata)
    output.write_text(render_report(config, sample_id, inputs), encoding="utf-8")


def get_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Make the per-sample HTML report from report_config.json.")
    parser.add_argument("--input", "-i", required=True, help="Folder holding the sample's output files")
    parser.add_argument("--sample-id", "-s", required=True, help="CLIMB ID, used as the file name prefix")
    parser.add_argument("--output", "-o", required=True, help="HTML file to write")
    parser.add_argument(
        "--config", "-c", default=None, help="Report config JSON (default: the report_config.json next to the code)"
    )
    parser.add_argument(
        "--metadata", "-m", default=None, help="Sample metadata JSON (default: <input>/<sample-id>_metadata.json)"
    )
    parser.add_argument("--log-file", "-l", default=None, help="Log file (default: the output path with a .log suffix)")
    parser.add_argument("--verbose", "-v", action="store_true", help="Also log DEBUG messages to the log file")
    return parser.parse_args()


def set_up_logger(log_file: Path, verbose: bool = False) -> logging.Logger:
    """
    Log everything (INFO, or DEBUG if verbose) to the log file in append mode, so older runs are kept,
    and send warnings and errors to stderr so they show in the terminal.
    """
    logger = logging.getLogger()
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)
    logger.handlers.clear()  # avoid duplicate lines if this is called twice
    formatter = logging.Formatter("[%(asctime)s] %(levelname)s %(name)s: %(message)s")

    file_handler = logging.FileHandler(log_file, mode="a", encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler(sys.stderr)
    console_handler.setLevel(logging.WARNING)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    return logger


def main() -> int:
    args = get_args()
    output = Path(args.output)
    log_file = Path(args.log_file) if args.log_file else output.with_suffix(".log")
    set_up_logger(log_file, args.verbose)

    logger.info("Report for %s starting: input=%s config=%s", args.sample_id, args.input, args.config)
    try:
        generate_report(args.input, args.sample_id, output, args.config, args.metadata)
    except Exception:
        # logger.exception records the traceback in the log file as well as the terminal
        logger.exception("Report for %s failed", args.sample_id)
        return 1
    logger.info("Report for %s written to %s", args.sample_id, output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
