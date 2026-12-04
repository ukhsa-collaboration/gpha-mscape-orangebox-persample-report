# per-sample HTML report generator

This repository is a series of functions to generate an HTML report for each mSCAPE processed metagenomics sample. 
This will include QC metrics, run metadata (tool versions ect.), bacterial content, boolean inicating presence of HCIDs and their identities, viral content and possibly fungal content. 

---------------------
# mscape per sample report

This is an HTML generation project, taking individual sample outputs from the mSCAPE pipelines, formatting them and outputting them into a summary HTML that clinicians can read. It includes the following sections:
- Sample metadata summary:

    - Climb-id
    - Site
    - Published date
    - Collection date
    - Sample source
    - Sample type

- Sample QC metrics:

    - Total reads
    - Percentage spike in
    - Percentage host
    - Percentage unclassified
    - Percentage genus
- HCID status:

    - Statement of 'sample flagged as HCID or sample did not flag anything. 
    This will also output the flagged organisms. 

- Classifier outputs:

    - Kraken:
        - Kraken results; normalized to number of reads. 
        - Kraken sunbursts showing genus level and species level resolution of relative bacterial abundance. Done by % of reads. 
    - Sylph
        - Sylph results for bacterial classification normalised to the bacterial read fraction. This is sorted by effective coverage and taxonomic abundance (%)
        - Sylph results displayed in the form of a sunburst plot using taxanomic abundance as the plotting score. 
    - Viral aligner
        - Viral aligner results, top ten hits. This is sorted by total score, coverage and mapped reads. 



## Installation

Add installation instructions here. Ideally include commands to make
the process as easy as possible for users.

Clone repo and create environment:

`git clone git@github.com:ukhsa-collaboration/project-name.git`

`conda env create -n project-name `

`conda activate project-name`

Installation for users: 

`cd project-name`

`pip install .`

Installation for developers (installs code in editable mode): 

`cd project-name`

`pip install --editable '.[dev]'`

## Usage

Include command line arguments (e.g. the output displayed when using -h)
for reference. Example commands can also be helpful.

```
python src/modules/main.py --input <path> --output <path for HTML to write> --sample-id <CLIMB-ID for sample> \
    --config <path to config> --metadata <path to metadata json> --log-file <path>
```

## Inputs 

You may wish to use a table to list out the args:

| Argument | Required | Description |
| -------- | ------- | ------- |
| --input, -i | Yes | Input for command line use  |
| --output, -o | Yes | Output for command line use  |

## Outputs 

The output of the main script will be an HTML file summarising all information, within there will be plotly visualisations. there will also be a log file describing the run outputs and debugs. 