# 完整 CLI 命令参考

[文档索引](README.md) · [Windows 手册](windows-user-guide.md) · [数据契约](data-contracts.md)

本参考由当前源码的 argparse 解析器生成；包含 11 个模块入口和 106 个命令路径（计入父命令及 ask/continue、history/show 等别名）。每个路径均另外以真实 `python -m ... --help` 执行检查。帮助及参数元数据表列出精确的位置参数、必选项、枚举、默认值和互斥形式；这不等于所有具有副作用的命令都在文档任务中实际执行。

## 入口与参数位置

在项目根目录，以 PowerShell `& .\.venv\Scripts\python.exe -m <模块> ...` 调用。唯一安装的 console script 是 `or-discovery`，等价根 `or_discovery`；其他阶段使用模块入口，不能凭空写成根子命令。

| 入口 | 用途 |
| --- | --- |
| or_discovery / or-discovery | 项目、导入、LLM、Library Hub、Agent、KG |
| or_discovery.research | 兼容旧单次 CSV run/show |
| or_discovery.experiments | DP 单次、网格、复现、比较、导出、关联 |
| or_discovery.discovery | 实际点性质、动作集合、反例、敏感性、报告 |
| or_discovery.conjectures | evidence inspect-report/close/verify；patterns mine |
| or_discovery.conjectures.generation | 离线 Mock 候选 run/show/runs |
| or_discovery.conjectures.review | 新 review 库迁移、Critic、人工 decide、show |
| or_discovery.conjectures.search | Phase 4A run/verify/show |
| or_discovery.conjectures.refine | Phase 4B run/analyze/show/verify |
| or_discovery.proof_preparation | 门禁、IR/包、dry-run handoff、Lean verify、Attestation |
| or_discovery.proof_execution | M4.6 capabilities/dispatch/receive/collect/run |

根入口 `--env-file` 放在 `agent`、`llm` 等子命令前；research/proof_execution 各自的 --env-file 也放在子命令前。`agent --memory`、`library --registry`、`graph --db` 应放在对应 group 后；这些配置也有源码保留的子命令隐藏复写参数。experiments/discovery 的 --root 等根选项也允许其保留的隐藏复写形式。下面隐藏参数表会明确列出，不把它误当成帮助遗漏的实现能力。

所有写入命令需明确新文件/新目录或追加记录身份，禁止覆盖已有记录。引用 ID、哈希、批准来源及复杂 JSON 需要来自真实产物，帮助能被调用不表示任意参数组合都合法。生成和修订默认 Mock，反例搜索为数值证据。

## 退出码

大部分根、CSV、实验、发现、猜想入口：0 为操作成功，2 为无效/过期输入、输出冲突或未完成结果；在模式特有状态下应同时读 JSON。argparse 帮助为 0，语法错误为 2。

| 入口 | 特殊返回码 |
| --- | --- |
| proof_preparation | 3=readiness 非 ready；4=原生后端 unsupported；5=核验未通过；2=输入/路径异常 |
| proof_execution | 3=waiting_for_proof（dispatch 正常发布也返回 3）；4=请求 native 被拒绝；5=返回拒绝/失效/核验失败；2=输入/输出冲突 |

proof_execution 的 capabilities 返回 native_execution_supported=false；`--native` 不执行真实 Agent。M4.5 handoff 默认 dry_run=true 且没有关闭 dry-run 的命令开关；它不等同于 M4.6 自动文件接收。

## 源码提取的完整命令帮助

下面 `text` 围栏是实际解析器帮助，不是可直接执行的 PowerShell 脚本。把其命令替换为 `.venv` Python 调用并填入真实参数；方括号是帮助语法，不要逐字当参数。互斥组和父命令的全局选项应结合对应父级帮助阅读。

参数表中 `nargs=None` 是 argparse 的常规单值行为（不是输入字符串 None）；0 为无值开关，`?` 为可选一个，`+` 为至少一个。可重复选项还以 append 动作表示。标为“必须提供”的参数不能用默认 null 省略；其他 null 只表示解析器的缺省值，是否接受仍由业务校验决定。


### 入口 or_discovery

[对应源码](../src/or_discovery/cli.py) + 上述参数位置约定。

#### or_discovery（根帮助）

```text
usage: or-discovery [-h] [--version] [--env-file ENV_FILE]
                    {library,agent,graph,doctor,llm,project,import} ...

OR-Discovery MVP: projects, datasets and LLMs

positional arguments:
  {library,agent,graph,doctor,llm,project,import}
    library             register, inspect and retrieve external research
                        resources
    agent               multi-turn project research, memory and answer review
    graph               project-scoped SQLite research evidence graph; edges
                        are not proofs
    doctor              show Python, safe configuration and optional
                        dependency status
    llm                 request a text completion (Mock by default)
    project             create or inspect a project manifest
    import              inspect CSV, PDF or Parquet and emit an asset manifest

options:
  -h, --help            show this help message and exit
  --version             show program's version number and exit
  --env-file ENV_FILE   dotenv path (default: .env in current directory)
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--version` | 版本退出 | 否 | `0` | 不设置；沿用父值（若有） | — |
| `--env-file` | Path | 否 | `None` | ".env" | — |

#### or_discovery library

```text
usage: or-discovery library [-h] [--registry REGISTRY]
                            {list,show,search,register,discover,retrieve,index}
                            ...

positional arguments:
  {list,show,search,register,discover,retrieve,index}
    list                list registered resources
    show                show metadata and license review status
    search              filter resource metadata by domain and type
    register            register an explicit JSON metadata file without
                        installing code
    discover            propose local metadata through static file inspection
    retrieve            retrieve local source/document excerpts by keyword
    index               export a NEW provenance-bearing source index JSON

options:
  -h, --help            show this help message and exit
  --registry REGISTRY   local immutable registry directory
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--registry` | Path | 否 | `None` | ".or-discovery\\library-registry" | — |

#### or_discovery library list

```text
usage: or-discovery library list [-h]

options:
  -h, --help  show this help message and exit
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--registry` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--registry` → `registry`。

#### or_discovery library show

```text
usage: or-discovery library show [-h] name

positional arguments:
  name

options:
  -h, --help  show this help message and exit
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `name` | 文本 | 是 | `None` | 必须提供 | — |
| `--registry` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--registry` → `registry`。

#### or_discovery library search

```text
usage: or-discovery library search [-h] [--domain DOMAIN]
                                   [--type {unknown,python,lean,paper,algorithm-code}]

options:
  -h, --help            show this help message and exit
  --domain DOMAIN
  --type {unknown,python,lean,paper,algorithm-code}
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--domain` | 文本 | 否 | `None` | null | — |
| `--type` | 文本 | 否 | `None` | null | ["unknown", "python", "lean", "paper", "algorithm-code"] |
| `--registry` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--registry` → `registry`。

#### or_discovery library register

```text
usage: or-discovery library register [-h] --file FILE

options:
  -h, --help   show this help message and exit
  --file FILE
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--file` | Path | 是 | `None` | 必须提供 | — |
| `--registry` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--registry` → `registry`。

#### or_discovery library discover

```text
usage: or-discovery library discover [-h] path

positional arguments:
  path

options:
  -h, --help  show this help message and exit
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `path` | Path | 是 | `None` | 必须提供 | — |
| `--registry` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--registry` → `registry`。

#### or_discovery library retrieve

```text
usage: or-discovery library retrieve [-h] --query QUERY [--limit LIMIT]
                                     [--include-experimental]
                                     name

positional arguments:
  name

options:
  -h, --help            show this help message and exit
  --query QUERY
  --limit LIMIT
  --include-experimental
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `name` | 文本 | 是 | `None` | 必须提供 | — |
| `--query` | 文本 | 是 | `None` | 必须提供 | — |
| `--limit` | int | 否 | `None` | 10 | — |
| `--include-experimental` | 布尔开关 | 否 | `0` | false | — |
| `--registry` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--registry` → `registry`。

#### or_discovery library index

```text
usage: or-discovery library index [-h] --output OUTPUT
                                  [--include-experimental]
                                  name

positional arguments:
  name

options:
  -h, --help            show this help message and exit
  --output OUTPUT
  --include-experimental
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `name` | 文本 | 是 | `None` | 必须提供 | — |
| `--output` | Path | 是 | `None` | 必须提供 | — |
| `--include-experimental` | 布尔开关 | 否 | `0` | false | — |
| `--registry` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--registry` → `registry`。

#### or_discovery agent

```text
usage: or-discovery agent [-h] [--memory MEMORY]
                          {create,ask,continue,history,show,sessions,experiment-add,experiments,experiment-show}
                          ...

positional arguments:
  {create,ask,continue,history,show,sessions,experiment-add,experiments,experiment-show}
    create              create an immutable project session and material
                        associations
    ask (continue)      ask or continue a saved session
    history (show)      show turns including stored critiques and failures
    sessions            list sessions, optionally restricted to a project
    experiment-add      save structured experiment metadata; does not execute
                        code
    experiments         list experiments associated with the session
    experiment-show     read one saved experiment

options:
  -h, --help            show this help message and exit
  --memory MEMORY
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--memory` | Path | 否 | `None` | ".or-discovery\\research-memory" | — |

#### or_discovery agent create

```text
usage: or-discovery agent create [-h] --project PROJECT [--paper PAPER]
                                 [--research-record RESEARCH_RECORD]
                                 [--library LIBRARY]
                                 [--library-query LIBRARY_QUERY]
                                 [--registry REGISTRY]

options:
  -h, --help            show this help message and exit
  --project PROJECT
  --paper PAPER
  --research-record RESEARCH_RECORD
  --library LIBRARY
  --library-query LIBRARY_QUERY
                        saved keyword query for the selected libraries;
                        otherwise use each question
  --registry REGISTRY
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--project` | Path | 是 | `None` | 必须提供 | — |
| `--paper` | Path | 否 | `None` | [] | — |
| `--research-record` | Path | 否 | `None` | [] | — |
| `--library` | 可重复文本 | 否 | `None` | [] | — |
| `--library-query` | 文本 | 否 | `None` | "" | — |
| `--registry` | Path | 否 | `None` | ".or-discovery\\library-registry" | — |
| `--memory` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--memory` → `memory`。

#### or_discovery agent ask

