"""
Turn each loaded input from input_loaders into a FormattedSection: a status, a message and a table, ready to render in the report.

One format_* function per report section. Formatters only select, sort and rename columns for display; the
filtering and confidence calls are made upstream by ClasPar and Scylla.
"""

import html
import logging

import pandas as pd

logger = logging.getLogger(__name__)

STATUS_OK = "ok"
STATUS_FLAGGED = "flagged"  # hcid relevant for hcids found in json
STATUS_NO_RESULTS = "no_results"  # the analysis ran but found nothing
STATUS_MISSING = "missing"  # the analysis output was not found, result unknown

NOT_RECORDED = "Not recorded"

# add in the metadata fields
METADATA_FIELDS = {
    "climb_id": "CLIMB ID",
    "site": "Site",
    "published_date": "Published date",
    "collection_date": "Collection date",
    "sample_source": "Sample source",
    "sample_type": "Sample type",
}
METADATA_DATE_FIELDS = {"published_date", "collection_date"}

HCID_COUNTS_COLUMNS = {"name", "taxon_id"}

SYLPH_COLUMNS = {
    "species_human_readable": "Species",
    "effective_coverage": "Effective coverage (x)",
    "adjusted_ani": "Adjusted ANI (%)",
    "taxonomic_abundance": "Taxonomic abundance (%)",
    "sylph_confidence": "ClasPar confidence",
    "profile": "Clinical profile",
}

SYLPH_TAXONOMY_COLUMNS = {
    "gtdb_taxon_string": "Taxonomy",
    "taxonomic_abundance": "Taxonomic abundance (%)",
    "sylph_confidence": "Confidence",
}

KRAKEN_COLUMNS = {
    "taxon_id": "Taxon ID",
    "human_readable": "Species",
    "rank": "Rank",
    "percentage": "Reads (%)",
    "count_descendants": "Reads",
    "kraken_confidence": "Confidence",
    "profile": "Clinical profile",
}

KRAKEN_GENERA_COLUMNS = {
    "taxon_id": "Taxon ID",
    "human_readable": "Genus",
    "parent_human_readable": "Family",
    "percentage": "Reads (%)",
    "count_descendants": "Reads",
    "rank": "Rank",
}

VIRAL_ALIGNER_COLUMNS = {
    "human_readable": "Species",
    "accession_description": "Virus description",
    "taxon_rank": "Match level",
    "total_score": "Total score",
    "coverage_1x": "Coverage (1x)",
    "mapped_reads": "Mapped reads",
    "confidence": "ClasPar confidence",
    "profile": "Clinical profile",
}

QC_COLUMNS = {
    "total_reads": "Total reads",
    "percentage_spike_in": "Spike-in (%)",
    "percentage_host": "Host (%)",
    "percentage_unclassified": "Unclassified (%)",
    "percentage_genus": "Classified to genus (%)",
}

STATUS_BADGES = {
    STATUS_OK: ("success", "Results available"),
    STATUS_FLAGGED: ("danger", "Flagged"),
    STATUS_NO_RESULTS: ("info", "No results"),
    STATUS_MISSING: ("secondary", "Not available"),
}


