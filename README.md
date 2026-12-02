# JudgeLab

[在线 Demo](https://luming2565-judgelab.streamlit.app/) · 无需登录或 API Key 即可体验 Mock 流程。

JudgeLab 是用于展示 LLM-as-a-Judge 评测流程的本地 Streamlit MVP：从测试数据、评分规则和 Prompt，到机器评分、盲评、分歧分析与导出。默认数据和 Mock 分数均为合成演示，不代表真实模型或实验结论。

## Windows 快速启动

安装 Python 3.10–3.12 并确保 `python` 可在 PowerShell 中使用。在项目目录执行：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

浏览器访问终端显示的本地地址（通常是 `http://localhost:8501`）。关闭服务使用 Ctrl+C。数据库 `judgelab.db` 在第一次运行时自动创建，默认位于项目根目录。备份数据库即可保存本地数据。请勿上传数据库、密钥或敏感数据。

## 演示流程

1. 在「测试数据管理」点击加载内置数据：100 条中文合成记录，来自 20 个语言学、语音学、模型评测和 AI 基础问题，每题五种回答变体。标签仅是演示标注，不是评分真值；同一题的变体并非独立问题。
2. 在「Rubrics 编辑器」查看或修改 JSON，保存会生成新版本；默认 1–5 分、五个维度。每个维度包括定义、每级描述、正反例和权重。当前权重仅保存，不计算加权总分。
3. 在「Judge Prompt 管理」基于选定规则生成、编辑并保存 Prompt。保持 JSON 输出规范。Prompt 测试使用「自动评分」的单条评分，历史记录可按版本查看。
4. 在「自动评分」选择规则、Prompt、Mock 和一条或多条样本运行。Mock 使用样本 ID 和维度生成确定性模拟分数，**不阅读回答，也不代表回答质量**。可导入同一问题的多个回答，每个回答使用不同 sample_id。
5. 在「人工评分」为每个维度单独打分。两个评分者使用不同标识，页面不显示机器或他人评分；仲裁员选择仲裁角色并独立保存。重复保存同一评分员、角色、样本、规则、维度会更新原记录。
6. 在「人机一致性分析」选择一个规则版本、Prompt、Provider/模型和人工评分来源（某评分员或仲裁员），按维度和类别筛选。每个样本使用所选组合最新成功的机器评分，避免重复运行充当独立样本。
7. 在「Bad Case 分析」设置分差阈值并保存归因、规则或 Prompt 改进建议；在编辑器创建新版本，重新评分，再对比历史结果。在「评测报告」导出配对数据和含标注的 JSON 报告。

## 接入 OpenAI-compatible API

本地可复制 `.env.example` 为 `.env` 并填写 `OPENAI_API_KEY`、`OPENAI_BASE_URL` 和 `OPENAI_MODEL`；Streamlit Community Cloud 可在应用设置的 Secrets 中使用 TOML 配置相同的三个键。重启应用后在自动评分页面选择 OpenAI-compatible API。Secrets 优先于环境变量；密钥不发送给浏览器，不写入 SQLite。Base URL 应指向兼容接口的版本根路径，例如 `https://api.openai.com/v1`；程序向其 `/chat/completions` 发送请求，要求支持 `response_format={"type":"json_object"}`、`messages` 和标准响应格式。服务不支持这些参数时会显示并保存失败记录。不要将 `.env` 或真实数据提交到 Git。发送数据前请确保有权将其提供给所选服务。

公开应用配置真实 API 后，所有访问者都能发起消耗该密钥额度的请求。本 MVP 没有用户身份认证、访问控制和限流；建议公开演示只启用 Mock，或由部署者在受控环境配置带严格额度限制的密钥。

## Streamlit Community Cloud

线上应用跟踪 `main` 分支。更新后将通过本地验证的改动提交到 GitHub 的 `main`，再打开在线 Demo 确认生效。遇到启动错误时在应用的 **Manage app** 查看日志。发布前如需保留评测结果，请先导出。

部署入口是仓库根目录的 `app.py`，Python 3.12，依赖见 `requirements.txt`。首次启动自动创建 SQLite 表与默认版本；加载 Demo 使用唯一 ID 去重。数据库路径默认是项目根目录下的 `judgelab.db`，也可通过 `JUDGELAB_DB_PATH` 指定。SQLite 文件存储在运行实例本地，刷新通常保留，但休眠、重启、重新部署或实例替换后可能丢失，不能视为永久存储。公开部署中所有访问者共享数据，任何人可以查看和修改；请勿上传私人、敏感或未授权内容。需要长期保存时请及时导出，或改用有访问控制的外部持久化服务。

API 输出须包含 `dimensions` 数组，每项有 `name`、整数 `score`、非空 `reason`、`error_type` 和布尔 `unable`；无法判断时 `score` 必须是 null。缺维度、无效分数、非 JSON、超时和接口错误均记录为失败，不被计为低分。此 Demo 不提供重试或任务队列。

## 导入格式与存储

支持 UTF-8 CSV（含 BOM）与逐行 JSONL。必填字段：`sample_id, question, reference_answer, model_response, category`；`rubrics` 为可选文本备注。缺字段、必填项为空、文件内 ID 重复将拒绝整次导入并提示行号；数据库已有 ID 自动跳过。不同模型回答应分配不同 ID；当前没有独立模型字段，可在 ID 或 category 中区分。

SQLite 表：`samples` 存样本及来源；`versions` 保存不可变 Rubrics/Prompt 文本；`runs` 保存每次调用、版本、来源、结果或错误；`human` 保存评分员、角色、分数及评语；`badcases` 保存维度级归因与建议。业务逻辑位于 `judgelab/core.py`，数据库访问位于 `judgelab/db.py`，页面位于 `app.py`。

## 统计解释

完全一致率为相同分数比例；相邻一致率为绝对分差不超过 1 的比例；MAE 为绝对分差均值。Pearson / Spearman 是关联性而非一致性。未加权 Cohen's Kappa 衡量两个评分者的分类一致并校正偶然一致。ICC(A,1) 是双向随机效应、绝对一致、单次测量的 ICC；仅在评分者可视为随机抽样、分数适宜当作等距连续量时解释。常数、样本不足和分母为零时部分指标为空；小样本估计不稳定。分析按维度计算，不混合不同评分范围。无法判断与 API 错误不参与配对。描述性分差、长度分组及类别统计不能证明偏差成因。

## 测试与截图

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

截图：启动应用、载入 Demo、完成少量 Mock 与人工评分后，用 Windows `Win+Shift+S` 分别截取工作台、评分页和一致性分析页；截图中应保留 Mock 标识。不要展示 API Key 或未授权数据。

## 当前边界

- 位置偏差、表达风格偏差需要控制变量的成对实验，本版本不自动构造或声称检测这两类偏差；长度和类别仅提供描述性分组。
- Prompt 版本历史可查看，尚无自动配对显著性检验或专用版本对比图；人工评分支持两人及仲裁，但不自动判定是否需要仲裁，也不计算人际一致性。
- 无用户认证、权限隔离、异步任务、自动重试、批量成本估算、加权总分或 PDF 报告；适合本地单用户演示。
- 真正的 API 可用性依赖用户提供的服务和凭据；未配置密钥时只能使用 Mock。示例数据是合成的，不能替代真实的人工标注测试集。
