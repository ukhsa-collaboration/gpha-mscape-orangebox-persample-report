from modules import formatters
from modules.make_html import SECTION_LAYOUT, build_sections, make_html, make_sample_report, render_sections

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

def test_build_sections_has_every_section_in_report_order():
    sections = build_sections(NO_INPUTS)
    assert list(sections) == list(SECTION_LAYOUT)
    assert all(s.status == formatters.STATUS_MISSING for s in sections.values())


def test_render_sections_numbers_and_titles():
    rendered = render_sections(build_sections(NO_INPUTS))
    assert [r["number"] for r in rendered] == list(range(1, len(SECTION_LAYOUT) + 1))
    assert [r["title"] for r in rendered] == [title for title, _, _ in SECTION_LAYOUT.values()]


def test_make_html_shows_sample_id_and_every_title():
    page = make_html("C-1", build_sections(NO_INPUTS))
    assert "C-1" in page
    for title, _, _ in SECTION_LAYOUT.values():
        assert title in page


def test_make_sample_report_writes_file_for_empty_folder(tmp_path):
    output = tmp_path / "report.html"
    assert make_sample_report(tmp_path, "C-1", output) == output
    assert "C-1" in output.read_text(encoding="utf-8")