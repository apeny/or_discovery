# OR-Discovery 文档建设审计

完成时间：2026-11-28T21:20:55.122298+08:00。工作区：`C:\Users\Administrator\Documents\ChatGPT\吃饭了`。本次实际创建 docs 文档集、更新 README，并进行源码、命令、链接和离线流程核验；没有修改业务代码。

## 交付文件完整路径

共 11 份 docs 文档（10 个主题 + 索引）、更新 1 份根 README、新增本审计，共 13 份文档：

- [C:/Users/Administrator/Documents/ChatGPT/吃饭了/README.md](README.md)
- [C:/Users/Administrator/Documents/ChatGPT/吃饭了/docs/architecture.md](docs/architecture.md)
- [C:/Users/Administrator/Documents/ChatGPT/吃饭了/docs/cli-reference.md](docs/cli-reference.md)
- [C:/Users/Administrator/Documents/ChatGPT/吃饭了/docs/configuration-security.md](docs/configuration-security.md)
- [C:/Users/Administrator/Documents/ChatGPT/吃饭了/docs/core-modules.md](docs/core-modules.md)
- [C:/Users/Administrator/Documents/ChatGPT/吃饭了/docs/data-contracts.md](docs/data-contracts.md)
- [C:/Users/Administrator/Documents/ChatGPT/吃饭了/docs/development-maintenance.md](docs/development-maintenance.md)
- [C:/Users/Administrator/Documents/ChatGPT/吃饭了/docs/milestones.md](docs/milestones.md)
- [C:/Users/Administrator/Documents/ChatGPT/吃饭了/docs/python-api.md](docs/python-api.md)
- [C:/Users/Administrator/Documents/ChatGPT/吃饭了/docs/README.md](docs/README.md)
- [C:/Users/Administrator/Documents/ChatGPT/吃饭了/docs/roadmap.md](docs/roadmap.md)
- [C:/Users/Administrator/Documents/ChatGPT/吃饭了/docs/windows-user-guide.md](docs/windows-user-guide.md)
- [C:/Users/Administrator/Documents/ChatGPT/吃饭了/DOCUMENTATION_AUDIT.md](DOCUMENTATION_AUDIT.md)

## 依据和覆盖

- 读取根 AGENTS、README、M4.6 实施与机器验收、相关历史阶段设计/报告；对全部 127 个实际 Python 源模块做 AST 审查及文件 hash 记录，对研究、模型、实验、发现、猜想、图谱、资源和证明关键实现逐项检查。
- 11 个实际模块 CLI，106 个路径含父命令与别名；未将历史任务书建议当作已有根命令。参考中有完整 help、参数默认/枚举/必选/位置与退出码说明。
- Python 接口目录记录 522 个公开名称的函数/方法签名，附源码相对链接；41 个公开字段对象和核心闭合契约字段集从源码提取。目录不是所有工具函数均属于长期稳定 API 的承诺。
- M1–M4.5 技术设计覆盖实际算法及证据边界；M4.6 按已交付的离线文件交接 MVP 记录，原生 Danus/Archon 调度仍 unsupported。
- 10 个 Mermaid 图覆盖模块架构、研究/数值/文件工作流及生命周期。完成静态结构与围栏检查；没有安装渲染器，也未进行图像渲染验收。

## 真实验证结果

