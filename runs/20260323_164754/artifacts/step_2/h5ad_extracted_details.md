## Extracted H5AD Structure Details

以下是原始输入文件 HumanPBMC_raw_aligned.h5ad 的结构化信息提取结果：

### 矩阵信息
- **细胞数量 (observations)**: 15476
- **基因数量 (variables)**: 19264
- **数据类型 (X)**: float64
- **Layers**: 未发现额外 layers
- **Raw 数据**: 不存在

### 观测值 (obs)
1. **batch**
   - 类型: category
   - 唯一值数量: 2
   - 示例值: `Batch1_3'`, `Batch2_5'`
   - 缺失值比例: 0.0%

2. **celltype**
   - 类型: category
   - 唯一值数量: 9
   - 示例值: `B cell`, `CD4 T cell`, `Monocyte_CD14`, `CD8 T cell`, `Monocyte_FCGR3A`
   - 缺失值比例: 0.0%

3. **n_counts**
   - 类型: float32
   - 唯一值数量: 6367
   - 示例值: `2394.0`, `4520.0`, `2788.0`, `4665.0`, `4440.0`
   - 缺失值比例: 0.0%

### 嵌入信息 (obsm)
- 未发现嵌入（obsm）内容。

### 非结构化元数据 (uns)
- 未发现非结构化元数据（uns）内容。