```text
usage: or-discovery agent ask [-h] --question QUESTION
                              [--project-id PROJECT_ID]
                              [--max-context-chars MAX_CONTEXT_CHARS]
                              [--max-source-chars MAX_SOURCE_CHARS]
                              [--max-history-turns MAX_HISTORY_TURNS]
                              session_id

positional arguments:
  session_id

options:
  -h, --help            show this help message and exit
  --question QUESTION
  --project-id PROJECT_ID
                        optional expected project identity
  --max-context-chars MAX_CONTEXT_CHARS
  --max-source-chars MAX_SOURCE_CHARS
  --max-history-turns MAX_HISTORY_TURNS
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `session_id` | 文本 | 是 | `None` | 必须提供 | — |
| `--question` | 文本 | 是 | `None` | 必须提供 | — |
| `--project-id` | 文本 | 否 | `None` | null | — |
| `--max-context-chars` | int | 否 | `None` | 24000 | — |
| `--max-source-chars` | int | 否 | `None` | 6000 | — |
| `--max-history-turns` | int | 否 | `None` | 8 | — |
| `--memory` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--memory` → `memory`。

#### or_discovery agent continue

```text
usage: or-discovery agent ask [-h] --question QUESTION
                              [--project-id PROJECT_ID]
                              [--max-context-chars MAX_CONTEXT_CHARS]
                              [--max-source-chars MAX_SOURCE_CHARS]
                              [--max-history-turns MAX_HISTORY_TURNS]
                              session_id

positional arguments:
  session_id

options:
  -h, --help            show this help message and exit
  --question QUESTION
  --project-id PROJECT_ID
                        optional expected project identity
  --max-context-chars MAX_CONTEXT_CHARS
  --max-source-chars MAX_SOURCE_CHARS
  --max-history-turns MAX_HISTORY_TURNS
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `session_id` | 文本 | 是 | `None` | 必须提供 | — |
| `--question` | 文本 | 是 | `None` | 必须提供 | — |
| `--project-id` | 文本 | 否 | `None` | null | — |
| `--max-context-chars` | int | 否 | `None` | 24000 | — |
| `--max-source-chars` | int | 否 | `None` | 6000 | — |
| `--max-history-turns` | int | 否 | `None` | 8 | — |
| `--memory` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--memory` → `memory`。

#### or_discovery agent history

```text
usage: or-discovery agent history [-h] [--project-id PROJECT_ID] session_id

positional arguments:
  session_id

options:
  -h, --help            show this help message and exit
  --project-id PROJECT_ID
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `session_id` | 文本 | 是 | `None` | 必须提供 | — |
| `--project-id` | 文本 | 否 | `None` | null | — |
| `--memory` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--memory` → `memory`。

#### or_discovery agent show

```text
usage: or-discovery agent history [-h] [--project-id PROJECT_ID] session_id

positional arguments:
  session_id

options:
  -h, --help            show this help message and exit
  --project-id PROJECT_ID
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `session_id` | 文本 | 是 | `None` | 必须提供 | — |
| `--project-id` | 文本 | 否 | `None` | null | — |
| `--memory` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--memory` → `memory`。

#### or_discovery agent sessions

```text
usage: or-discovery agent sessions [-h] [--project-id PROJECT_ID]

options:
  -h, --help            show this help message and exit
  --project-id PROJECT_ID
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--project-id` | 文本 | 否 | `None` | null | — |
| `--memory` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--memory` → `memory`。

#### or_discovery agent experiment-add

```text
usage: or-discovery agent experiment-add [-h] --file FILE session_id

positional arguments:
  session_id

options:
  -h, --help   show this help message and exit
  --file FILE
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `session_id` | 文本 | 是 | `None` | 必须提供 | — |
| `--file` | Path | 是 | `None` | 必须提供 | — |
| `--memory` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--memory` → `memory`。

#### or_discovery agent experiments

```text
usage: or-discovery agent experiments [-h] session_id

positional arguments:
  session_id

options:
  -h, --help  show this help message and exit
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `session_id` | 文本 | 是 | `None` | 必须提供 | — |
| `--memory` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--memory` → `memory`。

#### or_discovery agent experiment-show

```text
usage: or-discovery agent experiment-show [-h] session_id experiment_id

positional arguments:
  session_id
  experiment_id

options:
  -h, --help     show this help message and exit
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `session_id` | 文本 | 是 | `None` | 必须提供 | — |
| `experiment_id` | 文本 | 是 | `None` | 必须提供 | — |
| `--memory` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--memory` → `memory`。

#### or_discovery graph

```text
usage: or-discovery graph [-h] [--db DB]
                          {init,stats,list,search,show,neighbors,path,import-library,snapshots,check-snapshot,add-node,add-edge,ask}
                          ...

positional arguments:
  {init,stats,list,search,show,neighbors,path,import-library,snapshots,check-snapshot,add-node,add-edge,ask}
    init                create a NEW graph database
    stats               count records and evidence categories for one project
    list                list or filter bounded node results
    search              list or filter bounded node results
    show                show a node, optionally query its explicit typed links
    neighbors           bounded sourced relationships and adjacent nodes
    path                bounded simple paths; associations do not prove
                        conclusions
    import-library      pin an actual Lean index and link it to a project
    snapshots           inspect immutable project/resource versions
    check-snapshot      check pinned source hashes, index and registry
                        metadata
    add-node            append explicit sourced JSON; no automatic evidence
                        promotion
    add-edge            append explicit sourced JSON; no automatic evidence
                        promotion
    ask                 use the frozen ResearchAgent with optional graph
                        context and critic

options:
  -h, --help            show this help message and exit
  --db DB
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--db` | Path | 否 | `None` | ".or-discovery\\knowledge.sqlite3" | — |

#### or_discovery graph init

```text
usage: or-discovery graph init [-h]

options:
  -h, --help  show this help message and exit
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--db` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--db` → `db`。

#### or_discovery graph stats

```text
usage: or-discovery graph stats [-h] --project-id PROJECT_ID

options:
  -h, --help            show this help message and exit
  --project-id PROJECT_ID
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--project-id` | 文本 | 是 | `None` | 必须提供 | — |
| `--db` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--db` → `db`。

#### or_discovery graph list

```text
usage: or-discovery graph list [-h] --project-id PROJECT_ID
                               [--type {ResearchQuestion,MathematicalModel,Definition,Theorem,Algorithm,Paper,Library,Experiment,Conjecture}]
                               [--domain DOMAIN] [--limit LIMIT]
                               [--offset OFFSET]

options:
  -h, --help            show this help message and exit
  --project-id PROJECT_ID
  --type {ResearchQuestion,MathematicalModel,Definition,Theorem,Algorithm,Paper,Library,Experiment,Conjecture}
  --domain DOMAIN
  --limit LIMIT
  --offset OFFSET
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--project-id` | 文本 | 是 | `None` | 必须提供 | — |
| `--type` | 文本 | 否 | `None` | null | ["ResearchQuestion", "MathematicalModel", "Definition", "Theorem", "Algorithm", "Paper", "Library", "Experiment", "Conjecture"] |
| `--domain` | 文本 | 否 | `None` | null | — |
| `--limit` | int | 否 | `None` | 20 | — |
| `--offset` | int | 否 | `None` | 0 | — |
| `--db` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--db` → `db`。

#### or_discovery graph search

```text
usage: or-discovery graph search [-h] --project-id PROJECT_ID
                                 [--type {ResearchQuestion,MathematicalModel,Definition,Theorem,Algorithm,Paper,Library,Experiment,Conjecture}]
                                 [--domain DOMAIN] [--limit LIMIT]
                                 [--offset OFFSET] [--keyword KEYWORD]

options:
  -h, --help            show this help message and exit
  --project-id PROJECT_ID
  --type {ResearchQuestion,MathematicalModel,Definition,Theorem,Algorithm,Paper,Library,Experiment,Conjecture}
  --domain DOMAIN
  --limit LIMIT
  --offset OFFSET
  --keyword KEYWORD, --query KEYWORD
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--project-id` | 文本 | 是 | `None` | 必须提供 | — |
| `--type` | 文本 | 否 | `None` | null | ["ResearchQuestion", "MathematicalModel", "Definition", "Theorem", "Algorithm", "Paper", "Library", "Experiment", "Conjecture"] |
| `--domain` | 文本 | 否 | `None` | null | — |
| `--limit` | int | 否 | `None` | 20 | — |
| `--offset` | int | 否 | `None` | 0 | — |
| `--keyword, --query` | 文本 | 否 | `None` | null | — |
| `--db` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--db` → `db`。

#### or_discovery graph show

```text
usage: or-discovery graph show [-h] --project-id PROJECT_ID
                               [--related {definitions,papers,conjectures}]
                               [--limit LIMIT]
                               node_id

positional arguments:
  node_id

options:
  -h, --help            show this help message and exit
  --project-id PROJECT_ID
  --related {definitions,papers,conjectures}
  --limit LIMIT
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--project-id` | 文本 | 是 | `None` | 必须提供 | — |
| `node_id` | 文本 | 是 | `None` | 必须提供 | — |
| `--related` | 文本 | 否 | `None` | null | ["definitions", "papers", "conjectures"] |
| `--limit` | int | 否 | `None` | 20 | — |
| `--db` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--db` → `db`。

#### or_discovery graph neighbors

```text
usage: or-discovery graph neighbors [-h] --project-id PROJECT_ID
                                    [--relation {contains,imports,references,cites,related_to,tested_by,supports}]
                                    [--direction {in,out,both}]
                                    [--type {ResearchQuestion,MathematicalModel,Definition,Theorem,Algorithm,Paper,Library,Experiment,Conjecture}]
                                    [--limit LIMIT]
                                    node_id

positional arguments:
  node_id

options:
  -h, --help            show this help message and exit
  --project-id PROJECT_ID
  --relation {contains,imports,references,cites,related_to,tested_by,supports}
  --direction {in,out,both}
  --type {ResearchQuestion,MathematicalModel,Definition,Theorem,Algorithm,Paper,Library,Experiment,Conjecture}
  --limit LIMIT
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--project-id` | 文本 | 是 | `None` | 必须提供 | — |
| `node_id` | 文本 | 是 | `None` | 必须提供 | — |
| `--relation` | 文本 | 否 | `None` | null | ["contains", "imports", "references", "cites", "related_to", "tested_by", "supports"] |
| `--direction` | 文本 | 否 | `None` | "both" | ["in", "out", "both"] |
| `--type` | 文本 | 否 | `None` | null | ["ResearchQuestion", "MathematicalModel", "Definition", "Theorem", "Algorithm", "Paper", "Library", "Experiment", "Conjecture"] |
| `--limit` | int | 否 | `None` | 20 | — |
| `--db` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--db` → `db`。

#### or_discovery graph path

```text
usage: or-discovery graph path [-h] --project-id PROJECT_ID
                               [--max-depth MAX_DEPTH]
                               [--max-visited MAX_VISITED] [--limit LIMIT]
                               [--direction {in,out,both}]
                               start_id end_id

