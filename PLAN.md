# Contract Review Benchmark 重大迭代记录

本轮使用 H1–H5 五份合同。V1、V2、V3 分别对应 `baseline-v1`、`baseline-v2`、`optimized-v3`。本文件在 `main` 统一记录跨分支的重要变化。表中时间取 Git 提交时间，统一为北京时间（UTC+8）；点版本号可查看当次改动。

## 怎样续写

每次更改数据、提示词、审核顺序、切片、融合、报告格式或评测方法，先取得实际改动的 Git 提交号，再在下表顶部追加一行。写清谁会遇到什么问题、哪个模块改了什么，以及结果属于代码上线、文档更新还是研究建议。同一改动跨三个分支时，列出各自的时间与提交号。只更新这张台账的提交由 Git 历史保存。尚待验证的方案放在“待验证”中，实施后用真实提交号登记。

## 已提交的改动

| 日期与时间（北京时间） | 模块 | 当时要解决的问题 | 实际改动 | GitHub 版本 |
| --- | --- | --- | --- | --- |
| 2026-12-05<br>main 15:57:46 | 项目记录 · PLAN.md | 重要改动散落在四个分支，难以追查改动缘由和对应版本。 | 建立统一台账，按模块回填历史，增加后续登记格式和待验证事项。 | [main · bd19c66](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/bd19c66b36b962726d8c014f4a7614bd1645c88a) |
| 2026-12-05<br>main 15:56:31 | 技术调研 · 切片与融合 | 局部审查有时把片段里没出现的条款说成全文缺失；融合会因单组建议出错整份回退。 | 对照四个外部系统和本轮运行，记录能借鉴的办法、适用条件和验证顺序。[阅读调研报告](research/2026-12-05-chunking-and-risk-fusion.md)。 | [main · 37f8b4a](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/37f8b4aa26a245d4d71232590257248925ab3694) |
| 2026-12-04<br>main 17:45:12 | 报告发布 · reports/ | 要在 GitHub 上直接比较同一份合同在三组里的结果，并知道生成时间。 | 发布五份真实合同对应的十五份 JSON，按实验组分目录，以合同号命名，索引记录各份生成时间。[打开报告索引](reports/2026-12-04/README.md)。 | [main · 0959859](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/09598593b8e1b94a7b012441a38b15309fa87774) |
| 2026-12-04<br>V1 17:26:41<br>V2 17:26:42<br>V3 17:26:42 | 实验说明 · METHOD.md | 文档把合同数和报告数混淆。 | 更正为 H1–H5 五份合同，每组五份报告，三组合计十五份。 | [V1 · c4ea38d](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/c4ea38dae56797d39f9a391e3811d4d832b499f5)<br>[V2 · e40bf1e](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/e40bf1e86897d5071674345ec571ab57d3fdec20)<br>[V3 · 6f71d5c](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/6f71d5c6b59d8e70c450e0a9c9adacd0a25b3a2d) |
| 2026-12-04<br>V1 17:24:18<br>V2 17:24:18<br>V3 17:24:19 | 命令行与归档 · cli.py、archive_reports.py | 归档依赖固定合同编号，保存入口的用途也不够直观。 | 从数据清单读取本轮合同，增加 --save-reports 入口，保留原入口兼容已有用法。 | [V1 · 5ddcc93](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/5ddcc93874f67880b133a302c3f5eb3871d46cb0)<br>[V2 · caf3431](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/caf34314a802a036565c88b20fc6cd28a3d948d9)<br>[V3 · a47d89c](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/a47d89caaa8b7b5aa31b0df2c36acaac2804d69b) |
| 2026-12-04<br>V1 17:22:57<br>V2 17:22:58<br>V3 17:22:58 | 报告归档 · scripts/archive_reports.py | 报告分散在每次运行的目录，难以按合同横向比较。 | 增加集中归档命令，按分支复制已完成报告并记录来源；这次提交的初版索引还记录报告哈希。 | [V1 · 0dd5385](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/0dd5385845d7050352c67279ce58aed4db373d42)<br>[V2 · f203e2c](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/f203e2c62672364aea82db55644abade55485653)<br>[V3 · 654681f](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/654681f2a2eb55ba9baf481a31dca3c5682d2120) |
| 2026-12-04<br>V1 17:15:12<br>V2 17:15:13<br>V3 17:15:13 | 原始输出存档 · src/judge_run.py、src/cli.py | 真实运行遇到引文无法逐字对上的情况，严格模式中止，后续评审难以看到模型实际交了什么。 | 增加存档模式，保留证据校验问题和格式异常回答。融合建议无法执行时保留候选及原因。本轮十五份正式报告由这三个生成版本产出。 | [V1 · d91afc1](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/d91afc1450fb0992ddfb972cf37dc4ee0d7d117c)<br>[V2 · 2162f3d](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/2162f3dc86e9f01b5e9f1309d18d4f34760da959)<br>[V3 · 8d88604](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/8d88604be672076efca96fac2fb2fff4ab993ea2) |
| 2026-12-04<br>V1 15:27:30<br>V2 15:27:44<br>V3 15:27:57 | 公共模块、提示词与各组策略 | 解析、模型调用、核验和报告整理集中在少数文件，修改单个环节不方便。 | 按职责拆出八个公共模块，三组各有 plan()；提示词和模型参数独立保存，评估脚本与生成流程分开。 | [V1 · 602558e](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/602558e2929700e28b71472bcaba00ad6c9775c9)<br>[V2 · 0c380e7](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/0c380e7e252d23781eadda4d33b67d9aeb7b3e5e)<br>[V3 · a51777c](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/a51777c441fc5ac53a74800f075ce1fb5069d9a8) |
| 2026-12-04<br>V1 14:47:24<br>V2 14:47:27<br>V3 14:47:29 | 合同解析与局部切片 · 当时的 common/dataset.py | 目录容易混进局部审核；短合同也需要能区分条款的片段。 | 标识目录与正文，调整按条款组合片段的行为，并增加对应测试。三组共享解析实现，V3 实际发起局部审核。 | [V1 · 1538435](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/1538435d99b710795ee8e593d5fa3d69addf3474)<br>[V2 · 6520457](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/65204571d117e23125290f8796749ef94bc419e4)<br>[V3 · 5de55f1](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/5de55f184f503d44876b6c6c753fb99f35fb60e8) |
| 2026-12-04<br>V1 14:46:04<br>V2 14:46:05<br>V3 14:46:06 | 三组实验入口 · run.py 与公共执行流程 | 三种方法需要在同一套输入上独立执行，结果还要能追到合同原文。 | 建立独立入口，V1 分批读清单，V2 增加全文自主审核，V3 增加切片审核；共用输入检查和证据校验。 | [V1 · 162d170](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/162d1706dfc5aab813147ce1d757debfcb9a7a5a)<br>[V2 · a038084](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/a038084887ad676146a5013d72766d0808e69350)<br>[V3 · 051ac3a](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/051ac3ac615451f5cfd625609383d7df01355f24) |
| 2026-12-04<br>main 14:46:03 | 共享数据 · data/manifest.csv、data/versions.csv | 三组需要识别同一批合同、风险清单和数据版本。 | 登记数据格式、版本记录和本地数据目录用法；固定五份合同与两份清单的对应关系。 | [main · 85d4668](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/85d4668bc3d61346c5f577b2021846056109cf07) |
| 2026-12-04<br>V1 14:18:33<br>V2 14:18:34<br>V3 14:18:34 | 分支方法说明 | 需要能单独查看每组准备验证的审核方法。 | 分别建立三个实验分支的方法说明，明确清单、全文和切片三条审核路径的组合。 | [V1 · eb6e5dc](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/eb6e5dcfe9dc96b0d3f7029d3bb5231acf672ac8)<br>[V2 · b57eaaf](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/b57eaaf376391046e574d30729a1633d4ffc9f86)<br>[V3 · fc50a8b](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/fc50a8bd36ab47e770f71f9c798d73e1f9ec26bb) |
| 2026-12-04<br>main 14:18:31 | 仓库与共享数据层 | 实验需要共同的起点，合同和数据清单要能独立于方法维护。 | 初始化 main 共享数据层。 | [main · a01bcd1](https://github.com/ruihanzhu-Reina/contract-review-benchmark/commit/a01bcd1e9a6bed473beb5f571c62a1503baf48e5) |

## 待验证

| 模块 | 现有证据 | 下一步怎样验证 |
| --- | --- | --- |
| 风险融合 | 十次融合回复中九次整份回退；H3 的 V3 有一组混合了不同状态。 | 用已存的融合回复重放，试验逐组处理，检查相互独立的候选组和冲突记录能否保留。 |
| 局部切片 | H4 的局部报告既找到了担保财产范围的细节，也把已存在的生效条款报成遗漏。 | 固定融合版本，比较原切片与带条款引用、短尾合并的新切法；检查耗时、误报和丢失的有价值发现。 |

具体案例、外部来源和对照办法见[切片与风险融合调研](research/2026-12-05-chunking-and-risk-fusion.md)。
