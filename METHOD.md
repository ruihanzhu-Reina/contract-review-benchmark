# optimized-v3

分别执行规则分批审核、全文自主审核和局部审核，再融合三路结果。局部切片按章和条款组合，每片至多 3 个完整条款，目标长度 1500 字，独立章节目录从局部目标中排除，长条款保持完整，并携带前后各一段上下文。

## 离线核对

需要 Python 3.10 或更高版本。代码仅依赖标准库。在分支根目录执行以下命令，数据路径指向含有 manifest.csv 的本地目录。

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
