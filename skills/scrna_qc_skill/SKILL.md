# scRNA QC Skill

## Description
This skill covers the first practical analysis stage after dataset inspection: quality control. It is meant to turn a verified `.h5ad` input into grounded QC metrics, derived artifacts, and a concise QC report.

## Applicability
- The dataset has already passed a structure/probe step.
- We need early QC statistics and filtering readiness before normalization or clustering.

## Not For
- Unverified or missing input files.
- Final clustering/annotation reports.

## Workflow Overview
1. Reuse the verified AnnData input and any probe artifacts.
2. Run QC metrics with `run_python_snippet`.
3. Save derived artifacts such as QC summaries, plots, and filtered or annotated `.h5ad`.
4. Read those artifacts and write a grounded QC note.

## Recommended Tools
- `probe_h5ad`
- `run_python_snippet`
- `read_text_file`
- `write_note_artifact`

## Expected Outputs
- QC metrics JSON/CSV/markdown
- Derived `.h5ad` with QC annotations or filtering
- QC plots
- Grounded QC summary report

## Post-check
- Pre/post filtering cell counts should be explicit.
- Reported thresholds and summary values should come from the generated QC artifacts.

## Fallbacks
- Retry code failures within the same logical step.
- If some QC dimensions are unavailable, report verified metrics and defer the missing checks.
