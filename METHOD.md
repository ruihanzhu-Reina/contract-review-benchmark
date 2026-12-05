# optimized-v3

先按清单分批审核，再独立阅读全文，最后对条款逐组细读。局部请求按章节和条款装入目标原文，目标和辅助原文各有 1,500 字预算。父条款、显式引用的条文和 Word 标记的表头可以作为辅助原文。长条款在段落之间续读，单段过长时保留同一段落号与字符偏移。运行预览列出每次局部任务的目标、辅助段落及未能带入的引用。

系统先用引文位置、明确的条文引用、清单编号或主体与义务等信息选出可比较的候选对。模型给出成员、主述和理由，程序逐组应用。被多组争用的候选和状态不一致的成员各自保留，原因记入 `fusion_issues`。引文相同只提供比较线索。严重程度有分歧时，主报告标记分歧，各来源判断可在 `assessments` 中查阅。

新版报告的 `format_version` 为 2。通过输入与引文检查的候选进入正式结果。使用 `--save-reports` 时，未通过检查的原答连同原因保存在报告中。旧版 JSON 仍可读取。局部提出的全文疑问进入单独的 full_review_questions；同一次融合可关联有引文的既有全文或清单判断，无法回答时保留问题。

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

本分支的审核顺序由 `src/methods/multipass_review.py` 的 `plan()` 定义。`run.py` 为命令行入口，`src/cli.py` 加载配置和数据，`src/workflow.py` 逐个调度任务并校验批次覆盖。V2 和 V3 本轮采用同一套融合与报告模块，V1 保留原对照版本。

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

## 保存全部合同的三组实验产出

三个实验分支分别运行 `python run.py --data <数据目录> --live --save-reports`。每处理完一份合同，就在该组本次运行目录写入 `<合同编号>-report.json`。请求、原始响应、融合异常和运行日志也保存在本地。省略 `--contract` 会处理数据清单中的全部 DOCX。本轮清单有 H1 至 H5 共 5 份合同。每个分支各保存 5 份报告，三个分支合计 15 份。

需要集中存放时，在任一实验分支运行 `python -m scripts.archive_reports --data <数据目录> --runs <运行记录总目录> --output <新归档目录>`。程序按实验分组原样复制报告，并保存文件索引。