class FormattedSection:
    """
    FormattedSection is a class aimed at providing a consistent way to show status, tables and messages in the report.
    Each of the fomatter functions will return an instance of this object and in trun it will be rendered in the report.

    Each formatted section returns the same shape, so sections are all rendered the same way.
    The attributes of each are as follows: status, table and message.

    status (str): one of four values:
        STATUS_OK, STATUS_FLAGGED, STATUS_NO_RESULTS, STATUS_MISSING
        STATUS_OK: results available
        STATUS_FLAGGED: flagged for either a failed QC or a positive hcid result
        STATUS_NO_RESULTS: no results found - where the file is present, but empty for a lack of results from Claspar
        STATUS_MISSING: file not found - where the result is missing entirely

    table (pd.DataFrame): the data to display
    message (str): any extra info to show, e.g. warnings or notes
    """

    def __init__(self, status: str, table: pd.DataFrame | None = None, message: str = ""):
        self.status = status
        if table is None:
            table = pd.DataFrame()  # a new empty table for each section
        self.table = table
        self.message = message

    def to_html(self, datatable: bool = True) -> str:
        """
        Render the section as an HTML fragment: a status badge, the message and the table (if any).

        Args:
            datatable (bool): give the table the "datatable" class so the page's DataTables script
                makes it searchable, sortable and paginated. Use False for short tables.

        Returns:
            str: the HTML fragment, ready to be dropped into the report layout unescaped.
        """
        # look up the status badges from STATUS_BADGES dictionary
        colour, label = STATUS_BADGES[self.status]
        # unpack and assign colour and label
        parts = [f'<span class="badge bg-{colour}">{label}</span>']
        # if a section has a message, append it and add a <p> tag either side.
        if self.message:
            parts.append(f"<p>{html.escape(self.message)}</p>")
            # if the table has any rows, render it
        if not self.table.empty:
            classes = "table table-striped" + (" datatable" if datatable else "")
            # to_html escapes cell contents by default, classes applies the class string
            parts.append(self.table.to_html(index=False, classes=classes, border=0, na_rep="", justify="left"))
        return "\n".join(parts)


def empty_section(
    data: pd.DataFrame | None, name: str, missing_message: str, no_results_message: str
) -> FormattedSection | None:
    """
    Return the section to show when there is nothing to tabulate, or None if there is data.
    None (file not found) is a missing result; an empty table (file found, no rows) is no results.
    """
    if data is None:
        logger.warning("%s: output not found", name)
        # I know I probably should have used a class method for these repetitive lines.
        return FormattedSection(status=STATUS_MISSING, message=missing_message)
    if data.empty:
        logger.info("%s: output is empty", name)
        return FormattedSection(status=STATUS_NO_RESULTS, message=no_results_message)
    return None


def check_columns(data: pd.DataFrame, required, name: str) -> None:
    """Raise if any of the required columns are missing from the data.
    Columns are largely defined above.

    Args:
        data: the DataFrame to check
        required: list of required columns
        name: section name
    Raises:
        ValueError: if any required columns are missing
    """

    missing_columns = set(required) - set(data.columns)
    if missing_columns:
        raise ValueError(f"{name}: expected columns are missing: {sorted(missing_columns)}")
        logger.error("Missing columns in %s", name)


def get_single_row(data: pd.DataFrame | None, section: str) -> pd.Series | None:
    """
    Return the only row of a per-sample DataFrame, None if there is no data, or raise if there are several lines.
    Enforces the assumption that each section of the report is per-sample, so there should be only one row of data.

    Args:
        data: the DataFrame to check
        section: name of the section for error messages

    Returns:
        the single row or None
    """
    if data is None or data.empty:
        return None
    if len(data) != 1:
        raise ValueError(f"{section}: expected data for one sample, got {len(data)} rows")
        logger.error("Multiple rows in %s", section)
    return data.iloc[0]


def is_blank(value) -> bool:
    """Fancy pants blank check"""
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip() == ""
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):  # lists and other containers
        return False


def format_date(value) -> str:
    """Format a date as DD/MM/YYYY. Raises ValueError if it cannot be parsed."""
    return pd.to_datetime(value, errors="raise").strftime("%d/%m/%Y")


# TODO: plug in hcid results on synthscape - currently not available through claspar runs.
# TODO: Plan nextflow module to pull hcid results.

# note on hcid, I found this in devscape in a folder called hcid output, I have assumed that is what it looks like.
# It is also assuming the hcid results, per sample are output as three files.


