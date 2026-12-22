# per-sample HTML report generator

This generates an HTML report for each mSCAPE processed metagenomics sample. It summarises the outputs of the Orange Box Pipeline and the Scylla HCID check and will be used to present metagenomics data to clinicians familiar with metagenomic data.

This report will include QC metrics, run metadata, hcid status, bacterial content, viral content from the viral aligner.

---------------------
# mscape per sample report sections

The full report includes the following sections:
- **Sample metadata summary**:

    - Climb-id
    - Site
    - Published date
    - Collection date
    - Sample source
    - Sample type
    - Blank fields will be shown as "not recorded"

- **Sample QC metrics**:

    - Total reads
    - Percentage spike in
    - Percentage host
    - Percentage unclassified
    - Percentage genus

- **HCID status**:

    - Statement of 'sample flagged as HCID or sample did not flag anything.
    This will also output the flagged organisms. The output is derived from Scylla's automated HCID check.

### Classifier outputs:

- **Kraken**:
    - The Kraken results are split into two levels: **genus and species**.
    - Genera: every genus, highest share of reads first, in a paged table. Species: high confidence first, then by share of reads.
    - Kraken sunbursts showing genus level and species level resolution of relative bacterial abundance. Done by % of reads.
- **Sylph**
    - Sylph results for bacterial classification normalised to the bacterial read fraction. This is sorted by effective coverage and taxonomic abundance (%)
    - Sylph results displayed in the form of a sunburst plot using taxanomic abundance as the plotting score.
- **Viral aligner**
    - Viral aligner results: every virus, high confidence first, then by total score, coverage (1x) and mapped reads.

### Status badges

Each section has a status badge (implemented by the FormattedSection class).

| Badge | Meaning |
| Results available | The analysis ran and the section shows its results |
| Flagged | Sample needs attention: an HCID flag or a failed QC metric |
| No results | Analysis ran, but nothing was found |
| Not available | The output was not found |

No results and not available are separate flags as one indicates no result found in run and the other an unsucessful run.

## Installation

### In the orange box

Nextflow should run the program via its Docker image. Publishing a new github release (v 0.1.0 or above) should publish and push the image to

```
ghcr.io/ukhsa-collaboration/gpha-mscape-orangebox-persample-report:<version>
```

'<version>' is the release tag without the v; 1.0 in the example. The nextflow will pull the image by that tag.

### To run the report yourself

Requires Python 3.14 or newer. Install straight from GitHub, with no need to clone:

```bash
pip install git+https://github.com/ukhsa-collaboration/gpha-mscape-orangebox-persample-report.git
per_sample_report --help
```
pip will install in a default location, commonly `~/.local/bin`. If the command cannot be found, add to path:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

### If you are a dev

git clone https://github.com/ukhsa-collaboration/gpha-mscape-orangebox-persample-report.git
cd gpha-mscape-orangebox-persample-report
conda create -n persample-report python=3.14
conda activate persample-report
pip install --editable '.[dev]'
pre-commit install
pytest

`--editable` means code changes take effect without reinstalling; reinstall only after changing
`pyproject.toml`. `pre-commit install` runs ruff and the CLIMB ID check on every commit.

### If you are a user

git clone https://github.com/ukhsa-collaboration/gpha-mscape-orangebox-persample-report.git
cd gpha-mscape-orangebox-persample-report
conda create -n persample-report python=3.14
conda activate persample-report
pip install .
pytest tests/


## Usage

```bash
per_sample_report --input <sample output folder> --sample-id <CLIMB ID> --output <report.html> --config <path to config> --metadata <path to metadata json> --log-file <path to log file>
```

For example, with the test data in this repository:

```bash
per_sample_report -i tests/data -s C-TEST -o C-TEST_report.html
```

| Argument | Required | Description |
| -------- | -------- | ----------- |
| `--input`, `-i` | Yes | Folder holding the sample's output files (see Inputs). |
| `--sample-id`, `-s` | Yes | The sample's CLIMB ID. Input file names start with it. |
| `--output`, `-o` | Yes | The HTML file to write. |
| `--config`, `-c` | No | A report config JSON. Default: the `report_config.json` installed with the code. |
| `--metadata`, `-m` | No | The sample metadata JSON. Default: `<input>/<sample-id>_metadata.json`. |
| `--log-file`, `-l` | No | The log file. Default: the output path with a `.log` suffix. |
| `--verbose`, `-v` | No | Also write DEBUG messages to the log file. |

The command exits with **0** when the report is written and **1** if it fails (or **2** if an argument is missing or wrong). In the Orange Box, Nextflow uses this exit code to mark the task as succeeded or failed.

## Inputs

All files are read from the `--input` folder and named with the sample's CLIMB ID (`<id>`):

| File | Produced by | Used for |
| ---- | ----------- | -------- |
| `<id>_metadata.json` | Orange Box samplesheet (the sample's Onyx record) | Sample metadata |
| `<id>_qc_results.json` | Orange Box sample QC | QC metrics |
| `hcid/hcid.counts.csv` | Scylla HCID check (every screened sample) | HCID screening |
| `hcid/<taxid>.warning.json` | Scylla HCID check (one per flagged taxon) | HCID screening |
| `<id>_kraken_processed_genera.csv` | ClasPar | Kraken: genera |
| `<id>_kraken_processed_species.csv` | ClasPar | Kraken: species |
| `<id>_sylph_processed.csv` | ClasPar | Sylph |
| `<id>_viral_aligner_processed.csv` | ClasPar | Viral aligner |

#### Clarification as to hcid output placement is still needed.

## Outputs

- **The HTML report** (`--output`): a single file with the sections above, searchable and sortable tables
  for the larger sections, and interactive Plotly sunburst charts. It loads Plotly, Bootstrap, DataTables and the logos from the internet, so it needs internet access to display fully.

  Presently the output does not include plotly_js to greatly decrease the size of the outputs. However the HTML will therefore need internet to operate. edit this in 'sample_report.html'

- **The log file** (`--log-file`): what was loaded, what was missing and, if the report failed, the full
  error. Each run is appended, so earlier runs are kept. Warnings and errors are also printed to the terminal.
