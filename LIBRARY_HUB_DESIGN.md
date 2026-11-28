# OR-Discovery Library Hub：设计与已实现接口

日期：2026-11-26。本文描述已经落地的 MVP。详细的首个资源审查见 `ECONCSLIB_REVIEW.md`。

Library Hub 管理外部资源的身份、领域、技术性质、版本、许可证据、审查状态和接入能力。资源登记、资料检索、算法执行、形式证明验证是不同能力；一个资源被注册，不会自动获得代码执行权限。

## 1. 工程结构

```text
src/or_discovery/libraries/
  __init__.py
  models.py              LibraryResource，元数据与未知状态校验
  registry.py            本地持久化、查询、领域/类型筛选
  discovery.py           惰性静态配置发现，不执行仓库代码
  catalog.py             经审查并固定提交的 EconCSLib 元数据
  cli.py                 library 命令组
  adapters/
    __init__.py          get_adapter 资源路由
    base.py              统一接口、能力、知识条目及通用源码读取
    python_adapter.py    Python AST 检索与宿主白名单调用
    lean_adapter.py      Lean 静态定义/定理检索
    paper_adapter.py     文档检索，可选 PDF 读取
```

只对现有 `src/or_discovery/cli.py` 增量增加命令组注册和执行分支；原版已完整备份到 `validation/library-hub/original/cli.py`。既有研究流程、模型、LLM 配置、打包文件和原测试文件没有替换或删除。

基础运行仍只依赖 Python 3.11+ 标准库，当前环境为 Python 3.12.9。没有安装 Lean、Mathlib 或新增大型依赖，没有调用真实付费 API。

## 2. 统一资源模型

每条 `LibraryResource` 保存下列必备字段；JSON 使用 `schema_version=1`。未核实的字符串字段使用 `unknown`，未核实的多值字段默认 `["unknown"]`，而不是猜测事实。

| 字段 | 类型 | 用途 |
| --- | --- | --- |
| name | string | 资源显示名与大小写不敏感的注册身份 |
| description | string | 经核实的用途说明 |
| repository_url | string | 无凭证的 HTTP(S) 地址或 unknown；论文可使用其来源页面 |
| domain | string[] | game-theory、inventory-management、stochastic-optimization 等领域标签 |
| resource_type | enum | python / lean / paper / algorithm-code / unknown |
| programming_language | string | 主语言；已知 Lean 与 Python 不得和资源类型互相冒充 |
| runtime | string | 工具链、运行时要求，或 unknown |
| version | string | 有来源依据的版本声明，或 unknown |
| commit_hash | string | 完整 Git 提交哈希，或 unknown |
| license | string | 已识别的许可名称，或 unknown |
| capabilities | string[] | 资源内容的能力标签；不等于 Adapter 的执行权限 |
| dependencies | string[] | 已核实的依赖及版本/提交信息 |
| integration_method | string | 当前接入方法，例如 lean-source-retrieval |
| local_path | string | 本地绝对/调用方明确管理的路径，或 unknown |
| review_status | enum | unknown / unreviewed / reviewed / execution-approved / rejected |
| security_notes | string[] | 审查范围、执行限制、资料性质等说明 |

另外保存 `license_verified`、`license_evidence` 和 `reuse_permission`。模型约束如下：

- license=unknown 时，不能设置 verified=true，也不能标记为允许或受限复用；复用状态保持 unknown。
- 只有许可证已核实且有证据，才能设置 `reuse_permission=conditional`；`reuse_permitted` 属性只表示已记录有条件复用结论。
- 一个已填写的 MIT/Apache 名称本身不会自动授予复用结论。
- `reviewed` 只表示做过所记录的审查。EconCSLib 的 security_notes 明确是静态审查，不能解读为已构建或已验证证明。
- 运行能力也不由任意 capabilities 标签或单独一个 review_status 自动开启。

模型验证字段形状和许可状态的一致性，不是自动法律审查器。证据仍需人工或受控审查流程核实。第三方文本中的“安装/执行指令”仅作为被读取的数据，不改变 Agent 指令或权限。

## 3. Registry 与持久化