def format_hcid(counts: pd.DataFrame | None, warnings: list[dict]) -> FormattedSection:
    """
    Format the HCID screening result for HTML output.

    1. If any warning.json present -> flagged, list taxa and report.
    2. Else hcid.counts.csv found -> screened and not flagged
    3. Else (nothing found) - Error or HCID check not run, result not available.

    Args:
        counts: the hcid.counts.csv table, or none if not found
        warnings: the contents of each warning json

    Returns:
        FormattedSection with HCID info
    """
    # columns are defined above and are expected to be present, otherwise something is wrong
    if counts is not None and not counts.empty:
        missing_columns = HCID_COUNTS_COLUMNS - set(counts.columns)
        if missing_columns:
            raise ValueError(f"Missing expected columns in hcid.counts.csv: {missing_columns}")

    # 1. Flaggeed
    if warnings:
        return format_hcid_flagged(counts, warnings)

    # 2. Screened and not flagged - phew
    if counts is not None and not counts.empty:
        logger.info("HCID check completed: sample screened and not flagged.")
        return format_hcid_screened(counts)

    # 3. Not run or an error raised
    logger.warning("HCID check not run or no results available.")
    return FormattedSection(status=STATUS_MISSING, message="HCID screening result not available for this sample.")


def format_hcid_flagged(counts: pd.DataFrame | None, warnings: list[dict]) -> FormattedSection:
    """
    Build the flagged message and table for the HCID section.
    Look up taxon counts in the counts table if available, otherwise just report the taxon_id.

    Scylla's check_hcid.py writes the taxon ID to the warning JSON under "taxid", as text, while pandas reads
    the counts CSV's "taxon_id" column as numbers, so both are compared as text.

    Args:
        counts: the hcid.counts.csv table, or None
        warnings: list of warning JSONs

    Returns:
        FormattedSection with flagged info
    """
    names = {}  # taxon_id -> HCID name; such as 33278 = AI-A infection H7N9.

    # find taxon and name for each warning and add to the table.
    if counts is not None and not counts.empty:
        names = dict(zip(counts["taxon_id"].astype(str), counts["name"], strict=True))
    else:
        logger.error("HCID counts table not available, will report taxon_id only for flagged taxa.")

    rows = []
    for warning in warnings:
        if "taxid" not in warning:
            raise ValueError(f"Warning JSON missing 'taxid': {warning}")
        taxon_id = str(warning["taxid"])
        name = names.get(taxon_id)

        if name is None:
            # register a positive result, we can't find the parsewd info
            logger.error(f"HCID counts table does not contain taxon_id {taxon_id} from warning JSON.")
            name = f"Unknown taxon_id {taxon_id}"
        rows.append({"Taxon ID": taxon_id, "Name": name})

    table = pd.DataFrame(rows)
    message = f"HCID check completed: sample flagged for {len(warnings)} taxon(s)."
    return FormattedSection(status=STATUS_FLAGGED, table=table, message=message)


def format_hcid_screened(counts: pd.DataFrame) -> FormattedSection:
    """Build the section for a sample that was screened for HCIDs and not flagged.

    Args:
        counts: the hcid.counts.csv table
    Returns:
        FormattedSection with HCID info and on OK status indicating not flagged.
    """
    table = counts.rename(columns={"taxon_id": "Taxon ID", "name": "Name"})
    return FormattedSection(
        status=STATUS_OK,
        table=table,
        message="HCID check completed: sample screened and not flagged.",
    )


# TODO: make a script to gather metadata from sample sheet and make it into expected json.
# TODO: add script to claspar nf module.


def format_metadata(data: pd.DataFrame) -> FormattedSection:
    """
    Function to format the metadata of the run. Included are the following fields:
    •	Climb-id
    •	Site
    •	Published date
    •	Collection date
    •	Sample source
    •	Sample type


    Args:
        data (pd.DataFrame): dataframe containing the flattened json metadata.

    Returns:
        formatted section containing all of the sample metadata.
    """
    if data is not None and not data.empty:
        row = get_single_row(data, "metadata")
    else:
        logger.warning("metadata is not present in the sample output")
        # we can see the clever formatted section here.
        return FormattedSection(status=STATUS_MISSING, message="Sample metadata not found for this sample")

    rows = []
    # retrieve the metadata fields
    for field_name, label in METADATA_FIELDS.items():
        value = row.get(field_name)
        if is_blank(value):
            # record blank in logger
            logger.info(f"Metadata field {field_name} is missing or blank.")
            display = NOT_RECORDED
        elif field_name in METADATA_DATE_FIELDS:
            display = format_date(value)
        else:
            display = str(value)
        rows.append({"Field": label, "Value": display})

    return FormattedSection(status=STATUS_OK, table=pd.DataFrame(rows, columns=["Field", "Value"]))


