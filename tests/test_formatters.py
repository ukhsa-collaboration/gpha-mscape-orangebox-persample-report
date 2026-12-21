import pandas as pd
import pytest

from modules import formatters as f
from modules.input_loaders import load_sample_inputs
from modules.make_html import build_sections, load_config, make_html

# this will need to be extracted from the sample sheet provided by orange box, or by the json output found.
QC_ROW = {
    "total_reads": 70,
    "percentage_spike_in": 0,
    "percentage_host": 0,
    "percentage_unclassified": 27.14,
    "percentage_genus": 71.42857142857143,
    "total_reads_qc": "Fail",
    "percentage_host_qc": "Pass",
}


def kraken_rows(rank, confidence="high"):
    # define a fake kraken table with variable rank and confidence
    return pd.DataFrame(
        {
            "taxon_id": [1, 2, 3],
            "human_readable": ["A", "B", "C"],
            "parent_human_readable": ["F", "F", "F"],
            "rank": [rank, rank, "O"],
            "percentage": [1.0, 5.0, 9.0],
            "count_descendants": [10, 50, 90],
            "kraken_confidence": [confidence, confidence, confidence],
            "profile": ["Routine"] * 3,
        }
    )


def test_missing_and_empty_are_distinguished():
    # Testing the formatted sections are reading correctly, no results for rank but no data, missing for no output
    assert f.format_sylph_results(None).status == f.STATUS_MISSING
    assert f.format_sylph_results(pd.DataFrame()).status == f.STATUS_NO_RESULTS


def test_kraken_genera_top_ranked_and_filtered_by_rank():
    section = f.format_kraken_genera(kraken_rows("G"))
    assert section.status == f.STATUS_OK
    assert list(section.table["Genus"]) == ["B", "A"]  # the order-level (O) row is excluded

    assert "Rank" not in section.table.columns


def test_kraken_species_shows_high_confidence_first():
    # define rank and confidence for species
    data = kraken_rows("S")
    # redefine confidence for testing
    data["kraken_confidence"] = ["low", "high", "low"]
    # define the last row as species
    data.loc[2, "rank"] = "S"
    # format species section and return as a table
    section = f.format_kraken_species(data)
    table = section.table
    assert list(table["Species"]) == ["B", "C", "A"]  # high first, then by percentage
    assert f.format_kraken_species(kraken_rows("S", "low")).status == f.STATUS_OK


def test_missing_columns_raise():
    # assert error raised for missing columns
    with pytest.raises(ValueError, match="Kraken genera"):
        f.format_kraken_genera(pd.DataFrame({"rank": ["G"]}))


def test_metadata_blank_and_dates():
    # checking metadata returns a not recorded when stuff is missing
    data = pd.DataFrame([{"climb_id": "C-1", "site": " ", "collection_date": "2026-03-01"}])
    table = f.format_metadata(data).table.set_index("Field")["Value"]
    assert table["CLIMB ID"] == "C-1"
    assert table["Site"] == f.NOT_RECORDED
    assert table["Collection date"] == "01/03/2026"
    assert table["Sample type"] == f.NOT_RECORDED


def test_qc_table_has_outcomes():
    # based on json found
    # TODO: update
    table = f.format_qc(pd.DataFrame([QC_ROW])).table.set_index("Metric")
    assert table.loc["Total reads", "QC outcome"] == "Fail"
    assert table.loc["Host (%)", "QC outcome"] == "Pass"
    assert table.loc["Spike-in (%)", "QC outcome"] == f.NOT_RECORDED


def test_hcid_flagged_uses_counts_names():
    # define counts for a positive test, made up of two files, a csv and json
    # 1. hcid.counts.csv: every HCID taxon it screened for, with its ID and name.
    #    pandas reads the ID as a number (33278).
    counts = pd.DataFrame({"taxon_id": [33278], "name": ["AI-A infection H7N9"]})
    section = f.format_hcid(counts, [{"taxid": "33278"}])
    # Outcome 1: flagged. There is a warning, so the section is red and names the taxon.
    assert section.status == f.STATUS_FLAGGED
    assert section.table.iloc[0]["Name"] == "AI-A infection H7N9"
    # Outcome 2: not flagged if no match - green light
    assert f.format_hcid(counts, []).status == f.STATUS_OK
    # Outcome 3: missing if counts is None
    assert f.format_hcid(None, []).status == f.STATUS_MISSING


def test_sylph_lineage_split_fills_missing_ranks():
    # testing missing ranks get filled
    lineage = pd.Series(["d__Bacteria;p__Bacillota;s__Bacillus subtilis"])
    row = f.split_sylph_lineage(lineage).iloc[0]  # take the first row
    assert row["Phylum"] == "Bacillota"
    assert row["Species"] == "Bacillus subtilis"
    assert row["Class"] == "Unclassified class"  # ensure missing filled


def test_to_html():
    # make a flagged section with a message
    section = f.FormattedSection(status=f.STATUS_FLAGGED, message="Sample flagged")

    # turn it into HTML
    html = section.to_html()

    # the badge and the message both appear in the page
    assert "Flagged" in html
    assert "Sample flagged" in html


def test_full_report_with_only_some_files(tmp_path):
    # testing the fake json we made earlier
    pd.Series(QC_ROW).to_json(tmp_path / "C-1_qc_results.json")
    (tmp_path / "C-1_sylph_processed.csv").write_text("\n")  # ClasPar writes a lone newline for no results
    # use input loader func to retrieve data with only QC in
    inputs = load_sample_inputs(tmp_path, "C-1")
    # make sure no false positives
    assert inputs["kraken_genera"] is None
    assert inputs["sylph"].empty

    page = make_html(load_config(), "C-1", build_sections(inputs), inputs)
    assert "C-1" in page
    assert "Total reads" in page
    # make sure flags be flagging
    assert "Sylph did not detect any bacteria or archaea." in page
    assert "Kraken genus results not available" in page


def test_qc_flagged_when_a_metric_fails():
    # test red flag for failing metric
    assert f.format_qc(pd.DataFrame([QC_ROW])).status == f.STATUS_FLAGGED
    assert f.format_qc(pd.DataFrame([{**QC_ROW, "total_reads_qc": "Pass"}])).status == f.STATUS_OK


def test_viral_aligner():
    """
    Test viral aligner formatting. Test passing means high confidence is sorted first.
    """
    # check high confidence sorting
    data = pd.DataFrame(
        {
            "human_readable": ["Low but top score", "High"],
            "accession_description": ["a", "b"],
            "taxon_rank": ["species"] * 2,
            "total_score": [9, 1],
            "coverage_1x": [50, 10],
            "mapped_reads": [100, 10],
            "confidence": ["low", "high"],
            "profile": ["Unknown"] * 2,
        }
    )
    section = f.format_viral_aligner(data)
    assert list(section.table["Species"]) == ["High", "Low but top score"]
    assert "2 viruses, 1 high confidence" in section.message
