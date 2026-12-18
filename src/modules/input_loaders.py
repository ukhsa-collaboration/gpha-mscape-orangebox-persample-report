"""
Load the per-sample report's input files into pandas.

Every loader returns None when its file is missing, so the formatters can show "Not available" rather than crash.
An empty file gives an empty DataFrame ("No results"). Inputs: ClasPar CSVs (Kraken genera and species, Sylph,
viral aligner), the QC results JSON, the sample metadata JSON and the Scylla HCID outputs (hcid/ folder).
"""

import json
import logging
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)


def load_json(path: Path) -> dict:
    """
    Load a json file and return the contents as a dictionary.

    Args:
        path (Path): Path to the JSON file.

    Returns:
        dict: The contents of the JSON file as a dictionary.
    """
    try:
        with Path(path).open() as f:
            data = json.load(f)
    except Exception as e:
        logger.error(f"Error loading JSON file from {path}: {e}")
        raise
    return data


def normalize_json(data: dict) -> pd.DataFrame:
    """
    Function takes dict data and normalizes it into a pandas DataFrame.
    It also normalizes any nested fields specified in the methods list.

    Args:
        data (dict): The input data to be normalized.

    Returns:
        pd.DataFrame: A DataFrame containing the normalized data.
    """
    data = data.copy()

    for field in ("methods", "result_metrics"):
        if isinstance(data.get(field), str):
            data[field] = json.loads(data[field])

    return pd.json_normalize(data, sep="_")


def load_hcid_outputs(folder: Path) -> tuple[pd.DataFrame | None, list[dict]]:
    """
    Load the outputs of Scylla's check_hcid_status module for one sample.

    The folder contains:
        hcid.counts.csv (older samples: {CLIMB-ID}.hcid.counts.csv) - every screened sample has one
        {CLIMB-ID}.{taxid}.warning.json - one per flagged HCID taxon, flagged samples only

    Args:
        folder (Path): The sample's HCID output folder.

    Returns:
        The counts table (None if no counts file was found) and a list of warning dictionaries
        (empty if the sample did not flag).
    """
    folder = Path(folder)
    if not folder.is_dir():
        logger.warning(f"HCID folder not found: {folder}")
        return None, []

    counts_files = sorted(folder.glob("*hcid.counts.csv"))
    if not counts_files:
        logger.warning(f"No hcid.counts.csv found in {folder}")
        counts = None
    else:
        if len(counts_files) > 1:
            raise ValueError(f"More than one hcid.counts.csv found in {folder}: {counts_files}")
        counts = pd.read_csv(counts_files[0])
        logger.info(f"Loaded HCID counts from {counts_files[0]}")

    warning_files = sorted(folder.glob("*.warning.json"))
    warnings = [load_json(path) for path in warning_files]
    logger.info(f"Found {len(warnings)} HCID warning file(s) in {folder}")

    return counts, warnings


def load_claspar_csv(path: Path) -> pd.DataFrame | None:
    """
    Load a ClasPar processed CSV (Kraken, Sylph or viral aligner).

    ClasPar writes a file containing only a newline when a classifier found nothing,
    which pd.read_csv rejects with EmptyDataError.

    Args:
        path (Path): Path to the ClasPar CSV.

    Returns:
        None if the file does not exist (result unknown), an empty DataFrame if the
        file exists but holds no rows (no results), otherwise the table.
    """
    path = Path(path)
    if not path.is_file():
        logger.warning("ClasPar file not found: %s", path)
        return None

    try:
        data = pd.read_csv(path)
    except pd.errors.EmptyDataError:
        logger.info("ClasPar file is empty: %s", path)
        return pd.DataFrame()

    logger.info("Loaded %d rows from %s", len(data), path)
    return data


def load_qc_results(path: Path) -> pd.DataFrame | None:
    """
    Load the flat {CLIMB-ID}_qc_results.json written by mscape-sample-qc.

    Args:
        path (Path): Path to the QC results JSON.

    Returns:
        None if the file does not exist, otherwise a one row DataFrame with a column per metric.
    """
    path = Path(path)
    if not path.is_file():
        logger.warning("QC results file not found: %s", path)
        return None
    return normalize_json(load_json(path))


def load_metadata(path: Path | None) -> pd.DataFrame | None:
    """
    Load the sample metadata JSON (flattened, one row).

    Args:
        path (Path | None): Path to the metadata JSON, or None if there isn't one.

    Returns:
        None if there is no file, otherwise a one row DataFrame.
    """
    if path is None or not Path(path).is_file():
        logger.warning("Metadata file not found: %s", path)
        return None
    # The metadata is a flat Onyx record: the report only reads plain fields (site, dates, ...) from it.
    # Its "methods" field arrives from the samplesheet as Python-style text with single quotes, not JSON,
    # so it must not go through normalize_json, which would try to decode it and fail.
    return pd.json_normalize(load_json(Path(path)), sep="_")


# load all the inputs!
def load_sample_inputs(folder: Path, sample_id: str, metadata_path: Path | None = None) -> dict:
    """
    Load every input the per-sample report needs from one sample's output folder.

    Expected files in the folder (a missing file loads as None, so the report can say the result is unavailable):
        {id}_kraken_processed_genera.csv, {id}_kraken_processed_species.csv,
        {id}_sylph_processed.csv, {id}_viral_aligner_processed.csv,
        {id}_qc_results.json, and an hcid/ subfolder (see load_hcid_outputs).

    Args:
        folder (Path): The sample's output folder.
        sample_id (str): The CLIMB ID, used as the file name prefix.
        metadata_path (Path | None): Path to the sample metadata JSON, if there is one.

    Returns:
        dict with keys metadata, qc, hcid_counts, hcid_warnings, kraken_genera, kraken_species, sylph, viral_aligner.
    """
    folder = Path(folder)
    hcid_counts, hcid_warnings = load_hcid_outputs(folder / "hcid")
    return {
        "metadata": load_metadata(metadata_path),
        "qc": load_qc_results(folder / f"{sample_id}_qc_results.json"),
        "hcid_counts": hcid_counts,
        "hcid_warnings": hcid_warnings,
        "kraken_genera": load_claspar_csv(folder / f"{sample_id}_kraken_processed_genera.csv"),
        "kraken_species": load_claspar_csv(folder / f"{sample_id}_kraken_processed_species.csv"),
        "sylph": load_claspar_csv(folder / f"{sample_id}_sylph_processed.csv"),
        "viral_aligner": load_claspar_csv(folder / f"{sample_id}_viral_aligner_processed.csv"),
    }
