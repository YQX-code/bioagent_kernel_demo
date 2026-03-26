from pathlib import Path
import json
import scanpy as sc

adata = sc.read_h5ad(r"/home/yangqx/user_guide/scFoundation/data/HumanPBMC_raw_aligned.h5ad")

obs_columns = []
for col in adata.obs.columns:
    series = adata.obs[col]
    non_null = series.dropna()
    obs_columns.append({
        "name": str(col),
        "dtype": str(series.dtype),
        "n_unique": int(non_null.nunique()),
        "missing_ratio": float(series.isna().mean()) if len(series) > 0 else 0.0,
        "example_values": non_null.astype(str).unique().tolist()[:5],
    })

probe = {
    "input_path": r"/home/yangqx/user_guide/scFoundation/data/HumanPBMC_raw_aligned.h5ad",
    "n_obs": int(adata.n_obs),
    "n_vars": int(adata.n_vars),
    "x_is_none": adata.X is None,
    "x_dtype": str(getattr(adata.X, "dtype", "unknown")) if adata.X is not None else None,
    "layers_keys": list(adata.layers.keys()),
    "raw_exists": adata.raw is not None,
    "obs_column_names": [str(x) for x in adata.obs.columns.tolist()],
    "obs_columns": obs_columns,
    "var_names_preview": [str(x) for x in adata.var_names[:10].tolist()],
    "obsm_keys": list(adata.obsm.keys()),
    "uns_keys": list(adata.uns.keys()),
}

summary_lines = [
    f"# h5ad Probe",
    "",
    f"- input_path: {probe['input_path']}",
    f"- n_obs: {{probe['n_obs']}}",
    f"- n_vars: {{probe['n_vars']}}",
    f"- x_is_none: {{probe['x_is_none']}}",
    f"- x_dtype: {{probe['x_dtype']}}",
    f"- layers_keys: {{probe['layers_keys']}}",
    f"- raw_exists: {{probe['raw_exists']}}",
    f"- obsm_keys: {{probe['obsm_keys']}}",
    f"- uns_keys: {{probe['uns_keys']}}",
    "",
    "## obs columns",
]
for item in obs_columns:
    summary_lines.append(
        f"- {{item['name']}} | dtype={{item['dtype']}} | n_unique={{item['n_unique']}} | examples={{item['example_values']}}"
    )

Path(r"/home/yangqx/LLM/bioagent_kernel_v0.2/runs/20260323_150701/artifacts/step_2/h5ad_probe.json").write_text(json.dumps(probe, ensure_ascii=False, indent=2), encoding="utf-8")
Path(r"/home/yangqx/LLM/bioagent_kernel_v0.2/runs/20260323_150701/artifacts/step_2/h5ad_probe_summary.md").write_text("\n".join(summary_lines) + "\n", encoding="utf-8")
print(json.dumps({"probe_path": r"/home/yangqx/LLM/bioagent_kernel_v0.2/runs/20260323_150701/artifacts/step_2/h5ad_probe.json", "summary_path": r"/home/yangqx/LLM/bioagent_kernel_v0.2/runs/20260323_150701/artifacts/step_2/h5ad_probe_summary.md", "n_obs": probe["n_obs"], "n_vars": probe["n_vars"]}, ensure_ascii=False))