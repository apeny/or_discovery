# OR-Discovery 文档索引

依据 2026-11-28 当前工作区的实际 Python 源码、argparse 命令树及保留验收记录编写。软件包版本仍是 `0.1.0`；研发交付进度已到 **M4.6 离线证明文件交接 MVP**，二者不是同一版本编号。

## 阅读入口

| 文档 | 内容与读者 |
| --- | --- |
| [系统总体架构](architecture.md) | 系统边界、依赖、存储和证据流 |
| [核心模块设计](core-modules.md) | 模块职责、调用关系、错误和扩展接口 |
| [M1–M4.5 技术设计及 M4.6 现状](milestones.md) | 数学模型、算法、各阶段交付与限制 |
| [Windows 用户使用手册](windows-user-guide.md) | 从项目、CSV、多轮研究到数值实验的操作 |
| [完整 CLI 参考](cli-reference.md) | 11 个模块入口、全部 106 个命令路径（含根入口和别名） |
| [Python 系统接口](python-api.md) | 推荐调用方式和源码提取的公开名称/签名目录 |
| [数据结构与接口契约](data-contracts.md) | 版本、字段、引用、证据等级与存储约束 |
| [开发维护指南](development-maintenance.md) | 测试、冻结保护、迁移、排错和文档维护 |
| [配置与安全指南](configuration-security.md) | 环境变量、只读外部材料、模型与 Lean 信任边界 |
| [后续开发路线图](roadmap.md) | 尚未实现的能力、前置条件和建议验收 |

首次使用从[用户手册](windows-user-guide.md)开始；接入开发从[核心模块](core-modules.md)和[Python API](python-api.md)开始；检查研究结论必须同时阅读[数据契约](data-contracts.md)与[证明边界](configuration-security.md)。

## 当前交付范围

- 已有：CSV 与可选 PDF/Parquet 导入、多轮 Research Agent、Library Hub、项目隔离知识图谱、双产品库存 DP、批量实验、数值性质检测、离线结构化猜想及受限修订、证明准备和本地证明文件交接。
- M4.6 `dispatch → receive → collect` 已完成；只有固定 Lean 环境中的独立核验可产生 Attestation。
- Danus / Archon 的原生模型调度 **未接通**。文件桥接中的 `TASK.md` / `statement.md` 不代表实际执行过上游 Agent。
- 已保留的 M4.5/M4.6 成功证明仅覆盖 `isolated_test_fixture` 算术样例；没有把库存数值性质升级为正式研究定理。

完整证据见 [M4.6 实施报告](../M4_6_IMPLEMENTATION.md)、[机器验收](../validation/m4-6/verification.json)和本次[文档审计](../DOCUMENTATION_AUDIT.md)。历史设计文档保留原样；若其中的规划和现行实现不同，以本套文档注明的源码及当前严格校验器为准。

[返回项目首页](../README.md)
