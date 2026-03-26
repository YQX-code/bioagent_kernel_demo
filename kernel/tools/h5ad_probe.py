from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

from ..schemas import ToolExecutionResult
from ..utils import truncate_text
from .base import ToolRuntime


def make_h5ad_probe_tool(runtime: ToolRuntime, env_name: str = "qianwen_LLM"):
    def handler(payload: dict[str, Any]) -> ToolExecutionResult:
        input_path = str(payload.get("path", "")).strip()
        if not input_path:
            return ToolExecutionResult(
                status="error",
                tool_name="probe_h5ad",
                summary="missing path",
                error="缺少 h5ad 路径",
            )

        script_path = runtime.generated_dir / f"step_{runtime.step_index}_probe_h5ad.py"
        stdout_path = runtime.artifacts_dir / f"{script_path.stem}_stdout.txt"
        stderr_path = runtime.artifacts_dir / f"{script_path.stem}_stderr.txt"
        probe_path = runtime.artifacts_dir / "h5ad_probe.json"
        summary_path = runtime.artifacts_dir / "h5ad_probe_summary.md"

        code = """
from pathlib import Path
import json
import scanpy as sc

adata = sc.read_h5ad(r\"__INPUT_PATH__\")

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
    "input_path": r\"__INPUT_PATH__\",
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
    f"- n_obs: {probe['n_obs']}",
    f"- n_vars: {probe['n_vars']}",
    f"- x_is_none: {probe['x_is_none']}",
    f"- x_dtype: {probe['x_dtype']}",
    f"- layers_keys: {probe['layers_keys']}",
    f"- raw_exists: {probe['raw_exists']}",
    f"- obsm_keys: {probe['obsm_keys']}",
    f"- uns_keys: {probe['uns_keys']}",
    "",
    "## obs columns",
]
for item in obs_columns:
    summary_lines.append(
        f"- {item['name']} | dtype={item['dtype']} | n_unique={item['n_unique']} | examples={item['example_values']}"
    )

Path(r\"__PROBE_PATH__\").write_text(json.dumps(probe, ensure_ascii=False, indent=2), encoding="utf-8")
Path(r\"__SUMMARY_PATH__\").write_text("\\n".join(summary_lines) + "\\n", encoding="utf-8")
print(json.dumps({"probe_path": r\"__PROBE_PATH__\", "summary_path": r\"__SUMMARY_PATH__\", "n_obs": probe["n_obs"], "n_vars": probe["n_vars"]}, ensure_ascii=False))
""".strip()
        code = (
            code.replace("__INPUT_PATH__", input_path)
            .replace("__PROBE_PATH__", str(probe_path))
            .replace("__SUMMARY_PATH__", str(summary_path))
        )

        script_path.write_text(code, encoding="utf-8")

        env = os.environ.copy()
        env["KERNEL_OUTPUT_DIR"] = str(runtime.artifacts_dir)
        proc = subprocess.run(
            ["conda", "run", "-n", env_name, "python", str(script_path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=str(runtime.generated_dir),
            env=env,
        )
        stdout_path.write_text(proc.stdout, encoding="utf-8")
        stderr_path.write_text(proc.stderr, encoding="utf-8")

        probe_json = None
        if probe_path.exists():
            try:
                probe_json = json.loads(probe_path.read_text(encoding="utf-8"))
            except Exception:
                probe_json = None

        return ToolExecutionResult(
            status="success" if proc.returncode == 0 else "error",
            tool_name="probe_h5ad",
            summary=f"Probed h5ad file with exit_code={proc.returncode}",
            output_text=truncate_text(proc.stdout, 4000),
            output_json=probe_json,
            error=truncate_text(proc.stderr, 4000),
            artifacts=[
                {
                    "path": str(probe_path),
                    "label": "h5ad_probe_json",
                    "scope": "derived",
                    "description": "Structured h5ad probe result",
                },
                {
                    "path": str(summary_path),
                    "label": "h5ad_probe_summary",
                    "scope": "derived",
                    "description": "Human-readable h5ad probe summary",
                },
            ],
        )

    return handler
