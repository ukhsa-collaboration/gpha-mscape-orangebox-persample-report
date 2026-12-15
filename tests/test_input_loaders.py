import json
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


def test_input_loaders():
    test_json_path = Path(__file__).parent / "data" / "C-TEST.claspar-krakenbacteria.analysis_fields.json"

    loaded_data = load_json(test_json_path)
    assert isinstance(loaded_data, dict)

    normalized_df = normalize_json(loaded_data)
    assert isinstance(normalized_df, pd.DataFrame)
    assert len(normalized_df) == 1


def test_json_loader():
    test_json_path = Path(__file__).parent / "data" / "C-TEST.claspar-krakenbacteria.analysis_fields.json"
    loaded_data = load_json(test_json_path)
    assert loaded_data["devscape_records"] == ["C-TEST"]


def test_load_claspar_csv():
    test_csv_path = Path(__file__).parent / "data" / "C-TEST_kraken_processed_species.csv"
    assert load_claspar_csv(test_csv_path) is not None
    assert load_claspar_csv(test_csv_path).shape[0] > 0


def test_load_metadata_and_format():
    path = Path(__file__).parent / "data" / "C-TEST_metadata.json"
    metadata = load_metadata(path)
    assert len(metadata) == 1

    table = format_metadata(metadata).table.set_index("Field")["Value"]
    assert table["CLIMB ID"] == "C-TEST"
    assert table["Site"] == "ukhsa"
    assert table["Published date"] == "01/09/2026"
    assert table["Collection date"] == "01/01/2020"

    assert load_metadata(path.parent / "missing.json") is None


def test_load_metadata_accepts_python_style_methods(tmp_path):
    # Samplesheet rows store Onyx fields like "methods" as Python-style text (single quotes), not JSON.
    path = tmp_path / "C-1_metadata.json"
    path.write_text(json.dumps({"climb_id": "C-1", "site": "synthscape", "methods": "{'coverage': '10x'}"}))
    result = load_metadata(path)
    assert result.loc[0, "site"] == "synthscape"


QC_FILE = Path(__file__).parent / "data" / "C-TEST_qc_results.json"


def test_load_qc_results_reads_one_row():
    qc = load_qc_results(QC_FILE)
    assert len(qc) == 1
    assert qc.loc[0, "total_reads"] == 70
    assert qc.loc[0, "total_reads_qc"] == "Fail"


def test_load_qc_results_missing_file_gives_none():
    assert load_qc_results(QC_FILE.parent / "missing_qc_results.json") is None


def test_load_sample_inputs():
    test_folder = Path(__file__).parent / "data"
    sample_id = "C-TEST"

    result = load_sample_inputs(test_folder, sample_id)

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
    assert result["hcid_warnings"] == []


## TODO: make assertion for positive hcid cases.