positional arguments:
  start_id
  end_id

options:
  -h, --help            show this help message and exit
  --project-id PROJECT_ID
  --max-depth MAX_DEPTH
  --max-visited MAX_VISITED
  --limit LIMIT
  --direction {in,out,both}
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--project-id` | 文本 | 是 | `None` | 必须提供 | — |
| `start_id` | 文本 | 是 | `None` | 必须提供 | — |
| `end_id` | 文本 | 是 | `None` | 必须提供 | — |
| `--max-depth` | int | 否 | `None` | 3 | — |
| `--max-visited` | int | 否 | `None` | 500 | — |
| `--limit` | int | 否 | `None` | 3 | — |
| `--direction` | 文本 | 否 | `None` | "both" | ["in", "out", "both"] |
| `--db` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--db` → `db`。

#### or_discovery graph import-library

```text
usage: or-discovery graph import-library [-h] --project PROJECT
                                         [--registry REGISTRY]
                                         [--index-file INDEX_FILE]
                                         name

positional arguments:
  name

options:
  -h, --help            show this help message and exit
  --project PROJECT
  --registry REGISTRY
  --index-file INDEX_FILE
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `name` | 文本 | 是 | `None` | 必须提供 | — |
| `--project` | Path | 是 | `None` | 必须提供 | — |
| `--registry` | Path | 否 | `None` | ".or-discovery\\library-registry" | — |
| `--index-file` | Path | 否 | `None` | null | — |
| `--db` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--db` → `db`。

#### or_discovery graph snapshots

```text
usage: or-discovery graph snapshots [-h] --project-id PROJECT_ID
                                    [--library-id LIBRARY_ID] [--limit LIMIT]

options:
  -h, --help            show this help message and exit
  --project-id PROJECT_ID
  --library-id LIBRARY_ID
  --limit LIMIT
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--project-id` | 文本 | 是 | `None` | 必须提供 | — |
| `--library-id` | 文本 | 否 | `None` | null | — |
| `--limit` | int | 否 | `None` | 20 | — |
| `--db` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--db` → `db`。

#### or_discovery graph check-snapshot

```text
usage: or-discovery graph check-snapshot [-h] --project-id PROJECT_ID
                                         [--registry REGISTRY]
                                         snapshot_id

positional arguments:
  snapshot_id

options:
  -h, --help            show this help message and exit
  --project-id PROJECT_ID
  --registry REGISTRY
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--project-id` | 文本 | 是 | `None` | 必须提供 | — |
| `snapshot_id` | 文本 | 是 | `None` | 必须提供 | — |
| `--registry` | Path | 否 | `None` | null | — |
| `--db` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--db` → `db`。

#### or_discovery graph add-node

```text
usage: or-discovery graph add-node [-h] --project-id PROJECT_ID --file FILE

options:
  -h, --help            show this help message and exit
  --project-id PROJECT_ID
  --file FILE
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--project-id` | 文本 | 是 | `None` | 必须提供 | — |
| `--file` | Path | 是 | `None` | 必须提供 | — |
| `--db` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--db` → `db`。

#### or_discovery graph add-edge

```text
usage: or-discovery graph add-edge [-h] --project-id PROJECT_ID --file FILE

options:
  -h, --help            show this help message and exit
  --project-id PROJECT_ID
  --file FILE
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--project-id` | 文本 | 是 | `None` | 必须提供 | — |
| `--file` | Path | 是 | `None` | 必须提供 | — |
| `--db` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--db` → `db`。

#### or_discovery graph ask

```text
usage: or-discovery graph ask [-h] [--memory MEMORY] --question QUESTION
                              [--project-id PROJECT_ID]
                              [--max-context-chars MAX_CONTEXT_CHARS]
                              [--max-source-chars MAX_SOURCE_CHARS]
                              [--max-history-turns MAX_HISTORY_TURNS]
                              [--graph-limit GRAPH_LIMIT]
                              [--graph-depth GRAPH_DEPTH]
                              [--graph-max-edges GRAPH_MAX_EDGES]
                              [--domain DOMAIN] [--snapshot SNAPSHOT]
                              [--no-graph]
                              session_id

positional arguments:
  session_id

options:
  -h, --help            show this help message and exit
  --memory MEMORY
  --question QUESTION
  --project-id PROJECT_ID
  --max-context-chars MAX_CONTEXT_CHARS
  --max-source-chars MAX_SOURCE_CHARS
  --max-history-turns MAX_HISTORY_TURNS
  --graph-limit GRAPH_LIMIT
  --graph-depth GRAPH_DEPTH
  --graph-max-edges GRAPH_MAX_EDGES
  --domain DOMAIN
  --snapshot SNAPSHOT
  --no-graph
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `session_id` | 文本 | 是 | `None` | 必须提供 | — |
| `--memory` | Path | 否 | `None` | ".or-discovery\\research-memory" | — |
| `--question` | 文本 | 是 | `None` | 必须提供 | — |
| `--project-id` | 文本 | 否 | `None` | null | — |
| `--max-context-chars` | int | 否 | `None` | 24000 | — |
| `--max-source-chars` | int | 否 | `None` | 6000 | — |
| `--max-history-turns` | int | 否 | `None` | 8 | — |
| `--graph-limit` | int | 否 | `None` | 8 | — |
| `--graph-depth` | int | 否 | `None` | 1 | — |
| `--graph-max-edges` | int | 否 | `None` | 16 | — |
| `--domain` | 文本 | 否 | `None` | null | — |
| `--snapshot` | 可重复文本 | 否 | `None` | [] | — |
| `--no-graph` | 布尔开关 | 否 | `0` | false | — |
| `--db` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--db` → `db`。

#### or_discovery doctor

```text
usage: or-discovery doctor [-h]

options:
  -h, --help  show this help message and exit
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |

#### or_discovery llm

```text
usage: or-discovery llm [-h] --prompt PROMPT [--system SYSTEM]

options:
  -h, --help       show this help message and exit
  --prompt PROMPT
  --system SYSTEM  optional system instruction
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--prompt` | 文本 | 是 | `None` | 必须提供 | — |
| `--system` | 文本 | 否 | `None` | null | — |

#### or_discovery project

```text
usage: or-discovery project [-h] {create,show} ...

positional arguments:
  {create,show}
    create       create a new project JSON; existing outputs are refused
    show         read a project manifest

options:
  -h, --help     show this help message and exit
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |

#### or_discovery project create

```text
usage: or-discovery project create [-h] [--description DESCRIPTION] --output
                                   OUTPUT
                                   name

positional arguments:
  name

options:
  -h, --help            show this help message and exit
  --description DESCRIPTION
  --output OUTPUT
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `name` | 文本 | 是 | `None` | 必须提供 | — |
| `--description` | 文本 | 否 | `None` | "" | — |
| `--output` | Path | 是 | `None` | 必须提供 | — |

#### or_discovery project show

```text
usage: or-discovery project show [-h] path

positional arguments:
  path

options:
  -h, --help  show this help message and exit
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `path` | Path | 是 | `None` | 必须提供 | — |

#### or_discovery import

```text
usage: or-discovery import [-h] [--name NAME] [--encoding ENCODING]
                           [--delimiter DELIMITER] [--project PROJECT]
                           [--output OUTPUT]
                           path

positional arguments:
  path

options:
  -h, --help            show this help message and exit
  --name NAME
  --encoding ENCODING   CSV text encoding
  --delimiter DELIMITER
                        CSV delimiter
  --project PROJECT     attach the asset to this input project
  --output OUTPUT       save to a NEW JSON file; otherwise only print JSON
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `path` | Path | 是 | `None` | 必须提供 | — |
| `--name` | 文本 | 否 | `None` | null | — |
| `--encoding` | 文本 | 否 | `None` | "utf-8-sig" | — |
| `--delimiter` | 文本 | 否 | `None` | "," | — |
| `--project` | Path | 否 | `None` | null | — |
| `--output` | Path | 否 | `None` | null | — |

### 入口 or_discovery.research

[对应源码](../src/or_discovery/research.py) + 上述参数位置约定。

#### or_discovery.research（根帮助）

```text
usage: python -m or_discovery.research [-h] [--version] [--env-file ENV_FILE]
                                       {run,show} ...

Run and inspect offline CSV research workflows

positional arguments:
  {run,show}
    run                import CSV, analyze all rows, call Mock and save one
                       research record
    show               read and validate a saved research record

options:
  -h, --help           show this help message and exit
  --version            show program's version number and exit
  --env-file ENV_FILE
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--version` | 版本退出 | 否 | `0` | 不设置；沿用父值（若有） | — |
| `--env-file` | Path | 否 | `None` | ".env" | — |

#### or_discovery.research run

```text
usage: python -m or_discovery.research run [-h] --question QUESTION --output
                                           OUTPUT
                                           [--project PROJECT | --project-name PROJECT_NAME]
                                           [--description DESCRIPTION]
                                           [--encoding ENCODING]
                                           [--delimiter DELIMITER]
                                           csv

positional arguments:
  csv

options:
  -h, --help            show this help message and exit
  --question QUESTION
  --output OUTPUT       NEW research record JSON file
  --project PROJECT     existing project manifest, read without modification
  --project-name PROJECT_NAME
                        name for a new project
  --description DESCRIPTION
  --encoding ENCODING
  --delimiter DELIMITER
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `csv` | Path | 是 | `None` | 必须提供 | — |
| `--question` | 文本 | 是 | `None` | 必须提供 | — |
| `--output` | Path | 是 | `None` | 必须提供 | — |
| `--project` | Path | 否 | `None` | null | — |
| `--project-name` | 文本 | 否 | `None` | null | — |
| `--description` | 文本 | 否 | `None` | "" | — |
| `--encoding` | 文本 | 否 | `None` | "utf-8-sig" | — |
| `--delimiter` | 文本 | 否 | `None` | "," | — |

#### or_discovery.research show

```text
usage: python -m or_discovery.research show [-h] path

positional arguments:
  path

options:
  -h, --help  show this help message and exit
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `path` | Path | 是 | `None` | 必须提供 | — |

### 入口 or_discovery.experiments

[对应源码](../src/or_discovery/experiments/cli.py) + 上述参数位置约定。

#### or_discovery.experiments（根帮助）

```text
usage: python -m or_discovery.experiments [-h] [--root ROOT]
                                          {run,batch,show,list,batch-show,reproduce,reproduce-batch,export,export-batch,compare,link}
                                          ...

M4 finite inventory DP and reproducible numerical experiments

