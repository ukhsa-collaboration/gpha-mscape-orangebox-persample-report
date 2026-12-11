# GPHA orangebox claspar report handover document

## Introduction

This codebase, as described by the README.md, creates an output HTML summary report for a metagenomics sample analysed by the Orange Box ClasPar module.

It has the following sections:

- Metadata
- QC results
- Kraken results (genera and species), with Plotly sunburst charts
- Sylph results, with a Plotly sunburst chart (buttons switch between all results and high confidence only)
- Viral aligner results

Running the tests (`python -m pytest tests`) checks the pipeline. This handover doc is so the report can be handed to a GPHA bioinformatician and new sections added as needed.

## Running the report

Install the package (`pip install .`, or `pip install --editable '.[dev]'` for development), then:

```
per_sample_report --input <folder> --sample-id <C-ID> --output <report.html>
```

The templates (`src/modules/templates/`) and the report config (`src/modules/report_config.json`) are installed with
the code, so the command works from any folder, including inside the container. Pass `--config <file>` to use a
different config.

## Pipeline

How the pipeline works:

- `src/modules/main.py` is the command line entry point (`per_sample_report`). It takes a CLIMB-ID (`C-*`) and the folder holding that sample's output files, sets up logging and calls `make_html.make_sample_report`.
- `input_loaders.py` loads those files, parsing the CSV and JSON formats.
- `formatters.py` makes the data useful. It turns the raw tables into `FormattedSection` objects for the HTML tables, and into the tables the charts need.
- `charts.py` makes the Plotly sunburst charts.
- `make_html.py` builds the sections and renders the page. The config (`src/modules/report_config.json`) sets each section's title, description, chart and order. The next section explains how to add your own data to this pipeline and output it to the HTML.

## Adding a new section

A section needs three things: a formatter, a line in `build_sections`, and an entry in the config.

1. **Write a formatter in `formatters.py`.** It takes your loaded data and returns a `FormattedSection`, which is what the HTML uses. Handle the missing and empty cases (use the existing `empty_section` helper), as the other formatters do.
2. **Register it in `build_sections` in `make_html.py`.** Add a line that calls your formatter on the matching input. The key you choose is the name used everywhere else.
3. **Add it to the config.** In `report_config.json`, add an entry to `sections` with the same `key`, plus a `title`, a `description`, and optionally `datatable` (true or false) and `chart`. The report shows sections in the order they are listed here.
4. **Add it to `SECTION_LAYOUT` in `make_html.py`.** This holds the same title and description for the `make_sample_report` path, which doesn't read the config. Keep it in step with the config.

If your section needs a new input file, also add it to `load_sample_inputs` in `input_loaders.py`.

To add a chart, write the plot function in `charts.py`, then add it to the `CHARTS` dict in `main.py`. The `chart` value in the config **must** match the name you give it there.