def format_kraken_genera(data: pd.DataFrame | None) -> FormattedSection:
    """
    Format the Kraken genera output for HTML output: every genus, highest percentage of reads first
    (the table shows 10 per page, so the first page is the top 10).

    Args:
        data (pd.DataFrame | None): the ClasPar Kraken genera table, or None if the file was not found.

    Returns:
        FormattedSection with genus info from the kraken genera file.
    """
    nothing = empty_section(
        data,
        "Kraken genera",
        missing_message="Kraken genus results not available for this sample.",
        no_results_message="Kraken did not classify any reads to genus level.",
    )
    if nothing is not None:
        return nothing

    check_columns(data, KRAKEN_GENERA_COLUMNS, "Kraken genera")

    # where rank is genus copy to genera, or return a formatted section if empty.
    genera = data.loc[data["rank"] == "G"].copy()
    if genera.empty:
        return FormattedSection(status=STATUS_NO_RESULTS, message="Kraken did not classify any reads to genus level.")

    # raise over coerce: a bad percentage should stop the run, not quietly drop out of the ranking.
    genera["percentage"] = pd.to_numeric(genera["percentage"], errors="raise")
    genera = genera.sort_values(by="percentage", ascending=False)

    display_columns = KRAKEN_GENERA_COLUMNS.copy()
    del display_columns["rank"]

    table = genera[list(display_columns)].rename(columns=display_columns)
    table = table.reset_index(drop=True)

    message = f"Kraken genus results available for {len(genera)} genera, highest share of reads first."
    return FormattedSection(status=STATUS_OK, table=table, message=message)


def format_kraken_species(data: pd.DataFrame | None) -> FormattedSection:
    """
    Format the Kraken species output for HTML output. Every species is kept, ordered by confidence
    (high first) and then by percentage of reads, so the first page of the table holds the most confident species.

    Args:
        data (pd.DataFrame | None): the ClasPar Kraken species table, or None if the file was not found.

    Returns:
        FormattedSection with species info. Similar kraken file as genus dumped by ClasPar.
    """
    nothing = empty_section(
        data,
        "Kraken species",
        missing_message="Kraken species results not available for this sample.",
        no_results_message="Kraken did not classify any reads to species level.",
    )
    if nothing is not None:
        return nothing

    check_columns(data, KRAKEN_COLUMNS, "Kraken species")

    species = data.loc[data["rank"] == "S"].copy()
    if species.empty:
        return FormattedSection(status=STATUS_NO_RESULTS, message="Kraken did not classify any reads to species level.")

    # raise over coerce: a bad percentage should stop the run, not quietly drop out of the ranking.
    species["percentage"] = pd.to_numeric(species["percentage"], errors="raise")
    # ClasPar confidence is "high" or "low": put high confidence species first, then the largest share of reads.
    # TODO: check real samples to see if high confidence species take up insignificant read share. Maybe discuss with Rachael if they need to be dropped.
    species["is_high"] = species["kraken_confidence"] == "high"
    species = species.sort_values(["is_high", "percentage"], ascending=False)
    n_high = int(species["is_high"].sum())

    display_columns = KRAKEN_COLUMNS.copy()
    del display_columns["rank"]  # delete rank col for display

    # take the real names (not new display ones)
    table = species[list(display_columns)]
    # rename for display
    table = table.rename(columns=display_columns).reset_index(drop=True)

    message = f"Kraken species results available for {len(species)} species, {n_high} high confidence."
    return FormattedSection(status=STATUS_OK, table=table, message=message)