positional arguments:
  {run,batch,show,list,batch-show,reproduce,reproduce-batch,export,export-batch,compare,link}
    run                 solve one explicit configuration and save a NEW
                        numerical record
    batch               validate and run a bounded Cartesian parameter grid
    link                explicitly append numerical evidence to Research
                        Memory and/or a chosen graph

options:
  -h, --help            show this help message and exit
  --root ROOT
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--root` | Path | 否 | `None` | ".or-discovery\\optimization-experiments" | — |

#### or_discovery.experiments run

```text
usage: python -m or_discovery.experiments run [-h] --config CONFIG
                                              [--experiment-id EXPERIMENT_ID]
                                              [--project PROJECT]
                                              [--solver-config SOLVER_CONFIG]
                                              [--seed SEED]

options:
  -h, --help            show this help message and exit
  --config CONFIG
  --experiment-id EXPERIMENT_ID
  --project PROJECT
  --solver-config SOLVER_CONFIG
  --seed SEED
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--config` | Path | 是 | `None` | 必须提供 | — |
| `--experiment-id` | 文本 | 否 | `None` | null | — |
| `--project` | Path | 否 | `None` | null | — |
| `--solver-config` | Path | 否 | `None` | null | — |
| `--seed` | int | 否 | `None` | null | — |
| `--root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--root` → `root`。

#### or_discovery.experiments batch

```text
usage: python -m or_discovery.experiments batch [-h] --base BASE --grid GRID
                                                [--max-runs MAX_RUNS]
                                                [--batch-id BATCH_ID]
                                                [--project PROJECT]
                                                [--solver-config SOLVER_CONFIG]
                                                [--seed SEED]

options:
  -h, --help            show this help message and exit
  --base BASE
  --grid GRID
  --max-runs MAX_RUNS
  --batch-id BATCH_ID
  --project PROJECT
  --solver-config SOLVER_CONFIG
  --seed SEED
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--base` | Path | 是 | `None` | 必须提供 | — |
| `--grid` | Path | 是 | `None` | 必须提供 | — |
| `--max-runs` | int | 否 | `None` | 100 | — |
| `--batch-id` | 文本 | 否 | `None` | null | — |
| `--project` | Path | 否 | `None` | null | — |
| `--solver-config` | Path | 否 | `None` | null | — |
| `--seed` | int | 否 | `None` | null | — |
| `--root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--root` → `root`。

#### or_discovery.experiments show

```text
usage: python -m or_discovery.experiments show [-h] [--project-id PROJECT_ID]
                                               experiment_id

positional arguments:
  experiment_id

options:
  -h, --help            show this help message and exit
  --project-id PROJECT_ID
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `experiment_id` | 文本 | 是 | `None` | 必须提供 | — |
| `--project-id` | 文本 | 否 | `None` | null | — |
| `--root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--root` → `root`。

#### or_discovery.experiments list

```text
usage: python -m or_discovery.experiments list [-h] [--project-id PROJECT_ID]
                                               [--limit LIMIT]

options:
  -h, --help            show this help message and exit
  --project-id PROJECT_ID
  --limit LIMIT
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--project-id` | 文本 | 否 | `None` | null | — |
| `--limit` | int | 否 | `None` | 100 | — |
| `--root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--root` → `root`。

#### or_discovery.experiments batch-show

```text
usage: python -m or_discovery.experiments batch-show [-h] batch_id

positional arguments:
  batch_id

options:
  -h, --help  show this help message and exit
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `batch_id` | 文本 | 是 | `None` | 必须提供 | — |
| `--root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--root` → `root`。

#### or_discovery.experiments reproduce

```text
usage: python -m or_discovery.experiments reproduce [-h] [--allow-code-change]
                                                    experiment_id

positional arguments:
  experiment_id

options:
  -h, --help           show this help message and exit
  --allow-code-change
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `experiment_id` | 文本 | 是 | `None` | 必须提供 | — |
| `--allow-code-change` | 布尔开关 | 否 | `0` | false | — |
| `--root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--root` → `root`。

#### or_discovery.experiments reproduce-batch

```text
usage: python -m or_discovery.experiments reproduce-batch [-h]
                                                          [--allow-code-change]
                                                          batch_id

positional arguments:
  batch_id

options:
  -h, --help           show this help message and exit
  --allow-code-change
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `batch_id` | 文本 | 是 | `None` | 必须提供 | — |
| `--allow-code-change` | 布尔开关 | 否 | `0` | false | — |
| `--root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--root` → `root`。

#### or_discovery.experiments export

```text
usage: python -m or_discovery.experiments export [-h] --output OUTPUT
                                                 experiment_id

positional arguments:
  experiment_id

options:
  -h, --help       show this help message and exit
  --output OUTPUT
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `experiment_id` | 文本 | 是 | `None` | 必须提供 | — |
| `--output` | Path | 是 | `None` | 必须提供 | — |
| `--root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--root` → `root`。

#### or_discovery.experiments export-batch

```text
usage: python -m or_discovery.experiments export-batch [-h] --output OUTPUT
                                                       batch_id

positional arguments:
  batch_id

options:
  -h, --help       show this help message and exit
  --output OUTPUT
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `batch_id` | 文本 | 是 | `None` | 必须提供 | — |
| `--output` | Path | 是 | `None` | 必须提供 | — |
| `--root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--root` → `root`。

#### or_discovery.experiments compare

```text
usage: python -m or_discovery.experiments compare [-h] [--output OUTPUT]
                                                  experiment_ids
                                                  [experiment_ids ...]

positional arguments:
  experiment_ids

options:
  -h, --help       show this help message and exit
  --output OUTPUT
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `experiment_ids` | 文本 | 是 | `+` | 必须提供 | — |
| `--output` | Path | 否 | `None` | null | — |
| `--root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--root` → `root`。

#### or_discovery.experiments link

```text
usage: python -m or_discovery.experiments link [-h] [--memory MEMORY]
                                               [--session-id SESSION_ID]
                                               [--graph-db GRAPH_DB]
                                               experiment_id

positional arguments:
  experiment_id

options:
  -h, --help            show this help message and exit
  --memory MEMORY
  --session-id SESSION_ID
  --graph-db GRAPH_DB
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `experiment_id` | 文本 | 是 | `None` | 必须提供 | — |
| `--memory` | Path | 否 | `None` | null | — |
| `--session-id` | 文本 | 否 | `None` | null | — |
| `--graph-db` | Path | 否 | `None` | null | — |
| `--root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--root` → `root`。

### 入口 or_discovery.discovery

[对应源码](../src/or_discovery/discovery/cli.py) + 上述参数位置约定。

#### or_discovery.discovery（根帮助）

```text
usage: python -m or_discovery.discovery [-h] [--root ROOT]
                                        [--experiments-root EXPERIMENTS_ROOT]
                                        {inspect,optimal-actions,monotonicity,convexity,submodularity,supermodularity,threshold,sensitivity,compare,counterexamples,report,link}
                                        ...

M4.3 actual-point mathematical property checks; numerical evidence only, no
theorem generation

positional arguments:
  {inspect,optimal-actions,monotonicity,convexity,submodularity,supermodularity,threshold,sensitivity,compare,counterexamples,report,link}
    inspect             extract and audit the FULL reachable value function
                        and saved policy
    optimal-actions     recompute every feasible Q-value and save a NEW action
                        analysis
    monotonicity        check observed stencils and save a NEW numerical
                        report
    convexity           check observed stencils and save a NEW numerical
                        report
    submodularity       check observed stencils and save a NEW numerical
                        report
    supermodularity     check observed stencils and save a NEW numerical
                        report
    threshold           check observed stencils and save a NEW numerical
                        report
    sensitivity         compare explicit parameter points after checking fixed
                        model conditions
    compare             compare explicit parameter points after checking fixed
                        model conditions
    counterexamples     find/minimize witnesses among actually checked rows
    report              show a saved report, or list report summaries
    link                explicit Research Memory association; KG additionally
                        requires concrete human review

options:
  -h, --help            show this help message and exit
  --root ROOT
  --experiments-root EXPERIMENTS_ROOT
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--root` | Path | 否 | `None` | ".or-discovery\\property-discovery" | — |
| `--experiments-root` | Path | 否 | `None` | ".or-discovery\\optimization-experiments" | — |

#### or_discovery.discovery inspect

```text
usage: python -m or_discovery.discovery inspect [-h] [--tables] experiment

positional arguments:
  experiment  existing ExperimentRecord JSON path or experiment UUID

options:
  -h, --help  show this help message and exit
  --tables
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `experiment` | 文本 | 是 | `None` | 必须提供 | — |
| `--tables` | 布尔开关 | 否 | `0` | false | — |
| `--root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |
| `--experiments-root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--root` → `root`。
- `--experiments-root` → `experiments_root`。

#### or_discovery.discovery optimal-actions

```text
usage: python -m or_discovery.discovery optimal-actions [-h]
                                                        [--tolerance TOLERANCE]
                                                        [--max-evaluations MAX_EVALUATIONS]
                                                        experiment

positional arguments:
  experiment

options:
  -h, --help            show this help message and exit
  --tolerance TOLERANCE
  --max-evaluations MAX_EVALUATIONS
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `experiment` | 文本 | 是 | `None` | 必须提供 | — |
| `--tolerance` | float | 否 | `None` | null | — |
| `--max-evaluations` | int | 否 | `None` | 1000000 | — |
| `--root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |
| `--experiments-root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--root` → `root`。
- `--experiments-root` → `experiments_root`。

#### or_discovery.discovery monotonicity

```text
usage: python -m or_discovery.discovery monotonicity [-h] [--axis {0,1}]
                                                     [--tolerance TOLERANCE]
                                                     [--period PERIOD]
                                                     [--max-checks MAX_CHECKS]
                                                     [--direction {nonincreasing,nondecreasing}]
                                                     experiment

positional arguments:
  experiment

options:
  -h, --help            show this help message and exit
  --axis {0,1}
  --tolerance TOLERANCE
  --period PERIOD       repeat to select observed periods; default: decision
                        periods only, terminal excluded
  --max-checks MAX_CHECKS
  --direction {nonincreasing,nondecreasing}
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `experiment` | 文本 | 是 | `None` | 必须提供 | — |
| `--axis` | int | 否 | `None` | 0 | [0, 1] |
| `--tolerance` | float | 否 | `None` | null | — |
| `--period` | int | 否 | `None` | null | — |
| `--max-checks` | int | 否 | `None` | 100000 | — |
| `--direction` | 文本 | 否 | `None` | "nonincreasing" | ["nonincreasing", "nondecreasing"] |
| `--root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |
| `--experiments-root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--root` → `root`。
- `--experiments-root` → `experiments_root`。

#### or_discovery.discovery convexity

```text
usage: python -m or_discovery.discovery convexity [-h] [--axis {0,1}]
                                                  [--tolerance TOLERANCE]
                                                  [--period PERIOD]
                                                  [--max-checks MAX_CHECKS]
                                                  experiment