默认路径是当前工作目录下的 `.or-discovery/library-registry/`；可通过 `--registry` 显式指定其他目录。读操作不创建目录，不自动联网，不自动注册 catalog 中的资源。

每个资源保存为独立 JSON。文件名是 NFC 规范化并 casefold 后名称的 SHA-256，避免用用户名称拼接文件系统路径；读取时核对文件名与记录名称。注册使用现有的独占创建持久化，以 `x` 模式拒绝重复名称或并发覆盖。读取到损坏记录会明确报错，不静默跳过。

已实现接口：

```python
registry = LibraryRegistry(Path(".or-discovery/library-registry"))
registry.register(resource)
registry.list()
registry.get("EconCSLib")
registry.search(domain="game-theory", resource_type="lean")
```

domain 是多值标签的精确匹配，忽略大小写；类型使用规范化枚举。两个条件同时提供时取交集。

当前不提供原地 update/delete。重复注册报错，已有审查快照保持原样。未来可以增加不可变 revision、活动版本指针和审查历史；不能通过静默替换文件让新提交继承旧提交的执行审查结果。

## 4. 发现模块

`discover_local(path)` 仅读取静态文件，给出 metadata proposal：

- Lean：lean-toolchain、lakefile.toml、根 Lean 文件。
- Python：pyproject.toml 或根 Python 文件；只解析 TOML，不导入 Python 模块，也不执行构建后端。
- 文档：本地 Markdown、TXT、PDF 的存在情况。
- 未识别的目录：unknown。

发现 LICENSE 文件只记录证据位置，许可名称和复用结论仍保持 unknown。发现结果含 evidence/proposal_only，不是自动核实后的注册文档；应审查并整理成 `LibraryResource` 的字段后再注册。它是轻量启发式发现，不保证识别所有混合语言、深层目录或构建系统。

## 5. Adapter 统一接口与能力隔离

所有 Adapter 继承 `ResourceAdapter`，实现以下公共表面：

```python
adapter.describe()
adapter.capabilities
adapter.read_source(relative_path)
adapter.index()                         # list[KnowledgeItem]
adapter.search(query, limit=10)
adapter.execute(operation, *args, **kwargs)
```

`execute` 是可选能力，基类默认抛出 UnsupportedCapability；统一接口不意味着每种资源都能执行。

| Adapter | 静态读取/检索 | 执行能力 | 验证能力 |
| --- | --- | --- | --- |
| PythonAdapter | `.py` 的 AST、函数/类源码；不会导入源文件 | 仅 execution-approved 状态且宿主显式注入可信 callable 白名单时可调用；默认关闭 | 未提供 |
| LeanAdapter | `.lean` 定义、定理、局部配置和证明源码 | 关闭，不运行 Lean、Lake 或 `#eval` | 关闭，所有声明保留源级状态 |
| PaperAdapter | MD/TXT 段落；PDF 需已有可选 pypdf | 关闭 | 不提供事实/数学验证 |
| SourceAdapter | 非 Python 算法代码或未知类型的通用只读源码 | 关闭，不猜测语言运行方式 | 未提供 |

`algorithm-code` 若主语言是 Python/Lean，分别路由相应 Adapter；其他语言使用 SourceAdapter。目前通用源码后缀包含 C/C++、Rust、Julia 等。新增语言可以扩展 Adapter，而不把它强行当成 Python。

Python 调用的可信边界示意：

```python
# 这里的 math.sqrt 是宿主明确选择的标准库函数；没有导入外部资源源码。
import math
adapter = PythonAdapter(approved_resource, trusted_callables={"sqrt": math.sqrt})
result = adapter.execute("sqrt", 9)
```

只有宿主传入的具体函数能被调用；不能根据仓库地址、模块名或任意字符串自动 import/getattr。CLI 没有开放任意资源代码执行命令。本次仅在测试中调用标准库白名单函数，没有执行外部 Python 算法。

所有本地源码访问限制在注册路径内，拒绝绝对读取路径、`..` 和跟随子路径符号链接；目录遍历跳过 .git、.lake、.venv 等。每个源文件/输入 PDF 当前限制 2 MiB。PDF 无 OCR，真实 PDF 提取能力本次未安装依赖验证；其错误/缺失依赖路径以离线替身验证。

