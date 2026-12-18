from pathlib import Path

import pandas as pd

from modules.formatters import format_metadata
from modules.input_loaders import (
    load_claspar_csv,
    load_json,
    load_metadata,
    load_qc_results,
    load_sample_inputs,
    normalize_json,
)


def test_json_loader_and_normalize():
    # test the json loading function and the normalization function
    test_json_path = Path(__file__).parent / "data" / "C-TEST.claspar-krakenbacteria.analysis_fields.json"

    loaded_data = load_json(test_json_path)
    assert isinstance(loaded_data, dict)
    assert loaded_data["devscape_records"] == ["C-TEST"]

    normalized_df = normalize_json(loaded_data)
    assert isinstance(normalized_df, pd.DataFrame)
    assert len(normalized_df) == 1


def test_load_claspar_csv():
    test_csv_path = Path(__file__).parent / "data" / "C-TEST_kraken_processed_species.csv"
    # the processed Kraken CSV loads (not None) and has at least one data row
    assert load_claspar_csv(test_csv_path) is not None
    assert load_claspar_csv(test_csv_path).shape[0] > 0


def test_load_metadata_and_format():
    path = Path(__file__).parent / "data" / "C-TEST_metadata.json"
    metadata = load_metadata(path)
    assert len(metadata) == 1  # one sample, so one row

    # run through the formatter to check loader and formatter agree on column names
    table = format_metadata(metadata).table.set_index("Field")["Value"]
    assert table["CLIMB ID"] == "C-TEST"
    assert table["Site"] == "ukhsa"
    # dates are reformatted to DD/MM/YYYY
    assert table["Published date"] == "01/09/2026"
    assert table["Collection date"] == "01/01/2020"

    # a missing file returns None rather than raising
    assert load_metadata(path.parent / "missing.json") is None


# fixture matches QC_ROW in test_formatters.py (70 reads, total_reads_qc = "Fail")
QC_FILE = Path(__file__).parent / "data" / "C-TEST_qc_results.json"


def test_load_qc_results_reads_one_row():
    qc = load_qc_results(QC_FILE)
    assert len(qc) == 1  # the QC JSON is a flat dict, so it becomes one row
    assert qc.loc[0, "total_reads"] == 70
    assert qc.loc[0, "total_reads_qc"] == "Fail"


def test_load_qc_results_missing_file_gives_none():
    # missing QC file gives None, which the formatter reports as "missing"
    assert load_qc_results(QC_FILE.parent / "missing_qc_results.json") is None


def test_load_sample_inputs():
    # folder holds fixtures for C-TEST, but no HCID files and no metadata path is passed
    test_folder = Path(__file__).parent / "data"
    sample_id = "C-TEST"

    result = load_sample_inputs(test_folder, sample_id)

    # the full set of keys the report builder relies on; add new input types here
    assert set(result) == {
        "metadata",
        "qc",
        "hcid_counts",
        "hcid_warnings",
        "kraken_genera",
        "kraken_species",
        "sylph",
        "viral_aligner",
    }

    # Every input with a file in the folder loads as a non-empty table, QC included
    for key in ("kraken_genera", "kraken_species", "sylph", "viral_aligner", "qc"):
        assert isinstance(result[key], pd.DataFrame)
        assert len(result[key]) > 0

    # Inputs without a file load as None / empty. Metadata is None because no metadata path was passed.
    assert result["metadata"] is None
    assert result["hcid_counts"] is None
    assert result["hcid_warnings"] == []  # an empty list (not None) so callers can iterate directly


# TODO: add HCID fixtures (counts CSV + warnings JSON) and assert the flagged case loads
