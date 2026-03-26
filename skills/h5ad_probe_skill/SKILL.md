# H5AD Probe Skill

## Description
This skill is the safest starting point for a local `.h5ad` input. It verifies that the path is valid, inspects the AnnData structure, and writes a grounded summary that later tasks can trust.

## Applicability
- Input is a local `.h5ad` file.
- The run is still trying to understand the dataset layout.
- We need a reliable structure summary before choosing deeper analysis tasks.

## Not For
- FASTQ/BAM or count-matrix directory inputs.
- Final biological interpretation.

## Workflow Overview
1. Use `stat_path` to verify the input exists and is a file.
2. Use `probe_h5ad` to inspect `.X`, `.layers`, `.raw`, `obs`, `obsm`, and `uns`.
3. If a human-readable note is needed, read the probe output and write a grounded note.

## Recommended Tools
- `stat_path`
- `probe_h5ad`
- `read_text_file`
- `write_note_artifact`

## Expected Outputs
- `h5ad_probe.json`
- `h5ad_probe_summary.md`
- A grounded markdown summary for downstream planning

## Post-check
- Probe numbers and keys in the summary should match the artifacts.
- The note should not invent extra reductions, clusters, or annotations.

## Fallbacks
- If the path is invalid, stop and surface the path issue.
- If the file opens but lacks expected metadata, summarize only verified facts and defer deeper steps.