positional arguments:
  experiment

options:
  -h, --help            show this help message and exit
  --axis {0,1}
  --tolerance TOLERANCE
  --period PERIOD       repeat to select observed periods; default: decision
                        periods only, terminal excluded
  --max-checks MAX_CHECKS
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `experiment` | 文本 | 是 | `None` | 必须提供 | — |
| `--axis` | int | 否 | `None` | 0 | [0, 1] |
| `--tolerance` | float | 否 | `None` | null | — |
| `--period` | int | 否 | `None` | null | — |
| `--max-checks` | int | 否 | `None` | 100000 | — |
| `--root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |
| `--experiments-root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--root` → `root`。
- `--experiments-root` → `experiments_root`。

#### or_discovery.discovery submodularity

```text
usage: python -m or_discovery.discovery submodularity [-h] [--axis {0,1}]
                                                      [--tolerance TOLERANCE]
                                                      [--period PERIOD]
                                                      [--max-checks MAX_CHECKS]
                                                      experiment

positional arguments:
  experiment

options:
  -h, --help            show this help message and exit
  --axis {0,1}
  --tolerance TOLERANCE
  --period PERIOD       repeat to select observed periods; default: decision
                        periods only, terminal excluded
  --max-checks MAX_CHECKS
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `experiment` | 文本 | 是 | `None` | 必须提供 | — |
| `--axis` | int | 否 | `None` | 0 | [0, 1] |
| `--tolerance` | float | 否 | `None` | null | — |
| `--period` | int | 否 | `None` | null | — |
| `--max-checks` | int | 否 | `None` | 100000 | — |
| `--root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |
| `--experiments-root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--root` → `root`。
- `--experiments-root` → `experiments_root`。

#### or_discovery.discovery supermodularity

```text
usage: python -m or_discovery.discovery supermodularity [-h] [--axis {0,1}]
                                                        [--tolerance TOLERANCE]
                                                        [--period PERIOD]
                                                        [--max-checks MAX_CHECKS]
                                                        experiment

positional arguments:
  experiment

options:
  -h, --help            show this help message and exit
  --axis {0,1}
  --tolerance TOLERANCE
  --period PERIOD       repeat to select observed periods; default: decision
                        periods only, terminal excluded
  --max-checks MAX_CHECKS
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `experiment` | 文本 | 是 | `None` | 必须提供 | — |
| `--axis` | int | 否 | `None` | 0 | [0, 1] |
| `--tolerance` | float | 否 | `None` | null | — |
| `--period` | int | 否 | `None` | null | — |
| `--max-checks` | int | 否 | `None` | 100000 | — |
| `--root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |
| `--experiments-root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--root` → `root`。
- `--experiments-root` → `experiments_root`。

#### or_discovery.discovery threshold

```text
usage: python -m or_discovery.discovery threshold [-h] [--axis {0,1}]
                                                  [--tolerance TOLERANCE]
                                                  [--period PERIOD]
                                                  [--max-checks MAX_CHECKS]
                                                  [--mode {order_threshold,own_order,cross_substitution,cross_complement}]
                                                  experiment

positional arguments:
  experiment

options:
  -h, --help            show this help message and exit
  --axis {0,1}
  --tolerance TOLERANCE
  --period PERIOD       repeat to select observed periods; default: decision
                        periods only, terminal excluded
  --max-checks MAX_CHECKS
  --mode {order_threshold,own_order,cross_substitution,cross_complement}
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `experiment` | 文本 | 是 | `None` | 必须提供 | — |
| `--axis` | int | 否 | `None` | 0 | [0, 1] |
| `--tolerance` | float | 否 | `None` | null | — |
| `--period` | int | 否 | `None` | null | — |
| `--max-checks` | int | 否 | `None` | 100000 | — |
| `--mode` | 文本 | 否 | `None` | "order_threshold" | ["order_threshold", "own_order", "cross_substitution", "cross_complement"] |
| `--root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |
| `--experiments-root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--root` → `root`。
- `--experiments-root` → `experiments_root`。

#### or_discovery.discovery sensitivity

```text
usage: python -m or_discovery.discovery sensitivity [-h] --vary VARY
                                                    [--property {monotonicity,convexity,submodularity,supermodularity,threshold}]
                                                    [--axis {0,1}]
                                                    [--tolerance TOLERANCE]
                                                    [--period PERIOD]
                                                    [--max-checks MAX_CHECKS]
                                                    [--direction {nonincreasing,nondecreasing}]
                                                    [--mode {order_threshold,own_order,cross_substitution,cross_complement}]
                                                    experiments
                                                    [experiments ...]

positional arguments:
  experiments

options:
  -h, --help            show this help message and exit
  --vary VARY
  --property {monotonicity,convexity,submodularity,supermodularity,threshold}
  --axis {0,1}
  --tolerance TOLERANCE
  --period PERIOD       repeat to select observed periods; default: decision
                        periods only, terminal excluded
  --max-checks MAX_CHECKS
  --direction {nonincreasing,nondecreasing}
  --mode {order_threshold,own_order,cross_substitution,cross_complement}
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `experiments` | 文本 | 是 | `+` | 必须提供 | — |
| `--vary` | 可重复文本 | 是 | `None` | 必须提供 | — |
| `--property` | 文本 | 否 | `None` | "monotonicity" | ["monotonicity", "convexity", "submodularity", "supermodularity", "threshold"] |
| `--axis` | int | 否 | `None` | 0 | [0, 1] |
| `--tolerance` | float | 否 | `None` | null | — |
| `--period` | int | 否 | `None` | null | — |
| `--max-checks` | int | 否 | `None` | 100000 | — |
| `--direction` | 文本 | 否 | `None` | "nonincreasing" | ["nonincreasing", "nondecreasing"] |
| `--mode` | 文本 | 否 | `None` | "order_threshold" | ["order_threshold", "own_order", "cross_substitution", "cross_complement"] |
| `--root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |
| `--experiments-root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--root` → `root`。
- `--experiments-root` → `experiments_root`。

#### or_discovery.discovery compare

```text
usage: python -m or_discovery.discovery compare [-h] [--vary VARY]
                                                [--property {monotonicity,convexity,submodularity,supermodularity,threshold}]
                                                [--axis {0,1}]
                                                [--tolerance TOLERANCE]
                                                [--period PERIOD]
                                                [--max-checks MAX_CHECKS]
                                                [--direction {nonincreasing,nondecreasing}]
                                                [--mode {order_threshold,own_order,cross_substitution,cross_complement}]
                                                experiments [experiments ...]

positional arguments:
  experiments

options:
  -h, --help            show this help message and exit
  --vary VARY
  --property {monotonicity,convexity,submodularity,supermodularity,threshold}
  --axis {0,1}
  --tolerance TOLERANCE
  --period PERIOD       repeat to select observed periods; default: decision
                        periods only, terminal excluded
  --max-checks MAX_CHECKS
  --direction {nonincreasing,nondecreasing}
  --mode {order_threshold,own_order,cross_substitution,cross_complement}
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `experiments` | 文本 | 是 | `+` | 必须提供 | — |
| `--vary` | 可重复文本 | 否 | `None` | null | — |
| `--property` | 文本 | 否 | `None` | "monotonicity" | ["monotonicity", "convexity", "submodularity", "supermodularity", "threshold"] |
| `--axis` | int | 否 | `None` | 0 | [0, 1] |
| `--tolerance` | float | 否 | `None` | null | — |
| `--period` | int | 否 | `None` | null | — |
| `--max-checks` | int | 否 | `None` | 100000 | — |
| `--direction` | 文本 | 否 | `None` | "nonincreasing" | ["nonincreasing", "nondecreasing"] |
| `--mode` | 文本 | 否 | `None` | "order_threshold" | ["order_threshold", "own_order", "cross_substitution", "cross_complement"] |
| `--root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |
| `--experiments-root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--root` → `root`。
- `--experiments-root` → `experiments_root`。

#### or_discovery.discovery counterexamples

```text
usage: python -m or_discovery.discovery counterexamples [-h] [--limit LIMIT]
                                                        [--shrink]
                                                        property_id

positional arguments:
  property_id    saved report UUID or report JSON path

options:
  -h, --help     show this help message and exit
  --limit LIMIT
  --shrink
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `property_id` | 文本 | 是 | `None` | 必须提供 | — |
| `--limit` | int | 否 | `None` | 20 | — |
| `--shrink` | 布尔开关 | 否 | `0` | false | — |
| `--root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |
| `--experiments-root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--root` → `root`。
- `--experiments-root` → `experiments_root`。

#### or_discovery.discovery report

```text
usage: python -m or_discovery.discovery report [-h] [--limit LIMIT]
                                               [property_id]

positional arguments:
  property_id

options:
  -h, --help     show this help message and exit
  --limit LIMIT
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `property_id` | 文本 | 否 | `?` | null | — |
| `--limit` | int | 否 | `None` | 100 | — |
| `--root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |
| `--experiments-root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--root` → `root`。
- `--experiments-root` → `experiments_root`。

#### or_discovery.discovery link

```text
usage: python -m or_discovery.discovery link [-h] [--memory MEMORY]
                                             [--session-id SESSION_ID]
                                             [--explain] [--graph-db GRAPH_DB]
                                             [--review-file REVIEW_FILE]
                                             property_id

positional arguments:
  property_id

options:
  -h, --help            show this help message and exit
  --memory MEMORY
  --session-id SESSION_ID
  --explain             ask the existing Research Agent using offline Mock
  --graph-db GRAPH_DB
  --review-file REVIEW_FILE
                        human approval JSON bound to this report's file SHA256
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `property_id` | 文本 | 是 | `None` | 必须提供 | — |
| `--memory` | Path | 否 | `None` | null | — |
| `--session-id` | 文本 | 否 | `None` | null | — |
| `--explain` | 布尔开关 | 否 | `0` | false | — |
| `--graph-db` | Path | 否 | `None` | null | — |
| `--review-file` | Path | 否 | `None` | null | — |
| `--root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |
| `--experiments-root` | Path | 否 | `None` | 不设置；沿用父值（若有） | — |

保留的隐藏参数（`default=SUPPRESS`，未提供时保留父级值）：

- `--root` → `root`。
- `--experiments-root` → `experiments_root`。

### 入口 or_discovery.conjectures

[对应源码](../src/or_discovery/conjectures/cli.py) + 上述参数位置约定。

#### or_discovery.conjectures（根帮助）

```text
usage: python -m or_discovery.conjectures [-h] {evidence,patterns} ...

