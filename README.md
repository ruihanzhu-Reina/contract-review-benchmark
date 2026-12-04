# contract-review-benchmark

合同审核实验共用同一份数据。默认分支 `main` 维护合同原文、数据清单和版本记录。确认后的 Gold 标注存入 `data/annotations/`。

| 路径 | 用途 |
| --- | --- |
| `data/contracts/` | 合同原文 |
| `data/manifest.csv` | 按合同 ID 记录仓库内的文件路径和数据版本 |
| `data/versions.csv` | 记录数据版本、发布日期和变更说明 |

## 实验分支

| 分支 | 审核方法 |
| --- | --- |
| `baseline-v1` | 根据风险清单分批输入，由 LLM 审核 |
| `baseline-v2` | 在 V1 基础上加入全文自主审核，融合两路风险结果 |
| `optimized-v3` | 对合同切片，结合局部风险审核、全文风险审核和规则审核，再融合结果 |
