# 开发维护指南

[文档索引](README.md) · [系统接口](python-api.md) · [配置与安全](configuration-security.md)

## 开发约定

先读 [AGENTS.md](../AGENTS.md)、目标阶段实施报告、真实源码和对应测试。基础依赖保持标准库。冻结里程碑、新阶段目录和独立旧资产的边界优先保留；需要改变旧接口时必须明确范围，不以重初始化替代增量开发。

业务变更使用 unittest，先写有意义的失败验收再实现。文档任务不添加业务测试、不改业务代码，通过源码指纹、CLI 实际 help、离线示例和现有回归验证。本次工具与日志路径见[文档审计](../DOCUMENTATION_AUDIT.md)。

## 运行检查

```powershell
& .\.venv\Scripts\python.exe -m unittest discover -s tests -v
& .\.venv\Scripts\python.exe -m or_discovery --help
& .\.venv\Scripts\or-discovery.exe --version
& .\.venv\Scripts\python.exe -m or_discovery.proof_execution --help
```

测试默认离线，使用临时项目、HTTP 替身和合成审核记录；两个旧可选依赖真实文件测试可跳过。Lean 原生测试是否运行依赖本地已固定的可选环境和保留样例，不能将跳过视为内核核验成功。报告测试总数、通过、跳过、失败与耗时，保留完整日志，不复用历史数字充当新运行。

Windows 沙箱可能限制 tempfile 的访问；先诊断权限和工作目录，再使用环境允许的批准执行路径，不删环境或用户数据解决权限。长测试运行可持续，但不要用付费模型作验收。

## 存储维护与备份

备份 manifest、源材料、Registry、Memory、实验/性质报告、证据快照、源码版本和证明环境绑定；只备份单个 JSON 不足以复现完整研究。包含绝对路径的引用迁移后要重新核实 freshness，不静默改哈希。

| 情况 | 操作原则 |
| --- | --- |
| ResearchMemory 中断锁 | 确认原写进程和记录链后人工处理；不要自动清理 .write.lock |
| turn 序列有空洞 | 保留原始文件，查明缺失原因；不要改序号伪造连续历史 |
| 原数据/第三方源码修改 | 保留旧快照，重新登记/关联新版本；旧来源标 stale |
| SQLite 备份 | 使用已停止写入的副本或 SQLite backup API，不能在活跃事务中只复制主文件忽略 WAL |
| 包或返回任务未发布 | READY 缺失表示不完整；保留失败目录，使用新 job 重试 |
| 重复 receive | 拒绝第二次发布，避免覆盖已接收证明；需要新尝试时新建 job |
| Lean 环境/commit 改变 | 新固定环境、新核验，不覆盖旧 Attestation |

不可变产物允许通过新目录追加审计；不要求失败流程删除所有中间文件。M4.6 READY 在相关文件全部关闭后最后独占创建；collect 仍复查全部哈希和实时审批。

## 数据迁移

LibraryRegistry、KG、生成 Registry、ReviewRegistry 和 RefinementRegistry 是不同存储，不可互换数据库路径。KG user_version=1，并有特定 application_id；生成 Registry v1，ReviewRegistry v2 通过显式 `conjectures.review migrate --source ... --target ...` 创建新数据库，保留原库。Phase 4B 是 JSON 版本 overlay，不是改写原 SQLite 的通用 migration。

修改 schema 时定义版本、旧读兼容性、显式迁移命令、字段/哈希转换、失败回滚和项目隔离测试。不得把冻结文档中的未来字段直接写入当前闭合契约。不要修改数据库触发器绕过正式证据限制。

## 扩展模块

- 新 LLM：实现 `LLMAdapter.complete`；ResearchAgent 测试可注入 Fake。是否允许真实 provider 必须按具体工作流检查，不能绕过 Generator 的限制。
- 新优化模型：实现 FiniteHorizonModel，并分别审查工厂、ExperimentRecord 验证/序列化、模型哈希、DP 手算例和数值证据；Protocol 可扩展不代表现有 Engine 自动接受新模型。
- 新性质：先用手工已知函数测试 stencil、缺失点、容差和反例；再接真实实验，不用检测器输出自证。
- 新 AST：同时考虑类型、量词作用域、taint、渲染、严格契约、求值/证明边界和所有下游校验。未知节点应安全拒绝。
- 新证明后端：先核实固定上游源码、实际副作用和输入输出，明示模型调用、路径/时间/输出限额与返回身份；不能只添加一个“success”标签。

## 文档维护

```mermaid
flowchart LR
  S["修改/审查真实源码"] --> I["提取 CLI 与 API 签名"]
  I --> D["更新对应文档及阶段状态"]
  D --> V["相对链接、命令与离线示例检查"]
  V --> H["确认业务源码无意外变化"]
  H --> A["保存审计与日志"]
```

文档中明确区分历史验收、本次运行、计划和能力限制。根 README 作为导航，详细字段归契约文档、精确参数归 CLI 参考。保存修改前备份或 Git diff；本次 README 更新已授权，其他历史根报告保留。

CLI 参考从当前 argparse 树生成，Python 目录从 AST 提取。生成目录不是稳定 API 承诺；修改后重新采集并运行命令，而非手改签名表。Mermaid 文本需检查围栏和语法结构；若没有渲染器，明确记录只做了静态检查。