def format_sylph_results(data: pd.DataFrame | None) -> FormattedSection:
    """
    Format the Sylph output for HTML output, strongest matches first.

    Args:
        data (pd.DataFrame | None): the ClasPar Sylph table, or None if the file was not found.

    Returns:
        FormattedSection with Sylph info, status and message.
    """
    nothing = empty_section(
        data,
        "Sylph",
        missing_message="Sylph results not available for this sample.",
        no_results_message="Sylph did not detect any bacteria or archaea.",
    )
    if nothing is not None:
        return nothing

    check_columns(data, SYLPH_COLUMNS, "Sylph")

    sylph_table = data.copy()
    # Strain level matches can lack a species name, fall back to the name of the match itself
    if "human_readable" in sylph_table.columns:
        sylph_table["species_human_readable"] = sylph_table["species_human_readable"].fillna(
            sylph_table["human_readable"]
        )

    sylph_table = sylph_table.sort_values(["effective_coverage", "adjusted_ani"], ascending=False)

    # TODO: check with Rachael if showing every confidence level is ok, or if only high confidence should be returned.
    # TODO: make sylph button to display high confidence only on plotly display
    confidence = sylph_table["sylph_confidence"].astype(str).str.strip().str.lower()
    n_high = int((confidence == "high").sum())
    logger.info("Sylph results: %d high confidence species found.", n_high)

    sylph_table = sylph_table[list(SYLPH_COLUMNS)].rename(columns=SYLPH_COLUMNS).round(2).reset_index(drop=True)

    message = f"Sylph results available for {len(sylph_table)} species, {n_high} high confidence species found."
    return FormattedSection(status=STATUS_OK, table=sylph_table, message=message)


SYLPH_TAXON = {"d": "Domain", "p": "Phylum", "c": "Class", "o": "Order", "f": "Family", "g": "Genus", "s": "Species"}
RANK_COLUMNS = list(SYLPH_TAXON.values())


def split_sylph_lineage(lineages: pd.Series) -> pd.DataFrame:
    """
    Split the gtdb_taxon_string column from the Sylph output into one column per rank, e.g.
    d__Bacteria;p__Bacillota;c__Clostridia;o__Oscillospirales;f__Ruminococcaceae;g__Faecalibacterium;s__Faecalibacterium taiwanense
    gives Domain = Bacteria, Phylum = Bacillota ... Species = Faecalibacterium taiwanense.
    Ranks missing from a lineage are filled with "Unclassified <rank>".

    Args:
        lineages (pd.Series): the gtdb_taxon_string column.

    Returns:
        pd.DataFrame: one row per lineage, one column per rank.
    """
    if lineages.isna().any() or (lineages.astype(str).str.strip() == "").any():
        logger.warning("na values in sylph taxonomy strings.")
        raise ValueError("Some sylph rows lack a taxonomy string")

    rows = []
    for lineage in lineages:
        # essentially if the lineage is missing a bit then amke sure something is in there so the plotly doesn't break.
        row = {rank: f"Unclassified {rank.lower()}" for rank in RANK_COLUMNS}
        for part in lineage.split(";"):
            prefix, _, name = part.partition("__")
            if prefix in SYLPH_TAXON:
                row[SYLPH_TAXON[prefix]] = name.strip()
        rows.append(row)
    return pd.DataFrame(rows, columns=RANK_COLUMNS)