M4.4 Phase 1: read-only evidence closure and deterministic finite-evidence
patterns

positional arguments:
  {evidence,patterns}
    evidence           inspect, close and verify explicitly selected numerical
                       sources
    patterns           deterministic finite-evidence pattern mining

options:
  -h, --help           show this help message and exit
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |

#### or_discovery.conjectures evidence

```text
usage: python -m or_discovery.conjectures evidence [-h]
                                                   {inspect-report,close,verify}
                                                   ...

positional arguments:
  {inspect-report,close,verify}
    inspect-report      read one scoped PropertyReport without writing files
    close               validate a complete source closure and exclusively
                        create a NEW output root
    verify              verify immutable snapshots; explicit source roots
                        additionally enable current-source checks

options:
  -h, --help            show this help message and exit
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |

#### or_discovery.conjectures evidence inspect-report

```text
usage: python -m or_discovery.conjectures evidence inspect-report
       [-h] [--experiments-root EXPERIMENTS_ROOT] --project-id PROJECT_ID
       --properties-root PROPERTIES_ROOT --property-id PROPERTY_ID
       --approved-source-root APPROVED_SOURCE_ROOT
       [--max-input-bytes MAX_INPUT_BYTES] [--max-report-rows MAX_REPORT_ROWS]

options:
  -h, --help            show this help message and exit
  --experiments-root EXPERIMENTS_ROOT
                        optional explicit stores for full inspection; omitted
                        means report structure only
  --project-id PROJECT_ID
  --properties-root PROPERTIES_ROOT
  --property-id PROPERTY_ID
  --approved-source-root APPROVED_SOURCE_ROOT
  --max-input-bytes MAX_INPUT_BYTES
  --max-report-rows MAX_REPORT_ROWS
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--experiments-root` | Path | 否 | `None` | null | — |
| `--project-id` | 文本 | 是 | `None` | 必须提供 | — |
| `--properties-root` | Path | 是 | `None` | 必须提供 | — |
| `--property-id` | 可重复文本 | 是 | `None` | 必须提供 | — |
| `--approved-source-root` | Path | 是 | `None` | 必须提供 | — |
| `--max-input-bytes` | int | 否 | `None` | null | — |
| `--max-report-rows` | int | 否 | `None` | null | — |

#### or_discovery.conjectures evidence close

```text
usage: python -m or_discovery.conjectures evidence close [-h] --project-id
                                                         PROJECT_ID
                                                         --properties-root
                                                         PROPERTIES_ROOT
                                                         --property-id
                                                         PROPERTY_ID
                                                         --approved-source-root
                                                         APPROVED_SOURCE_ROOT
                                                         [--max-input-bytes MAX_INPUT_BYTES]
                                                         [--max-report-rows MAX_REPORT_ROWS]
                                                         --experiments-root
                                                         EXPERIMENTS_ROOT
                                                         --output-root
                                                         OUTPUT_ROOT
                                                         --research-question
                                                         RESEARCH_QUESTION
                                                         [--project-manifest PROJECT_MANIFEST]

options:
  -h, --help            show this help message and exit
  --project-id PROJECT_ID
  --properties-root PROPERTIES_ROOT
  --property-id PROPERTY_ID
  --approved-source-root APPROVED_SOURCE_ROOT
  --max-input-bytes MAX_INPUT_BYTES
  --max-report-rows MAX_REPORT_ROWS
  --experiments-root EXPERIMENTS_ROOT
                        repeat for each explicitly permitted ExperimentStore;
                        never searches other directories
  --output-root OUTPUT_ROOT
  --research-question RESEARCH_QUESTION
  --project-manifest PROJECT_MANIFEST
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--project-id` | 文本 | 是 | `None` | 必须提供 | — |
| `--properties-root` | Path | 是 | `None` | 必须提供 | — |
| `--property-id` | 可重复文本 | 是 | `None` | 必须提供 | — |
| `--approved-source-root` | Path | 是 | `None` | 必须提供 | — |
| `--max-input-bytes` | int | 否 | `None` | null | — |
| `--max-report-rows` | int | 否 | `None` | null | — |
| `--experiments-root` | Path | 是 | `None` | 必须提供 | — |
| `--output-root` | Path | 是 | `None` | 必须提供 | — |
| `--research-question` | 文本 | 是 | `None` | 必须提供 | — |
| `--project-manifest` | Path | 否 | `None` | null | — |

#### or_discovery.conjectures evidence verify

```text
usage: python -m or_discovery.conjectures evidence verify [-h] --bundle BUNDLE
                                                          [--approved-source-root APPROVED_SOURCE_ROOT]
                                                          [--experiments-root EXPERIMENTS_ROOT]

options:
  -h, --help            show this help message and exit
  --bundle BUNDLE
  --approved-source-root APPROVED_SOURCE_ROOT
  --experiments-root EXPERIMENTS_ROOT
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--bundle` | Path | 是 | `None` | 必须提供 | — |
| `--approved-source-root` | Path | 否 | `None` | null | — |
| `--experiments-root` | Path | 否 | `None` | null | — |

#### or_discovery.conjectures patterns

```text
usage: python -m or_discovery.conjectures patterns [-h] {mine} ...

positional arguments:
  {mine}
    mine      verify a Phase 1A Bundle and create NEW immutable pattern JSON
              files

options:
  -h, --help  show this help message and exit
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |

#### or_discovery.conjectures patterns mine

```text
usage: python -m or_discovery.conjectures patterns mine [-h] --bundle BUNDLE
                                                        --output-root
                                                        OUTPUT_ROOT
                                                        [--varying-axis VARYING_AXIS]

options:
  -h, --help            show this help message and exit
  --bundle BUNDLE
  --output-root OUTPUT_ROOT
  --varying-axis VARYING_AXIS
                        explicit axes for saved parameter-sensitivity reports
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--bundle` | Path | 是 | `None` | 必须提供 | — |
| `--output-root` | Path | 是 | `None` | 必须提供 | — |
| `--varying-axis` | 可重复文本 | 否 | `None` | [] | — |

### 入口 or_discovery.conjectures.generation

[对应源码](../src/or_discovery/conjectures/generation.py) + 上述参数位置约定。

#### or_discovery.conjectures.generation（根帮助）

```text
usage: python -m or_discovery.conjectures.generation [-h] {run,show,runs} ...

Phase 2: structured offline Mock conjecture generation, never a proof.

positional arguments:
  {run,show,runs}

options:
  -h, --help       show this help message and exit
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |

#### or_discovery.conjectures.generation run

```text
usage: python -m or_discovery.conjectures.generation run [-h] --bundle BUNDLE
                                                         --pattern PATTERN
                                                         --registry REGISTRY
                                                         --output-root
                                                         OUTPUT_ROOT
                                                         --question QUESTION
                                                         [--max-total-chars MAX_TOTAL_CHARS]
                                                         [--max-source-chars MAX_SOURCE_CHARS]
                                                         [--max-attempts MAX_ATTEMPTS]
                                                         [--max-candidates MAX_CANDIDATES]

options:
  -h, --help            show this help message and exit
  --bundle BUNDLE
  --pattern PATTERN
  --registry REGISTRY
  --output-root OUTPUT_ROOT
  --question QUESTION
  --max-total-chars MAX_TOTAL_CHARS
  --max-source-chars MAX_SOURCE_CHARS
  --max-attempts MAX_ATTEMPTS
  --max-candidates MAX_CANDIDATES
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--bundle` | Path | 是 | `None` | 必须提供 | — |
| `--pattern` | Path | 是 | `None` | 必须提供 | — |
| `--registry` | Path | 是 | `None` | 必须提供 | — |
| `--output-root` | Path | 是 | `None` | 必须提供 | — |
| `--question` | 文本 | 是 | `None` | 必须提供 | — |
| `--max-total-chars` | int | 否 | `None` | 200000 | — |
| `--max-source-chars` | int | 否 | `None` | 64000 | — |
| `--max-attempts` | int | 否 | `None` | 1 | — |
| `--max-candidates` | int | 否 | `None` | 1 | — |

#### or_discovery.conjectures.generation show

```text
usage: python -m or_discovery.conjectures.generation show [-h] --registry
                                                          REGISTRY
                                                          --project-id
                                                          PROJECT_ID
                                                          --conjecture-id
                                                          CONJECTURE_ID

options:
  -h, --help            show this help message and exit
  --registry REGISTRY
  --project-id PROJECT_ID
  --conjecture-id CONJECTURE_ID
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--registry` | Path | 是 | `None` | 必须提供 | — |
| `--project-id` | 文本 | 是 | `None` | 必须提供 | — |
| `--conjecture-id` | 文本 | 是 | `None` | 必须提供 | — |

#### or_discovery.conjectures.generation runs

```text
usage: python -m or_discovery.conjectures.generation runs [-h] --registry
                                                          REGISTRY
                                                          --project-id
                                                          PROJECT_ID

options:
  -h, --help            show this help message and exit
  --registry REGISTRY
  --project-id PROJECT_ID
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--registry` | Path | 是 | `None` | 必须提供 | — |
| `--project-id` | 文本 | 是 | `None` | 必须提供 | — |

### 入口 or_discovery.conjectures.review

[对应源码](../src/or_discovery/conjectures/review.py) + 上述参数位置约定。

#### or_discovery.conjectures.review（根帮助）

```text
usage: python -m or_discovery.conjectures.review [-h]
                                                 {migrate,critic,decide,show}
                                                 ...

Conjecture Critic and local human decisions. Never proves a theorem.

positional arguments:
  {migrate,critic,decide,show}

options:
  -h, --help            show this help message and exit
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |

#### or_discovery.conjectures.review migrate

```text
usage: python -m or_discovery.conjectures.review migrate [-h] --source SOURCE
                                                         --target TARGET

options:
  -h, --help       show this help message and exit
  --source SOURCE
  --target TARGET
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--source` | Path | 是 | `None` | 必须提供 | — |
| `--target` | Path | 是 | `None` | 必须提供 | — |

#### or_discovery.conjectures.review critic

