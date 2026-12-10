"""
The build html report for a sample script exists to create an HTML page from sample outputs. 

IMPORTANT INFORMATION!!!!!!!! - every key that build_sections returns must exist in SECTION LAYOUT.   

This module uses the formatters to take the raw data fgrom input_loaders and load it section by section in the order defined in SECTION_LAYOUT for the report.

"""

import datetime
import logging
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from modules import formatters
from modules.input_loaders import load_sample_inputs

logger = logging.getLogger(__name__)

# Identify the template directory and find Mike's sample report
TEMPLATE_DIR = Path(__file__).resolve().parents[1] / "reports" / "templates"
TEMPLATE_NAME = "sample_report.html"

# (title, description, whether the table gets DataTables search / paging), in report order. 
# TODO: fix the input for hcid. 
SECTION_LAYOUT = {
    "metadata": ("Sample metadata", "Details of the sample as recorded in Onyx.", False),
    "qc": ("QC metrics", "Read level quality control for the sample.", False),
    "hcid": ("HCID screening", "Screening for high consequence infectious disease taxa.", False),
    "kraken_genera": ("Kraken: top genera", "Genera with the highest share of classified reads.", True),
    "kraken_species": ("Kraken: species", "All species, highest confidence and share of reads first.", True),
    "sylph": ("Sylph: bacteria and archaea", "Genome level matches, strongest coverage first.", True),
    "viral_aligner": ("Viral aligner: top viruses", "Viruses with the highest alignment score.", True),
}


def build_sections(inputs: dict) -> dict[str, formatters.FormattedSection]:
    """
    Run every formatter on the loaded inputs. Each formatter will return a formatted section. 

    Args:
        inputs (dict): the output of input_loaders.load_sample_inputs.

    Returns:
        dict mapping each key of SECTION_LAYOUT to its FormattedSection, in report order.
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


def render_sections(sections: dict[str, formatters.FormattedSection]) -> list[dict]:
    """Turn the formatted sections into the title / description / HTML fragments the template loops over."""
    rendered = []
    # Loop over sections in order of SECTION_LAYOUT
    for number, (key, section) in enumerate(sections.items(), start=1):
        title, description, datatable = SECTION_LAYOUT[key]
        # Get layout info for this section
        rendered.append(
            {
                "number": number,
                "title": title,
                "description": description,
                "html": section.to_html(datatable=datatable),
            }
        )
    return rendered


def make_html(sample_id: str, sections: dict[str, formatters.FormattedSection]) -> str:
    """
    Create the HTML report for one sample.

    Args:
        sample_id (str): The CLIMB ID shown in the report heading.
        sections (dict): The formatted sections, from build_sections.

    Returns:
        str: the full HTML page.
    """
    env = Environment(loader=FileSystemLoader(TEMPLATE_DIR), autoescape=select_autoescape(["html"]))
    template = env.get_template(TEMPLATE_NAME)
    return template.render(
        sample_id=sample_id,
        report_date=datetime.datetime.now().strftime("%Y.%m.%d"),
        sections=render_sections(sections),
    )


def make_sample_report(folder: Path, sample_id: str, output_path: Path, metadata_path: Path | None = None) -> Path:
    """
    Load one sample's outputs and write its HTML report.

    Args:
        folder (Path): The sample's output folder.
        sample_id (str): The CLIMB ID.
        output_path (Path): Where to write the HTML file.
        metadata_path (Path | None): Path to the sample metadata JSON, if there is one.

    Returns:
        Path: the report that was written.
    """
    inputs = load_sample_inputs(folder, sample_id, metadata_path)
    report = make_html(sample_id, build_sections(inputs))
    output_path = Path(output_path)
    output_path.write_text(report, encoding="utf-8")
    logger.info("Wrote report for %s to %s", sample_id, output_path)
    return output_path