def summarize_sylph_taxonomy(data: pd.DataFrame | None) -> FormattedSection:
    """
    Split the Sylph lineages into one column per rank, ready for plotly sunbursts.

    Returns one row per genome (not counts): Domain ... Species and taxonomic abundance.
    Plotly adds the rows up, by abundance (values="Taxonomic abundance (%)") or by count (no values).

    Args:
        data (pd.DataFrame | None): the ClasPar Sylph table, or None if the file was not found.

    Returns:
        FormattedSection: the per-genome table, or a missing / no results message.
    """
    nothing = empty_section(
        data,
        "Sylph taxonomy",
        missing_message="Sylph results not available for this sample.",
        no_results_message="Sylph did not detect any bacteria or archaea.",
    )
    if nothing is not None:
        return nothing

    check_columns(data, SYLPH_TAXONOMY_COLUMNS, "Sylph taxonomy")

    # Number the rows 0, 1, 2 ... so they match the rows split_sylph_lineage returns.
    data = data.reset_index(drop=True)

    sylph_taxonomy = split_sylph_lineage(data["gtdb_taxon_string"])
    # raise over coerce: a bad abundance should stop the run, not quietly drop out of the sunburst.
    sylph_taxonomy["Taxonomic abundance (%)"] = pd.to_numeric(data["taxonomic_abundance"], errors="raise")
    # keeping confidence as a string making sure it's allo consistent
    sylph_taxonomy["Confidence"] = data["sylph_confidence"].astype(str).str.strip().str.lower()

    logger.info("sylph taxonomy: %d genomes in %d phyla", len(sylph_taxonomy), sylph_taxonomy["Phylum"].nunique())
    return FormattedSection(status=STATUS_OK, table=sylph_taxonomy)


def format_viral_aligner(data: pd.DataFrame | None) -> FormattedSection:
    """
    Format the viral aligner output for HTML output: the top viruses by score.

    Args:
        data (pd.DataFrame | None): the ClasPar viral aligner table, or None if the file was not found.

    Returns:
        FormattedSection with the top viruses displayed first, drop down menu will be available :).
    """
    nothing = empty_section(
        data,
        "Viral aligner",
        missing_message="Viral aligner results not available for this sample.",
        no_results_message="The viral aligner did not detect any viruses.",
    )
    if nothing is not None:
        return nothing

    check_columns(data, VIRAL_ALIGNER_COLUMNS, "Viral aligner")

    # assign high confidence flag
    viruses = data.assign(is_high=data["confidence"].str.lower() == "high")
    # sort by the flag
    viruses = viruses.sort_values(["is_high", "total_score", "coverage_1x", "mapped_reads"], ascending=False)
    table = viruses[list(VIRAL_ALIGNER_COLUMNS)].rename(columns=VIRAL_ALIGNER_COLUMNS).reset_index(drop=True)

    n_high = int(viruses["is_high"].sum())
    message = f"Viral aligner results available for {len(viruses)} viruses, {n_high} high confidence."
    return FormattedSection(status=STATUS_OK, table=table, message=message)


def format_qc(data: pd.DataFrame | None) -> FormattedSection:
    """
    Format the sample QC results for HTML output: one row per metric with its value and QC outcome.

    Args:
        data (pd.DataFrame | None): the one row QC results table, or None if the file was not found.

    Returns:
        FormattedSection with QC table of QC outcomes.
    """
    if data is None or data.empty:
        logger.warning("QC results not available")
        return FormattedSection(status=STATUS_MISSING, message="QC results not available for this sample.")

    check_columns(data, QC_COLUMNS, "QC")
    row = get_single_row(data, "QC")

    rows = []
    for metric, label in QC_COLUMNS.items():
        value = row[metric]
        outcome = row.get(f"{metric}_qc")
        rows.append(
            {
                "Metric": label,
                "Value": NOT_RECORDED if is_blank(value) else round(float(value), 2),
                "QC outcome": NOT_RECORDED if is_blank(outcome) else str(outcome),
            }
        )

    table = pd.DataFrame(rows)
    # Flag the section if any metric failed (any "fail" in QC outcome). Flagging it will make the zone red, which is a coll addition.
    failed = table["QC outcome"].str.lower().eq("fail").any()
    return FormattedSection(status=STATUS_FLAGGED if failed else STATUS_OK, table=table)


# if you got here I owe you cookies