```text
usage: python -m or_discovery.conjectures.review critic [-h] --registry
                                                        REGISTRY --project-id
                                                        PROJECT_ID
                                                        --conjecture-id
                                                        CONJECTURE_ID --bundle
                                                        BUNDLE
                                                        [--approved-source-root APPROVED_SOURCE_ROOT]
                                                        --expected-event-seq
                                                        EXPECTED_EVENT_SEQ
                                                        --idempotency-key
                                                        IDEMPOTENCY_KEY
                                                        [--output-root OUTPUT_ROOT]

options:
  -h, --help            show this help message and exit
  --registry REGISTRY
  --project-id PROJECT_ID
  --conjecture-id CONJECTURE_ID
  --bundle BUNDLE
  --approved-source-root APPROVED_SOURCE_ROOT
  --expected-event-seq EXPECTED_EVENT_SEQ
  --idempotency-key IDEMPOTENCY_KEY
  --output-root OUTPUT_ROOT
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--registry` | Path | 是 | `None` | 必须提供 | — |
| `--project-id` | 文本 | 是 | `None` | 必须提供 | — |
| `--conjecture-id` | 文本 | 是 | `None` | 必须提供 | — |
| `--bundle` | Path | 是 | `None` | 必须提供 | — |
| `--approved-source-root` | Path | 否 | `None` | [] | — |
| `--expected-event-seq` | int | 是 | `None` | 必须提供 | — |
| `--idempotency-key` | 文本 | 是 | `None` | 必须提供 | — |
| `--output-root` | Path | 否 | `None` | null | — |

#### or_discovery.conjectures.review decide

```text
usage: python -m or_discovery.conjectures.review decide [-h] --registry
                                                        REGISTRY --project-id
                                                        PROJECT_ID
                                                        --conjecture-id
                                                        CONJECTURE_ID --bundle
                                                        BUNDLE
                                                        [--approved-source-root APPROVED_SOURCE_ROOT]
                                                        --expected-event-seq
                                                        EXPECTED_EVENT_SEQ
                                                        --idempotency-key
                                                        IDEMPOTENCY_KEY
                                                        [--output-root OUTPUT_ROOT]
                                                        --critic-id CRITIC_ID
                                                        --critic-hash
                                                        CRITIC_HASH
                                                        --candidate-hash
                                                        CANDIDATE_HASH
                                                        --decision
                                                        {accept,reject,request_changes}
                                                        --reviewer-id
                                                        REVIEWER_ID
                                                        --reviewer-name
                                                        REVIEWER_NAME
                                                        --comments COMMENTS
                                                        [--request-change REQUEST_CHANGE]
                                                        --acknowledge-numerical-evidence-is-not-proof

options:
  -h, --help            show this help message and exit
  --registry REGISTRY
  --project-id PROJECT_ID
  --conjecture-id CONJECTURE_ID
  --bundle BUNDLE
  --approved-source-root APPROVED_SOURCE_ROOT
  --expected-event-seq EXPECTED_EVENT_SEQ
  --idempotency-key IDEMPOTENCY_KEY
  --output-root OUTPUT_ROOT
  --critic-id CRITIC_ID
  --critic-hash CRITIC_HASH
  --candidate-hash CANDIDATE_HASH
  --decision {accept,reject,request_changes}
  --reviewer-id REVIEWER_ID
  --reviewer-name REVIEWER_NAME
  --comments COMMENTS
  --request-change REQUEST_CHANGE
                        JSON_POINTER=COMMENT; records a request, never edits
                        the candidate
  --acknowledge-numerical-evidence-is-not-proof
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--registry` | Path | 是 | `None` | 必须提供 | — |
| `--project-id` | 文本 | 是 | `None` | 必须提供 | — |
| `--conjecture-id` | 文本 | 是 | `None` | 必须提供 | — |
| `--bundle` | Path | 是 | `None` | 必须提供 | — |
| `--approved-source-root` | Path | 否 | `None` | [] | — |
| `--expected-event-seq` | int | 是 | `None` | 必须提供 | — |
| `--idempotency-key` | 文本 | 是 | `None` | 必须提供 | — |
| `--output-root` | Path | 否 | `None` | null | — |
| `--critic-id` | 文本 | 是 | `None` | 必须提供 | — |
| `--critic-hash` | 文本 | 是 | `None` | 必须提供 | — |
| `--candidate-hash` | 文本 | 是 | `None` | 必须提供 | — |
| `--decision` | 文本 | 是 | `None` | 必须提供 | ["accept", "reject", "request_changes"] |
| `--reviewer-id` | 文本 | 是 | `None` | 必须提供 | — |
| `--reviewer-name` | 文本 | 是 | `None` | 必须提供 | — |
| `--comments` | 文本 | 是 | `None` | 必须提供 | — |
| `--request-change` | 可重复文本 | 否 | `None` | [] | — |
| `--acknowledge-numerical-evidence-is-not-proof` | 布尔开关 | 是 | `0` | 必须提供 | — |

#### or_discovery.conjectures.review show

```text
usage: python -m or_discovery.conjectures.review show [-h] --registry REGISTRY
                                                      --project-id PROJECT_ID
                                                      --conjecture-id
                                                      CONJECTURE_ID

options:
  -h, --help            show this help message and exit
  --registry REGISTRY
  --project-id PROJECT_ID
  --conjecture-id CONJECTURE_ID
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--registry` | Path | 是 | `None` | 必须提供 | — |
| `--project-id` | 文本 | 是 | `None` | 必须提供 | — |
| `--conjecture-id` | 文本 | 是 | `None` | 必须提供 | — |

### 入口 or_discovery.conjectures.search

[对应源码](../src/or_discovery/conjectures/counterexample_search/cli.py) + 上述参数位置约定。

#### or_discovery.conjectures.search（根帮助）

```text
usage: python -m or_discovery.conjectures.search [-h] {run,verify,show} ...

Bounded numerical counterexample search. Does not prove or change conjectures.

positional arguments:
  {run,verify,show}
    run              Search an explicit finite domain and independently
                     recompute witnesses
    verify           Verify saved artifact integrity; no new optimization
                     solve
    show             Show a complete run, witness or audit including
                     verification details

options:
  -h, --help         show this help message and exit
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |

#### or_discovery.conjectures.search run

```text
usage: python -m or_discovery.conjectures.search run [-h] --candidate
                                                     CANDIDATE --bundle BUNDLE
                                                     --search-spec SEARCH_SPEC
                                                     --output-root OUTPUT_ROOT

options:
  -h, --help            show this help message and exit
  --candidate CANDIDATE
  --bundle BUNDLE
  --search-spec SEARCH_SPEC
  --output-root OUTPUT_ROOT
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--candidate` | Path | 是 | `None` | 必须提供 | — |
| `--bundle` | Path | 是 | `None` | 必须提供 | — |
| `--search-spec` | Path | 是 | `None` | 必须提供 | — |
| `--output-root` | Path | 是 | `None` | 必须提供 | — |

#### or_discovery.conjectures.search verify

```text
usage: python -m or_discovery.conjectures.search verify [-h] --run RUN

options:
  -h, --help  show this help message and exit
  --run RUN
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--run` | Path | 是 | `None` | 必须提供 | — |

#### or_discovery.conjectures.search show

```text
usage: python -m or_discovery.conjectures.search show [-h]
                                                      (--run RUN | --witness WITNESS | --audit AUDIT)

options:
  -h, --help         show this help message and exit
  --run RUN
  --witness WITNESS
  --audit AUDIT
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--run` | Path | 否 | `None` | null | — |
| `--witness` | Path | 否 | `None` | null | — |
| `--audit` | Path | 否 | `None` | null | — |

### 入口 or_discovery.conjectures.refine

[对应源码](../src/or_discovery/conjectures/refinement/cli.py) + 上述参数位置约定。

#### or_discovery.conjectures.refine（根帮助）

```text
usage: python -m or_discovery.conjectures.refine [-h]
                                                 {run,analyze,show,verify} ...

Evidence-grounded finite conjecture revisions with offline Mock and numerical
regression; never a theorem.

positional arguments:
  {run,analyze,show,verify}

options:
  -h, --help            show this help message and exit
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |

#### or_discovery.conjectures.refine run

```text
usage: python -m or_discovery.conjectures.refine run [-h] --search-run
                                                     SEARCH_RUN
                                                     --registry-root
                                                     REGISTRY_ROOT
                                                     --output-root OUTPUT_ROOT
                                                     [--max-iterations MAX_ITERATIONS]
                                                     [--max-total-chars MAX_TOTAL_CHARS]
                                                     [--max-evaluations MAX_EVALUATIONS]
                                                     [--max-solver-runs MAX_SOLVER_RUNS]
                                                     [--timeout-seconds TIMEOUT_SECONDS]

options:
  -h, --help            show this help message and exit
  --search-run SEARCH_RUN
  --registry-root REGISTRY_ROOT
  --output-root OUTPUT_ROOT
  --max-iterations MAX_ITERATIONS
  --max-total-chars MAX_TOTAL_CHARS
  --max-evaluations MAX_EVALUATIONS
  --max-solver-runs MAX_SOLVER_RUNS
  --timeout-seconds TIMEOUT_SECONDS
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--search-run` | Path | 是 | `None` | 必须提供 | — |
| `--registry-root` | Path | 是 | `None` | 必须提供 | — |
| `--output-root` | Path | 是 | `None` | 必须提供 | — |
| `--max-iterations` | int | 否 | `None` | 1 | — |
| `--max-total-chars` | int | 否 | `None` | 200000 | — |
| `--max-evaluations` | int | 否 | `None` | null | — |
| `--max-solver-runs` | int | 否 | `None` | null | — |
| `--timeout-seconds` | float | 否 | `None` | null | — |

#### or_discovery.conjectures.refine analyze

```text
usage: python -m or_discovery.conjectures.refine analyze [-h] --search-run
                                                         SEARCH_RUN

options:
  -h, --help            show this help message and exit
  --search-run SEARCH_RUN
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--search-run` | Path | 是 | `None` | 必须提供 | — |

#### or_discovery.conjectures.refine show

```text
usage: python -m or_discovery.conjectures.refine show [-h] --registry-root
                                                      REGISTRY_ROOT
                                                      --project-id PROJECT_ID
                                                      --conjecture-id
                                                      CONJECTURE_ID
                                                      [--version VERSION]

options:
  -h, --help            show this help message and exit
  --registry-root REGISTRY_ROOT
  --project-id PROJECT_ID
  --conjecture-id CONJECTURE_ID
  --version VERSION
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--registry-root` | Path | 是 | `None` | 必须提供 | — |
| `--project-id` | 文本 | 是 | `None` | 必须提供 | — |
| `--conjecture-id` | 文本 | 是 | `None` | 必须提供 | — |
| `--version` | int | 否 | `None` | null | — |

#### or_discovery.conjectures.refine verify

```text
usage: python -m or_discovery.conjectures.refine verify [-h] --run RUN

options:
  -h, --help  show this help message and exit
  --run RUN
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--run` | Path | 是 | `None` | 必须提供 | — |

### 入口 or_discovery.proof_preparation

[对应源码](../src/or_discovery/proof_preparation/cli.py) + 上述参数位置约定。

