# Contract Review Benchmark

比较规则清单、全文自主审核和结构化切片对合伙合同风险识别的影响。默认分支维护数据格式及版本记录，实验实现分别位于以下分支。

| 分支 | 审核方法 |
| --- | --- |
| [baseline-v1](https://github.com/ruihanzhu-Reina/contract-review-benchmark/tree/baseline-v1) | 合同全文与每批 10 条规则逐项审核 |
| [baseline-v2](https://github.com/ruihanzhu-Reina/contract-review-benchmark/tree/baseline-v2) | 规则审核加独立全文审核，融合两路发现 |
| [optimized-v3](https://github.com/ruihanzhu-Reina/contract-review-benchmark/tree/optimized-v3) | 在前两路基础上增加条款片段审核，融合三路发现 |

## 数据版本 v1

五份合同使用 H1 至 H5 的稳定编号。专项清单 33 条，通用清单 34 条。两份原始 CSV 的带引号多行字段按单条记录读取。原始数据另存于本地。获取数据的成员可以在任一实验分支传入同一个数据目录。

~~~text
v1/
  manifest.csv
  versions.csv
  contracts/H1.docx … H5.docx
  risk_lists/partnership_risk_point.csv
  risk_lists/normal_risk_point_01.csv
~~~

本分支的 `data/manifest.csv` 提供列名模板。本地清单每行登记文件 ID、种类、相对路径、原始文件名、字节数、SHA-256 和数据版本。合同 ID 使用 H1 至 H5，清单 ID 使用 partnership 和 normal。每个实验入口先验证清单内全部文件的哈希。Gold 将在独立人工标注和复核后单独版本化。

## 实验报告

[2026-12-04 · H1–H5 三组 DeepSeek 审核报告](reports/2026-12-04/README.md)

重大迭代的日期、问题、改动和提交号见 [PLAN.md](PLAN.md)。
