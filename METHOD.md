# optimized-v3

分别执行规则分批审核、全文自主审核和局部审核，再融合三路结果。局部切片按章和条款组合，每片至多 3 个完整条款，目标长度 1500 字，独立章节目录从局部目标中排除，长条款保持完整，并携带前后各一段上下文。

## 离线核对

需要 Python 3.10 或更高版本。在仓库根目录执行 `python -m pip install -r requirements.txt` 安装 JSON Schema 校验依赖。在分支根目录执行以下命令，数据路径指向含有 manifest.csv 的本地目录。

~~~powershell
python run.py --data ../contract-review-data/v1
python run.py --data ../contract-review-data/v1 --contract H1
python -m unittest discover -s tests -v
~~~

默认输出数据版本、规则数及每份合同各审核路径的调用计划。计划仅统计发现阶段。多路实验若收到多路候选，还会执行一次模型融合。规则清单保持 CSV 逻辑顺序，保留原字段及来源。证据使用 Word 主体中从 1 起算的段落号，空段占号，表格段落保留行列路径。缺失事项单列判断依据。正文外的页眉、页脚和图片不参与本轮提取。

## 模型运行

在环境中设置 DEEPSEEK_API_KEY 和 DEEPSEEK_MODEL。为三组选择同一模型和参数。下列命令会向 DeepSeek 发送选定合同及任务输入。

~~~powershell
python run.py --data ../contract-review-data/v1 --contract H1 --live
~~~

按本地清单校验文件后，运行日志写入数据目录旁的 runs 文件夹，每次运行单独建目录。run.json 记录数据与提示词哈希、代码提交、模型、参数与完成状态。每次调用保留请求、原始响应、实际返回的模型名、Token 及耗时。输出校验失败时将运行标为失败，保留已完成的响应。结果 JSON 同时包含逐规则及自主审核记录 assessments、带有来源和证据的 findings 与需复核的 conflicts。尚未给出基于人工 Gold 的质量指标。

接口依据见 [DeepSeek JSON 输出说明](https://api-docs.deepseek.com/guides/json_mode/)。

## 模块与维护入口

本分支的审核顺序由 `src/methods/multipass_review.py` 的 `plan()` 定义。`run.py` 为命令行入口，`src/cli.py` 加载配置和数据，`src/workflow.py` 逐个调度任务并校验批次覆盖。三个分支共享相同的 `src/common/`。

| 文件 | 职责 |
| --- | --- |
| parser.py | 解析 Word 段落、定位条款、生成结构化片段 |
| rule_loader.py | 读取 CSV，保留原字段及来源，生成规则 ID |
| llm_client.py | 调用 DeepSeek，控制超时、重试和响应解析 |
| schemas.py | 定义模型回答和最终报告的 JSON Schema，并执行结构校验 |
| evidence_validator.py | 核验引文、段落号与局部审核的引用范围 |
| fusion.py | 生成合并建议、检查冲突并汇总候选及证据 |
| metrics.py | 以人工 Gold 和匹配关系计算风险及证据指标 |
| logger.py | 持久化请求、响应与运行记录，为每次尝试记录耗时和错误 |

提示词在 `prompts/`，模型默认参数在 `configs/deepseek.json`。模型名通过原命令参数或环境变量指定。

## 离线评分

从项目根目录执行 `python -m scripts.evaluate --data <数据目录> --run <完整运行目录> --gold <gold.json> --alignment <alignment.json>`。Gold 为按合同组织的数组，每条含 contract_id、risks；每项风险含 gold_id 和 evidence。证据使用 paragraph_id、quote。当同一引文在段内重复时，在评测输入中指定从零起的 Unicode 字符偏移 start。匹配文件同样是数组，每条含 contract_id、pairs，pairs 中每项依次为预测 finding_id 和经人工确认的 gold_id。未匹配风险保留为漏报或误报。人工核准的匹配可表达重复预测和过度合并。

评分仅对 risk_detected 做一对一最大匹配；另外报告 Gold 覆盖率、字符级证据 F1/Jaccard、多段证据召回、重复、过度合并和冲突比例。重复率的分母是 Gold 风险数，过度合并率的分母是预测风险数。分母为零时输出 null；宏平均按指标忽略未定义值。评测复用保存的报告和本地原文，无需模型密钥。

## 保存三组十五份原始报告

三个实验分支分别运行 `python run.py --data <数据目录> --live --for-judge`，每份合同生成一个 JSON。只运行一份可追加 `--contract H1`。此存档模式保留引文核验问题和格式异常的模型答案。若融合建议无法执行，保留独立候选，并将模型建议及失败原因写进报告。请求与原始响应在各自运行目录留存。

在任一实验分支运行 `python -m scripts.archive_reports --data <数据目录> --runs <运行记录总目录> --output <新归档目录>`。程序按数据清单和完成状态收集 H1 至 H5 在三个分支的报告，逐字节复制 JSON，并在 manifest.json 记录文件哈希、运行编号和代码提交。缺少任一份或同组存在多个完成版本时会指出对应组合。可将选定的运行按原目录层级置于单独的运行记录总目录后再次归档。归档文件夹及原始运行目录请放在本地数据目录旁。