#### or_discovery.proof_preparation（根帮助）

```text
usage: python -m or_discovery.proof_preparation [-h]
                                                {inspect,prepare,export-lean,handoff,verify,attestation}
                                                ...

Read-only preparation and independent Lean verification; never approves a
research conjecture.

positional arguments:
  {inspect,prepare,export-lean,handoff,verify,attestation}

options:
  -h, --help            show this help message and exit
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |

#### or_discovery.proof_preparation inspect

```text
usage: python -m or_discovery.proof_preparation inspect [-h] --project-id
                                                        PROJECT_ID
                                                        --conjecture-id
                                                        CONJECTURE_ID
                                                        --version VERSION
                                                        (--registry REGISTRY | --test-snapshot TEST_SNAPSHOT)
                                                        [--allow-test-fixture]
                                                        [--search-run SEARCH_RUN]
                                                        [--output-root OUTPUT_ROOT]

options:
  -h, --help            show this help message and exit
  --project-id PROJECT_ID
  --conjecture-id CONJECTURE_ID
  --version VERSION
  --registry REGISTRY
  --test-snapshot TEST_SNAPSHOT
  --allow-test-fixture
  --search-run SEARCH_RUN
  --output-root OUTPUT_ROOT
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--project-id` | 文本 | 是 | `None` | 必须提供 | — |
| `--conjecture-id` | 文本 | 是 | `None` | 必须提供 | — |
| `--version` | int | 是 | `None` | 必须提供 | — |
| `--registry` | 文本 | 否 | `None` | null | — |
| `--test-snapshot` | 文本 | 否 | `None` | null | — |
| `--allow-test-fixture` | 布尔开关 | 否 | `0` | false | — |
| `--search-run` | 文本 | 否 | `None` | null | — |
| `--output-root` | 文本 | 否 | `None` | null | — |

#### or_discovery.proof_preparation prepare

```text
usage: python -m or_discovery.proof_preparation prepare [-h] --project-id
                                                        PROJECT_ID
                                                        --conjecture-id
                                                        CONJECTURE_ID
                                                        --version VERSION
                                                        (--registry REGISTRY | --test-snapshot TEST_SNAPSHOT)
                                                        [--allow-test-fixture]
                                                        [--search-run SEARCH_RUN]
                                                        --output-root
                                                        OUTPUT_ROOT

options:
  -h, --help            show this help message and exit
  --project-id PROJECT_ID
  --conjecture-id CONJECTURE_ID
  --version VERSION
  --registry REGISTRY
  --test-snapshot TEST_SNAPSHOT
  --allow-test-fixture
  --search-run SEARCH_RUN
  --output-root OUTPUT_ROOT
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--project-id` | 文本 | 是 | `None` | 必须提供 | — |
| `--conjecture-id` | 文本 | 是 | `None` | 必须提供 | — |
| `--version` | int | 是 | `None` | 必须提供 | — |
| `--registry` | 文本 | 否 | `None` | null | — |
| `--test-snapshot` | 文本 | 否 | `None` | null | — |
| `--allow-test-fixture` | 布尔开关 | 否 | `0` | false | — |
| `--search-run` | 文本 | 否 | `None` | null | — |
| `--output-root` | 文本 | 是 | `None` | 必须提供 | — |

#### or_discovery.proof_preparation export-lean

```text
usage: python -m or_discovery.proof_preparation export-lean
       [-h] --obligation OBLIGATION --output-root OUTPUT_ROOT

options:
  -h, --help            show this help message and exit
  --obligation OBLIGATION
  --output-root OUTPUT_ROOT
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--obligation` | 文本 | 是 | `None` | 必须提供 | — |
| `--output-root` | 文本 | 是 | `None` | 必须提供 | — |

#### or_discovery.proof_preparation handoff

```text
usage: python -m or_discovery.proof_preparation handoff [-h] --package PACKAGE
                                                        --backend
                                                        {danus,archon,fake}
                                                        [--dry-run]
                                                        --output-root
                                                        OUTPUT_ROOT
                                                        [--audit AUDIT]
                                                        [--allow-test-fixture]

options:
  -h, --help            show this help message and exit
  --package PACKAGE
  --backend {danus,archon,fake}
  --dry-run
  --output-root OUTPUT_ROOT
  --audit AUDIT
  --allow-test-fixture
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--package` | 文本 | 是 | `None` | 必须提供 | — |
| `--backend` | 文本 | 是 | `None` | 必须提供 | ["danus", "archon", "fake"] |
| `--dry-run` | 布尔开关 | 否 | `0` | true | — |
| `--output-root` | 文本 | 是 | `None` | 必须提供 | — |
| `--audit` | 文本 | 否 | `None` | null | — |
| `--allow-test-fixture` | 布尔开关 | 否 | `0` | false | — |

#### or_discovery.proof_preparation verify

```text
usage: python -m or_discovery.proof_preparation verify [-h] --package PACKAGE
                                                       --proof PROOF
                                                       --environment
                                                       ENVIRONMENT
                                                       --output-root
                                                       OUTPUT_ROOT
                                                       [--timeout TIMEOUT]

options:
  -h, --help            show this help message and exit
  --package PACKAGE
  --proof PROOF
  --environment ENVIRONMENT
  --output-root OUTPUT_ROOT
  --timeout TIMEOUT
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--package` | 文本 | 是 | `None` | 必须提供 | — |
| `--proof` | 文本 | 是 | `None` | 必须提供 | — |
| `--environment` | 文本 | 是 | `None` | 必须提供 | — |
| `--output-root` | 文本 | 是 | `None` | 必须提供 | — |
| `--timeout` | float | 否 | `None` | 30 | — |

#### or_discovery.proof_preparation attestation

```text
usage: python -m or_discovery.proof_preparation attestation [-h] {show} ...

positional arguments:
  {show}

options:
  -h, --help  show this help message and exit
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |

#### or_discovery.proof_preparation attestation show

```text
usage: python -m or_discovery.proof_preparation attestation show
       [-h] --file FILE

options:
  -h, --help   show this help message and exit
  --file FILE
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--file` | 文本 | 是 | `None` | 必须提供 | — |

### 入口 or_discovery.proof_execution

[对应源码](../src/or_discovery/proof_execution/cli.py) + 上述参数位置约定。

#### or_discovery.proof_execution（根帮助）

```text
usage: python -m or_discovery.proof_execution [-h] [--env-file ENV_FILE]
                                              {capabilities,dispatch,run,receive,collect}
                                              ...

Automatic local proof-file handoff and independent Lean checking; no model
calls.

positional arguments:
  {capabilities,dispatch,run,receive,collect}

options:
  -h, --help            show this help message and exit
  --env-file ENV_FILE
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--env-file` | 文本 | 否 | `None` | ".env" | — |

#### or_discovery.proof_execution capabilities

```text
usage: python -m or_discovery.proof_execution capabilities [-h] --backend
                                                           {danus,archon}

options:
  -h, --help            show this help message and exit
  --backend {danus,archon}
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--backend` | 文本 | 是 | `None` | 必须提供 | ["danus", "archon"] |

#### or_discovery.proof_execution dispatch

```text
usage: python -m or_discovery.proof_execution dispatch [-h] --package PACKAGE
                                                       --backend
                                                       {danus,archon}
                                                       --output-root
                                                       OUTPUT_ROOT
                                                       [--allow-test-fixture]
                                                       [--native]

options:
  -h, --help            show this help message and exit
  --package PACKAGE
  --backend {danus,archon}
  --output-root OUTPUT_ROOT
  --allow-test-fixture
  --native              Request native execution (currently refused; model
                        calls are disabled).
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--package` | 文本 | 是 | `None` | 必须提供 | — |
| `--backend` | 文本 | 是 | `None` | 必须提供 | ["danus", "archon"] |
| `--output-root` | 文本 | 是 | `None` | 必须提供 | — |
| `--allow-test-fixture` | 布尔开关 | 否 | `0` | false | — |
| `--native` | 布尔开关 | 否 | `0` | false | — |

#### or_discovery.proof_execution run

```text
usage: python -m or_discovery.proof_execution run [-h] --package PACKAGE
                                                  --backend {danus,archon}
                                                  --output-root OUTPUT_ROOT
                                                  [--allow-test-fixture]
                                                  [--native] --proof PROOF
                                                  --environment ENVIRONMENT

options:
  -h, --help            show this help message and exit
  --package PACKAGE
  --backend {danus,archon}
  --output-root OUTPUT_ROOT
  --allow-test-fixture
  --native              Request native execution (currently refused; model
                        calls are disabled).
  --proof PROOF
  --environment ENVIRONMENT
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--package` | 文本 | 是 | `None` | 必须提供 | — |
| `--backend` | 文本 | 是 | `None` | 必须提供 | ["danus", "archon"] |
| `--output-root` | 文本 | 是 | `None` | 必须提供 | — |
| `--allow-test-fixture` | 布尔开关 | 否 | `0` | false | — |
| `--native` | 布尔开关 | 否 | `0` | false | — |
| `--proof` | 文本 | 是 | `None` | 必须提供 | — |
| `--environment` | 文本 | 是 | `None` | 必须提供 | — |

#### or_discovery.proof_execution receive

```text
usage: python -m or_discovery.proof_execution receive [-h] --job JOB --proof
                                                      PROOF
                                                      [--allow-test-fixture]

options:
  -h, --help            show this help message and exit
  --job JOB
  --proof PROOF
  --allow-test-fixture
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--job` | 文本 | 是 | `None` | 必须提供 | — |
| `--proof` | 文本 | 是 | `None` | 必须提供 | — |
| `--allow-test-fixture` | 布尔开关 | 否 | `0` | false | — |

#### or_discovery.proof_execution collect

```text
usage: python -m or_discovery.proof_execution collect [-h] --job JOB
                                                      --environment
                                                      ENVIRONMENT
                                                      [--wait-seconds WAIT_SECONDS]
                                                      [--allow-test-fixture]

options:
  -h, --help            show this help message and exit
  --job JOB
  --environment ENVIRONMENT
  --wait-seconds WAIT_SECONDS
  --allow-test-fixture
```

参数元数据（源码默认值，环境覆盖规则见配置指南）：

| 参数 / 位置名 | 类型或动作 | 必选 | nargs | 默认 | 可选值 |
| --- | --- | --- | --- | --- | --- |
| `--job` | 文本 | 是 | `None` | 必须提供 | — |
| `--environment` | 文本 | 是 | `None` | 必须提供 | — |
| `--wait-seconds` | float | 否 | `None` | 0 | — |
| `--allow-test-fixture` | 布尔开关 | 否 | `0` | false | — |