| 检查 | 实际结果 |
| --- | --- |
| 全部 unittest | 711 项，709 通过、2 原有可选跳过，0 失败；858.314 秒 |
| 每个 CLI 路径的 --help | 106/106 实际执行，退出 0，与解析器帮助一致 |
| 模块和控制台启动 | 用户手册实际执行根模块、console --version 和 doctor |
| PowerShell 语法 | 17 个代码块通过系统解析器检查 |
| 手册执行 | 9 组原文代码块在系统 Windows PowerShell 下完整执行，检查实际产物而非仅退出码 |
| Python 示例 | 4 个 Python 围栏语法通过；另完成 UTF-8 模式 API 冒烟：两轮恢复、完整 DP、复现匹配、导出和性质报告 |
| TEST_ONLY 证明重演 | M4.6 run 返回 proof_kernel_verified；独立 Attestation 通过原核验器读取检查；scope=isolated_test_fixture |
| Mermaid / JSON | 10 图静态检查；JSON 示例语法检查；未对结构示意文字声称可直接提交 |
| 相对链接 | 最终逐项检查目标实际存在；具体数量及完整清单见机器记录 |
| 业务代码 | 127/127 源文件 SHA256 未变 |
| 测试代码 | 74/74 测试文件 SHA256 未变 |
| 初始保护文件 | 237 项中仅 README.md 按本次授权更新，其他文件全部未变 |

Python 为 3.12.9，使用工作区 `.venv/Scripts/python.exe`。没有安装新依赖，没有调用真实 LLM/付费 API，没有执行 Danus/Archon 第三方 Agent；没有新增真实用户审批、KG 节点或正式研究定理。本次证明重演只是在新输出路径复核同一已保留的隔离算术 fixture。

## 修正的问题与保留证据

1. 原 README 的“仅本地 manifest/无数据库”范围已过时；更新为当前系统和文档导航，保留原基础使用说明。旧 README 完整字节备份在 [README.original.md](validation/documentation-20261128-204830-0f2bff/README.original.md)，可审查差异在 [README.patch](validation/documentation-20261128-204830-0f2bff/README.patch)。其他历史报告未改写。
2. 区分了旧 CSV record_type=research_run、多轮 research_session/agent_turn、两种 ExperimentRecord、两种 CounterexampleSearch 及多个 Registry 版本；Phase 0 中尚未实现的 Interval、原生自动求证等没有写成现有能力。
3. 首次 API 冒烟在默认 GBK 环境下有 Git 输出解码线程警告；采用显式 Python UTF-8 重新验证，无该警告。手册说明了 PYTHONUTF8 的 Windows 管道用途。
4. 早期手册执行脚本的最小环境漏传 PATHEXT，PowerShell 未按正常原生命令流程等待，曾产生不完整样例和带空 ID 的早期摘要。该摘要判为不合格、不计入成功。诊断对比确认原因，补齐 PATHEXT 后在系统 PowerShell 重跑；最终检查了真实 manifest、非空 session/experiment/property ID 和 proof collection/Attestation。原失败/不完整记录均保留。

## 验证产物位置

- [本次机器验收](validation/documentation-20261128-204830-0f2bff/verification.json)：文件路径、SHA256、检查数量、业务冻结和最终链接清单。
- [源码索引](validation/documentation-20261128-204830-0f2bff/source-index.json) / [CLI 索引](validation/documentation-20261128-204830-0f2bff/cli-index.json)：从实际源码/解析器提取。
- [完整测试日志](validation/documentation-20261128-204830-0f2bff/unittest.log) / [命令帮助结果](validation/documentation-20261128-204830-0f2bff/cli-help-results.json)。
- [PowerShell 语法结果](validation/documentation-20261128-204830-0f2bff/powershell-syntax.json) / [最终手册结果](validation/documentation-20261128-204830-0f2bff/handbook-verified/handbook-results.json) / [手册日志](validation/documentation-20261128-204830-0f2bff/handbook-verified/handbook.log)。
- [UTF-8 API 冒烟](validation/documentation-20261128-204830-0f2bff/api-verified/results.json) / [启动问题诊断](validation/documentation-20261128-204830-0f2bff/powershell-environment-diagnosis.json)。

相对链接验证只检查本地目标，不联网验证外部网站可用性。CLI help 检查不等于执行所有写入命令；实际执行范围以上表和日志为准。历史 M4.5/M4.6 的绝对路径和固定 Lean 环境是本机证据，移动部署需要重新核实。文件 hash 是完整性记录，不是数字签名。

[返回文档索引](docs/README.md) · [项目首页](README.md)
