import json

import pytest

from modules import formatters
from modules.make_html import (
    TEMPLATE_DIR,
    TEMPLATE_NAME,
    build_sections,
    check_config,
    load_config,
    make_html,
    make_sample_report,
    render_sections,
)

# Every input missing, as load_sample_inputs returns for an empty folder.
NO_INPUTS = {
    "metadata": None,
    "qc": None,
    "hcid_counts": None,
    "hcid_warnings": [],
    "kraken_genera": None,
    "kraken_species": None,
    "sylph": None,
    "viral_aligner": None,
}


def test_packaged_template_and_config_exist():
    # These are installed with the code; the container cannot render without them.
    assert (TEMPLATE_DIR / TEMPLATE_NAME).is_file()
    assert (TEMPLATE_DIR / "layout.html").is_file()
    assert load_config()["sections"]


def test_config_matches_the_formatters():
    # guards the shipped report_config.json against typos in section keys or chart names
    config = load_config()
    check_config(config, build_sections(NO_INPUTS).keys())  # raises if a key or chart is unknown


def test_check_config_rejects_unknown_section_and_chart():
    keys = build_sections(NO_INPUTS).keys()
    # a section key the formatters don't know about
    with pytest.raises(ValueError, match="no formatter"):
        check_config({"sections": [{"key": "fungi", "title": "t", "description": "d"}]}, keys)
    # a valid section key but a chart name that isn't in CHARTS
    with pytest.raises(ValueError, match="not defined"):
        check_config({"sections": [{"key": "sylph", "title": "t", "description": "d", "chart": "pie"}]}, keys)


def test_build_sections_marks_every_missing_input():
    sections = build_sections(NO_INPUTS)
    # with no input files at all, every section should say "missing" rather than "no results"
    assert all(s.status == formatters.STATUS_MISSING for s in sections.values())


def test_render_sections_follows_config_order():
    config = load_config()
    rendered = render_sections(config, build_sections(NO_INPUTS), NO_INPUTS)
    # sections are numbered from 1 and keep the order the config lists them in
    assert [r["number"] for r in rendered] == list(range(1, len(config["sections"]) + 1))
    assert [r["title"] for r in rendered] == [entry["title"] for entry in config["sections"]]
    assert all(r["chart_html"] == "" for r in rendered)  # no data, so no charts


def test_make_html_shows_sample_id_and_every_title():
    config = load_config()
    page = make_html(config, "C-1", build_sections(NO_INPUTS), NO_INPUTS)
    assert "C-1" in page
    # even with no data, every configured section still gets a heading in the report
    for entry in config["sections"]:
        assert entry["title"] in page


def test_make_sample_report_writes_file_for_empty_folder(tmp_path):
    output = tmp_path / "report.html"
    # an empty folder has no inputs, but a report should still be written and the path returned
    assert make_sample_report(tmp_path, "C-1", output) == output
    assert "C-1" in output.read_text(encoding="utf-8")


def test_make_sample_report_uses_a_custom_config(tmp_path):
    config = load_config()
    config["report_title"] = "Custom title"
    config["sections"] = config["sections"][:1]  # keep only the first section
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")

    page = make_sample_report(tmp_path, "C-1", tmp_path / "report.html", config_path).read_text(encoding="utf-8")
    assert "Custom title" in page
    # the dropped sections must not appear
    assert "Section 2" not in page