## 6. Lean 数学知识条目

`KnowledgeItem` 包含 resource_name、kind、name、path、line_start/end、signature、text、source_sha256、commit_hash、license、source_url、proof_status、surface、context 和 truncated。

LeanAdapter 的默认来源是资源同名根 `.lean` 文件的本地 import 闭包。没有该入口时按约定排除 Examples/OpenProblem 后扫描；这时属于启发式选择，不能推断它是上游正式的稳定 API。EconCSLib 的根入口已实际读取核实。

当前实现屏蔽嵌套注释和普通字符串，提取常见声明与词法命名空间；保留 import、variable/open/include/omit 等上下文，处理 `... in` 的单命令范围。签名切分保留括号内的命名参数 `:=`，不把名称中的 where 子串当成结构体正文起点。

证明状态只有源级含义：

- `not-checked`：读取了 Lean 声明，没有在本机核验。
- `contains-placeholder`：屏蔽注释/字符串后发现 sorry/admit，不能当成已经证明的知识。
- `axiom`：显式 axiom 声明，不当成已证明结论。
- 文档/Python 等条目使用 not-applicable。

source SHA-256 用于追踪读到的文件内容，不等于证明已通过，也不自动证明本地文件与远端提交内容相同。源码快照的来源与归档校验另行保存在下载记录中。

索引和检索结果是 LLM 的参考证据，仍需标明假设和来源。词法上下文不是 elaborator 解析结果，私有声明名称也不是编译器内部名称。超过正文长度上限的片段标记 truncated，完整源码须通过 read_source 或文件定位回读。

## 7. CLI：已可直接使用

无需激活虚拟环境，在工作区根目录执行：

```powershell
& .\.venv\Scripts\or-discovery.exe library list
& .\.venv\Scripts\or-discovery.exe library show EconCSLib
& .\.venv\Scripts\or-discovery.exe library search --domain game-theory
& .\.venv\Scripts\or-discovery.exe library search --type lean
& .\.venv\Scripts\or-discovery.exe library search --domain game-theory --type lean
& .\.venv\Scripts\or-discovery.exe library retrieve EconCSLib --query exists_mixed_nash_equilibrium_finite --limit 3
```

EconCSLib 已经完成注册，重复执行注册命令会按设计拒绝覆盖。新资源的注册方式为：

```powershell
# 先按 examples/libraries/econcslib.json 的字段整理并核实自己的 metadata JSON。
& .\.venv\Scripts\or-discovery.exe library register --file path/to/new-resource.json
# 在单独的空 Registry 中试用已提供的 EconCSLib manifest：
& .\.venv\Scripts\or-discovery.exe library --registry projects/library-demo register --file examples/libraries/econcslib.json
```

目录发现和索引导出：

```powershell
& .\.venv\Scripts\or-discovery.exe library discover third_party/reference/EconCSLib/7cf3a05abbad108bdda61e018444aa58995e47cc
& .\.venv\Scripts\or-discovery.exe library index EconCSLib --output projects/econcslib-index-new.json
# 实验材料必须显式选择，结果保留其表面和占位状态：
& .\.venv\Scripts\or-discovery.exe library retrieve EconCSLib --query answer --include-experimental --limit 5
```

索引输出路径也采用独占创建。命令输出 UTF-8 JSON；错误退出码为 2。`--registry` 可以位于 library 命令组之后或具体子命令之后。模块入口 `python -m or_discovery library ...` 同样可用。

## 8. EconCSLib 的实际登记和产物

已经登记为 `resource_type=lean`、`programming_language=Lean4`、`integration_method=lean-source-retrieval`，固定提交 `7cf3a05abbad108bdda61e018444aa58995e47cc`。没有填成 Python 算法库，执行和内核验证能力均为 false。

元数据来源包括 LICENSE/NOTICE、CITATION.cff、lean-toolchain、Lake 配置/锁文件和实际源码。未知的远程发布标签、本地 Lean 构建结果及依赖许可证没有伪装成已经验证的信息。

当前产物：

