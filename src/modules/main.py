#!/usr/bin/env python3

"""
Command line entry point for the per-sample report.

Installed as the `per_sample_report` command (see [project.scripts] in pyproject.toml). It reads the arguments,
sets up logging, then hands over to make_html.make_sample_report, which builds and writes the report.
"""

import argparse
import logging
import sys
from pathlib import Path

from modules import make_html

logger = logging.getLogger(__name__)


def generate_report(
    folder: str, sample_id: str, output: Path, config_path: str | None = None, metadata_path: str | None = None
) -> Path:
    """
    Write the report for one sample. The metadata JSON defaults to <folder>/<sample_id>_metadata.json.

    Args:
        folder (str): The sample's output folder.
        sample_id (str): The CLIMB ID.
        output (Path): Where to write the HTML file.
        config_path (str | None): A report config JSON. None uses the report_config.json installed with the code.
        metadata_path (str | None): Path to the sample metadata JSON.

    Returns:
        Path: the report that was written.
    """
    # a wrong input path would otherwise give a report of "Not available" sections and exit 0
    if not Path(folder).is_dir():
        raise ValueError(f"Input folder not found: {folder}")
    metadata = Path(metadata_path) if metadata_path else Path(folder) / f"{sample_id}_metadata.json"
    return make_html.make_sample_report(Path(folder), sample_id, output, config_path, metadata)


def get_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Make the per-sample HTML report.")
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

    Args:
        log_file (Path): Where to write logs.
        verbose (bool): If True, log DEBUG messages.

    Returns:
        logging.Logger: the configured logger.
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
    """
    Run the report generation.

    Args:
        None it's main
    """
    args = get_args()
    output = Path(args.output)
    log_file = Path(args.log_file) if args.log_file else output.with_suffix(".log")
    # create output dirs for the output and log file if needed, nothing should fail before the log starts
    output.parent.mkdir(parents=True, exist_ok=True)
    log_file.parent.mkdir(parents=True, exist_ok=True)
    set_up_logger(log_file, args.verbose)

    logger.info("Report for %s starting: input=%s config=%s", args.sample_id, args.input, args.config)
    try:
        generate_report(args.input, args.sample_id, output, args.config, args.metadata)
    except Exception as error:
        # one clean line for Nextflow's logs; the full traceback only with --verbose
        logger.error("Report for %s failed: %s", args.sample_id, error)
        # debug shows full traceback with --verbose
        logger.debug("Traceback:", exc_info=True)
        return 1
    logger.info("Report for %s written to %s", args.sample_id, output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
