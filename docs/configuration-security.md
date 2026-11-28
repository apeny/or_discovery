# 配置与安全指南

[文档索引](README.md) · [数据契约](data-contracts.md) · [维护指南](development-maintenance.md)

## 配置来源

LLM 配置集中在 [config.py](../src/or_discovery/config.py) 的 `Settings.from_env(env_file=Path('.env'), environ=None)`。先读 dotenv，再由进程环境覆盖。指定 `environ` 时使用该 mapping 作为覆盖来源；传 `env_file=None` 才完全不读 dotenv。根 CLI 和 CSV research 的 `--env-file` 是入口全局选项，放在子命令之前。

| 变量 | 默认值 | 校验/用途 |
| --- | --- | --- |
| `OR_DISCOVERY_LLM_PROVIDER` | mock | 只支持 mock / openai-compatible |
| `OR_DISCOVERY_LLM_MODEL` | Mock 时 mock-v1 | 兼容服务必须明确模型，非空 |
| `OR_DISCOVERY_LLM_BASE_URL` | https://api.openai.com/v1 | HTTP(S)，不含凭据、query、fragment；适配器追加 /chat/completions |
| `OR_DISCOVERY_LLM_TIMEOUT_SECONDS` | 30 | 有限正数 |
| `OR_DISCOVERY_LLM_API_KEY` | 空 | 兼容服务必需，无换行；仅私有环境提供 |

dotenv 是小型 `KEY=value` 解析器，支持空行、整行注释、可选 `export `、成对引号；不进行变量插值、shell 执行或行尾注释处理。[.env.example](../.env.example) 是示例；不要覆盖已有 `.env`。

Mock 不需要 Key，但配置校验仍会检查已提供的 base URL / timeout 等字段。`doctor` 和 `Settings.safe_dict()` 只显示 api_key_configured；repr 隐藏密钥。HTTP 适配不跟随认证重定向，限制响应大小，异常不回显响应体。标准库兼容服务实现不支持 streaming、自动 retry 或工具调用。

ResearchAgent 的兼容服务路径实际可用，但只有显式选择和合法私有配置才会发请求。本次文档核验和全部测试使用 Mock/HTTP 替身。猜想 Generator/Refinement 当前直接阻止真实 OpenAICompatibleAdapter；不能由 ResearchAgent 的 provider 能力推断所有工作流都支持真实模型。

## M4.6 执行限制配置

新增配置集中在 [proof_execution/config.py](../src/or_discovery/proof_execution/config.py)，复用既有 dotenv 解析器。`load_settings` 的进程环境同样覆盖文件；M4.6 CLI 有独立入口全局 `--env-file`。没有新增密钥配置。

| 变量 | 默认值 | 允许范围 |
| --- | --- | --- |
| `OR_DISCOVERY_PROOF_MAX_BYTES` | 65536 | 正整数，≤65536 |
| `OR_DISCOVERY_PROOF_PACKAGE_MAX_BYTES` | 2097152 | 正整数，≤16777216 |
| `OR_DISCOVERY_PROOF_TIMEOUT_SECONDS` | 30 | 有限正数，≤120 |
| `OR_DISCOVERY_PROOF_MAX_WAIT_SECONDS` | 30 | 有限正数，≤120；collect 的单次 wait 可为 0 |
| `OR_DISCOVERY_PROOF_POLL_SECONDS` | 0.1 | 有限正数，≤1 |

ContextBudget、SolverConfig、检索限制和生成/搜索预算通过构造器或 CLI 参数提供，不存在额外隐式环境变量。固定 Lean environment.json 由 M4.5 环境工具产生/校验，不自动调用 elan 下载工具。

Windows 管道和重定向建议在启动 Python 前设置进程内 `PYTHONUTF8=1`。这是 Python 标准运行时行为，不是新增 OR-Discovery 应用配置；尤其适用于保持系统默认编码的 M4.6 CLI。JSON 持久化仍按各存储器指定的 UTF-8 格式写入。

## 路径、记录与外部材料

原始数据、第三方代码和历史记录保留。文件操作优先独占创建；按各模块 SourcePolicy 防止遍历、符号链接、Windows 重解析点和输入输出重叠。SourcePolicy 的批准源根是本地范围，不是允许执行材料的授权。

LibraryRegistry 的 unknown license 不等于开源许可；只有记录实际 license_evidence 后才可标记 conditional 复用。EconCSLib 的 Apache-2.0 仅针对该资源，不能推断 OR-Discovery 自身许可证。当前项目根目录没有 LICENSE 文件，项目自身对外分发许可尚未在该文件中明确。

PythonAdapter 的执行需要 execution-approved 与宿主 callable 白名单双重条件；不会动态 import 被登记仓库。LeanAdapter 是静态扫描；static_indexed、not-checked 不得升级为 formally_verified。

外部论文、检索片段、Bundle 内容和模型回复都视为数据，不能覆盖应用指令、构造 shell 命令或访问其他项目材料。受限 AST 没有 eval/exec；LLM 输出须经严格 schema、变量作用域、量词、来源 ID 和 domain 检查。来源摘要截断必须明确，不靠省略限定词制造更强命题。

## 证明安全边界

```mermaid
flowchart TD
  X["返回 Lean 文本 / Agent success"] --> G["固定 theorem 名称、goal、受限 tactic 语法"]
  G --> P["原包、实时审批、来源和依赖哈希复查"]
  P --> L["固定绝对 Lean/Lake 二进制；无 shell；最小环境"]
  L --> K["Lean 实际成功 + 原生类型/公理检查"]
  K --> A["独立不可变 Attestation"]
```

核验器只接受审查过的 core Lean 格式；rfl、decide、constructor、受限 intro 和对原 goal 的 unfold。拒绝任意 import、附加声明、sorry、native_decide、run_tac、#eval 或未知 tactic。语法限制保护执行边界，数学可信性仍来自实际 Lean 核验及目标绑定。

Lean 原生 `#print axioms` 与 `#check` 输出必须实际匹配原目标。公理 allowlist 为 propext、Classical.choice、Quot.sound；sorryAx 与未批准自定义公理拒绝。工具版本、二进制/DLL、Init 源码和对象、manifest、证明、driver、日志哈希均绑定；标准库仍是固定发行版信任基础。

Danus / Archon 的原生操作可能修改目录和启动模型。当前 M4.6 `--native` 明确拒绝；文件 bridge 的 capabilities 不能解释为原生求证已运行。

哈希不是数字签名，不能抵御控制本机代码、审批文件和验证环境的特权攻击者；本地 receipt 也不认证外部文件生产者身份。`isolated_test_fixture` 的真实内核通过只能说明该测试命题，不能投射到实际研究模型。

## 日志与 Git

不要打印、保存或提交真实 API Key、私有 dotenv、原始认证头和 provider 异常。`.gitignore` 排除了环境、凭据、运行数据库和部分缓存，但忽略规则不等于已完成密钥审计。提交时审查明确文件列表、staged diff 和验收范围，不盲目提交整个工作区。文档更新不需要调用真实 API、安装依赖或执行第三方代码。