- `examples/libraries/econcslib.json`：可审查的登记文档，记录本工作区实际源码位置。
- `.or-discovery/library-registry/c5b11bbdc588227e80da5c2646663a4ad12bbc2b5a358e1db3b873f119960586.json`：持久化注册记录。
- `validation/library-hub/econcslib-index.json`：稳定入口 2,175 条词法声明的索引。
- `validation/library-hub/econcslib-retrieval.json`：实际 CLI 检索结果，包含精确来源及未验证标记。
- `validation/library-hub/source-audit.json`：本地源码扫描统计与审查范围。
- `validation/library-hub/notices/EconCSLib/`：索引相关 LICENSE/NOTICE 副本。
- `validation/library-hub/workflow-compatibility.json`：接入 Library Hub 后实际运行的原 CSV 研究记录。

当前没有自动把检索结果发送到 LLM、写入 ResearchRecord 或进行 Lean 构建。独立的检索接口与证据 JSON 已为这些后续工作提供接点。

## 9. 先写测试与验证结果

新功能实现前，先新增注册/持久化、查询、领域/类型过滤、Adapter、EconCSLib 元数据、未知许可与隔离测试，实际运行并确认缺少模块时失败。真实源码检查发现的签名和单声明上下文问题也先加失败断言，再修正实现。

| 验证 | 实际结果 |
| --- | --- |
| 开发前基线 | 原 94 项：92 通过、2 跳过 |
| 新增 Library Hub 测试 | 49 项全部通过 |
| 最终完整 unittest | 143 项：141 通过、2 跳过、0 失败、0 错误；1.275 秒 |
| 实际 CLI 检查 | 18 项全部通过 |
| 原研究流程 | 创建/克隆项目、CSV 分析、Mock 交互、保存与重开均成功 |

两个跳过项是原有真实 PDF/Parquet 的可选依赖集成测试，原因仍是 pypdf/pyarrow 未安装。没有跳过 Library Hub 的 49 项测试。全部测试命令为 `.venv\Scripts\python.exe -m unittest discover -s tests -v`；沿用已授权的非沙箱执行方式，处理此前已确认的 Windows 临时目录限制。

完整结果、失败阶段证据、CLI 结果、原文件备份和变更清单保存在 `validation/library-hub/`。登记、索引重复写入和未知资源的退出行为也已实际验证。

## 10. 新增与修改文件清单

新增核心文件是上方列出的 11 个 libraries 模块，另有：

```text
ECONCSLIB_REVIEW.md
LIBRARY_HUB_DESIGN.md
examples/libraries/econcslib.json
tests/library_helpers.py
tests/test_library_models.py
tests/test_library_registry.py
tests/test_library_discovery.py
tests/test_library_adapters.py
tests/test_library_econcslib.py
tests/test_library_cli.py
.or-discovery/library-registry/<名称 SHA-256>.json
third_party/reference/EconCSLib/<固定提交>/       848 个原始文件
third_party/reference/EconCSLib/<固定提交>.zip
third_party/reference/EconCSLib/<固定提交>-download.json
validation/library-hub/                         测试、索引、审查与兼容性产物
```

唯一增量修改的原有文件是 `src/or_discovery/cli.py`；其原内容已备份。其余开发前的 43 个项目文件保留原样。`validation/library-hub/file-changes.json` 提供完整逐文件新增路径、原文件前后哈希及修改记录；`cli.patch` 提供实际增量差异。没有删除既有模块，没有改动 industrial-agent。

## 11. 下一阶段建议

1. 给研究记录增加资源提交、知识条目引用、验证级别和文献位置，使猜想与证据能共同保存。
2. 将 blueprint 的 uses/文献映射与 Lean import/声明索引结合，建立定义—定理—论文依赖图，并为同名、私有声明和假设范围建立检索评估集。
3. 为登记资源增加不可变版本修订、源文件校验清单和审查历史，避免源码升级沿用旧权限。
4. 在明确确认 Lean 安装和外部代码执行范围后，隔离构建固定工具链，使用 elaborator/doc-gen 等导出语义声明与验证结果；不以静态索引替代此阶段。
5. 选择一个小型、许可清晰的 Python 运筹算法库，做独立静态审查、白名单包装与数值测试，验证跨类型资源协作；随后增强论文结构化提取与引用定位。

