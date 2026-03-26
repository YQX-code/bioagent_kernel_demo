# HumanPBMC_raw_aligned.h5ad 文件分析报告

根据 probe_h5ad 工具生成的分析结果，文件 HumanPBMC_raw_aligned.h5ad 包含以下内容：

- **观测值（obs）**: 15,476 条记录，包含以下字段：
  - `batch`（分类，2 个唯一值），示例值：`Batch1_3'`、`Batch2_5'`。
  - `celltype`（分类，9 个唯一值），示例值：`B cell`、`CD4 T cell`、`Monocyte_CD14`、`CD8 T cell`、`Monocyte_FCGR3A`。
  - `n_counts`（浮点数，6,367 个唯一值），示例值：`2394.0`、`4520.0`、`2788.0`、`4665.0`、`4440.0`。
- **变量（var）**: 19,264 个变量，变量名称预览包括 `A1BG`、`A1CF` 等基因符号。
- **矩阵数据类型**: `float64`。
- **嵌套数据（obsm）和非结构化元数据（uns）**: 均为空。

详细信息请参考原始报告。