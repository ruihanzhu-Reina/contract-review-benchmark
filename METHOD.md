# V4 合同审查

V4 沿用 V3 的清单、全文和局部三路发现，以及原融合规则。入口为 `run.py`。默认 `--lookup ab`。同一份合同可选以下四组。

| --lookup | 局部审核 | 定稿 |
| --- | --- | --- |
| none | V3 原提示词 | V3 原融合 |
| a | 局部遇到具体问题时查本合同 | V3 原融合 |
| b | V3 原提示词 | 三路意见融合后复核 |
| ab | 开启 A | 开启 B |

## 局部回查 A

模型先用本包的目标段和已附上下文判断，眼前已有答案就直接提交。仍缺一个影响结论的事实时，它在 `full_review_questions` 给出目标段、逐字引文和关键词。程序检查目标引文后，用一至五个短语在同一合同的非目录段中查找，每问最多带回四处，每处最多 800 字。已给本包看的文本不再参与匹配，长段未读部分仍可命中。文字匹配可能漏掉不同表述。

同一包的命中合在一次定稿请求中。模型重交整包局部发现，可以修改、增加或撤回，仍须引用目标段；对原问题逐项作答。已答须附本次可见的逐字引文。无命中或证据不足的问题继续进入融合。定稿格式或引文错误时保留已通过校验的初稿和原问题。报告的 `local_verifications` 记录问题、命中原文段号、字符区间（从零起，左闭右开）及结论。

## 定稿核验 B

完成 V3 融合后，先让模型只看已有意见、引文、冲突和疑问，选出至多五个值得核验的问题。已有证据能答就直接引用；只有关键未答问题、候选冲突或具体跨条款疑点可以申请检索。每问至多一次取段、一次模型核验。无命中、证据不够或引文校验失败时终止该项并保留未决。有效核验可给问题补答案，或有依据地修订、撤回相关发现。原始候选始终保存在 `assessments` 中，保留下来的发现维持原编号。

`full_review_questions[].answers` 是 V3 已关联的候选答案。B 的答案另见同一问题的 `verification`。完整的 B 请求、读过的位置、结果和修订动作在 `final_verifications`，相关最终发现的 `verification_ids` 从 1 起对应此数组。`fusion_status` 描述原融合阶段。未被选中或未答的问题可以随报告一同结束。

## 运行和重放

安装 `requirements.txt` 中的依赖。数据目录应含填好的 manifest.csv、H1–H5 DOCX 和两份规则 CSV。以下命令默认只核对输入并显示计划。

~~~powershell
python run.py --data ../contract-review-data/v1 --contract H2 --lookup a
python run.py --data ../contract-review-data/v1 --lookup b --replay-report ../archive/reports/2026-12-05/optimized-v3/H2-report.json
python -m unittest discover -s tests -v
~~~

正式运行在上述 run.py 命令后加 `--live --save-reports`，需要 DEEPSEEK_API_KEY 和模型名（DEEPSEEK_MODEL 或 `--model`）。输出在数据目录旁 `runs/v4/<运行编号>/`，记录模式、模型参数、提交、提示词指纹及每次请求和响应。预览只统计可预先确定的发现请求；B 有一次选择请求，后续核验次数依回答而定。

公开的 12 月 5 日 V3 JSON 应保留原目录结构和上一级批次的 manifest.json，程序核对报告 SHA-256 及本地数据指纹。也支持带有 run.json 的已完成 V3 或 V4 运行。从同一份 V3 或 V4-none 底稿出发，选 b 会完全复用发现和融合，只跑 B；选 a 会冻结清单与全文候选，重新跑局部审核和融合。再把这份 A 报告传给 ab，可以原样复用 A 结果，只追加 B。所有重放记录源报告哈希。

集中归档同一模式的整批 V4 报告可用 `python -m scripts.archive_reports --data <数据目录> --runs <运行记录总目录> --output <新归档目录> --lookup ab`。人工 Gold 评分仍使用 `python -m scripts.evaluate`，提供数据、完整运行目录、Gold 和人工确认的匹配文件。
