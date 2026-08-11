# Read Between — 恋爱全流程参谋

> 追不追 → 怎么追 → 追到之后怎么办

[English](README.en.md) · 中文

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Version](https://img.shields.io/badge/version-v4.0-blue.svg)](CHANGELOG-v1.md)

一个覆盖恋爱全生命周期的 Claude Code / Codex Skill。帮助用户在亲密关系中同时做到：**感受被接住、事实被看清、下一步能执行**。

不做读心术、不做成功率预测、不做操控教学。

## 能力清单

| 能力 | 说明 |
|------|------|
| 🧭 追/不追决策 | 结构化五步框架：信号盘点→自我澄清→代价评估→可逆性设计→决策 |
| 🗺️ 追求策略 | 四阶段全链路：建立存在感→建立连接→邀约→推进与表白 |
| 🔍 聊天证据分析 | 八维分析：原话/行为/背景/语用/替代解释/信息缺口/可验证信号/风险 |
| ✍️ 消息代拟 | 单目的编排——每条消息只做一件事。自然/轻快/坚定三种风格，成品→理由→分支→代价 |
| 💬 聊天话术库 | 23 份场景化沟通指南：接话、赞美、拒绝、吵架、破冰、救场、气场、被动转主动等——每份附伦理使用边界 |
| 🎭 对话演练 | 假设分支推演，含复盘反馈（不克隆真实人格） |
| ⚖️ 投入校准与退出 | 四区投入模型：互惠但节奏不同/证据不足/持续失衡/明确拒绝。事件绑定观察窗口，退出自查 |
| 💔 分手、背叛与复合 | 分手决策七问自评、背叛三阶段应对、信任修复条件、复合评估七个前提条件 |
| 🫂 情绪承接 | 复述→分离→允许矛盾→稳定动作→判断退出时机 |
| 🔧 冲突与修复 | 降级→责任区分→道歉四要素→修复行动 |
| 📚 关系教育 | 依恋、边界、同意、信任、沟通、嫉妒、投入互惠、关系多样性 |
| 🏠 伴侣与家庭 | 同居、财务协作、家庭边界、育儿伙伴、重大人生转折、婚前协商清单、每周维护 |
| 🌈 多元关系 | LGBTQ+、非一对一、跨文化/跨国、残障与慢性病、再婚重组、异地——校准模块 |
| 🗣️ 社交技能伦理转译 | 九个能力原子（接纳紧张/场景取材/观察→表达→邀约等）+ 14条明确禁令 |
| 🔮 星座/八字/MBTI | 可应要求提供参照视角——符号框架，不预测、不判决、不替代行为观察 |
| 📜 古典参照 | 内置古典语料库——10部经典原文，agent自主检索释义，五种声音自适应 |
| 🛡️ 安全分流 | 暴力/胁迫/自伤/跟踪/私密影像威胁/未成年人/权力差——覆盖普通恋爱策略 |
| 🪞 真实意图识别 | 10类自我欺骗模式检测。当用户表层请求与深层需求存在差距时，温和反映而非戳穿 |
| 💾 可选结构化记忆 | 三种模式：关闭（默认）/手动存档/有界结构化记忆。opt-in，可查看/暂停/撤回/忘记/硬删除 |

### 明确不做的

- 不报恋爱成功率百分比
- 不诊断人格（NPD/依恋类型/人格障碍）
- 不教 PUA/推拉/制造嫉妒/冷暴力/人格克隆/任何形式的操纵
- 不自动保存聊天记录
- 不替用户做最终决定
- 不戳穿用户的自我保护叙事——反映差距，不贴标签

## 快速开始

将此目录放入你的 skills 目录。skill 通过关键词自动触发——当用户在对话中提及恋爱/约会/追求/分手/背叛/婚姻/同居/出柜/跨文化/异地等话题时激活。

运行静态验证确认文件完整：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/validate_contract.ps1
```

```bash
python scripts/validate_skill.py
python scripts/validate_skill.py --runtime
```

## 目录结构

```
read-between/
├── SKILL.md                    # 核心路由、不可协商规则、五步内核、工作流
├── ARCHITECTURE.md             # 架构设计文档
├── CHANGELOG-v1.md             # 迭代变更日志
├── README.md / README.en.md
├── LICENSE                     # MIT
├── .gitignore
├── agents/
│   └── openai.yaml             # 界面元数据
├── .github/workflows/
│   └── validate.yml            # CI 双平台验证
├── references/                 # 按需加载的深度指令
│   ├── practical/              # 23 份聊天话术库（场景化沟通指南 + 伦理转译）
│   ├── intent-insight.md
│   ├── genuine-intent.md
│   ├── self-deception-index.md         # 10类自我欺骗模式路由索引
│   ├── self-deception-patterns/        # 模式详情（a-e / f-j）
│   ├── pursue-or-not.md
│   ├── pursuit-strategy.md
│   ├── early-dating.md
│   ├── social-skill-translation.md     # 社交技能伦理转译（9原子+14禁令）
│   ├── investment-calibration.md       # 四区投入模型与退出框架
│   ├── chat-ingestion-contract.md
│   ├── chat-evidence-and-uncertainty.md
│   ├── reply-drafting.md
│   ├── dialogue-practice.md
│   ├── chatlab-adapter.md              # ChatLab 可选适配
│   ├── emotional-containment.md
│   ├── relationship-education.md
│   ├── conflict-and-repair.md
│   ├── partnership-family.md           # 伴侣与家庭（同居→婚姻→育儿→转折）
│   ├── breakup-betrayal-reconciliation.md  # 分手/背叛/复合
│   ├── inclusive-relationships.md      # LGBTQ+/非一对一/跨文化/残障/再婚/异地
│   ├── safety-abuse-and-crisis.md
│   ├── privacy-threat-model.md
│   ├── memory-protocol.md
│   ├── structured-memory.md            # Mode 2 有界结构化记忆
│   ├── personality-insight-layer.md
│   ├── classical-interpretation.md
│   ├── classical-catalog.md
│   ├── classical-voices.md
│   ├── source-registry.md
│   ├── lifecycle-routing.md
│   ├── output-contracts.md
│   └── data-root.txt
├── scripts/                    # 10 个验证与工具脚本
│   ├── validate_contract.ps1
│   ├── validate_skill.py
│   ├── memory_store.py
│   ├── validate_chat_import.ps1
│   ├── normalize_timestamps.ps1
│   ├── redact_transcript.ps1
│   ├── validate_record.ps1
│   ├── validate_memory_store.ps1
│   ├── detect_cross_relationship_leakage.ps1
│   └── search_classics.ps1
└── assets/
    └── classical-corpus/       # 10部古典原文（~25,800行）
```

## 验证工具

| 脚本 | 用途 | 何时运行 |
|------|------|---------|
| `validate_contract.ps1` | 检查全部文件存在、交叉引用完整、无孤儿文件 | 首次安装、升级后 |
| `validate_skill.py` | Python 静态验证：frontmatter、budget、inventory、routes、invariants、boundaries、links、placeholders、consistency | 首次安装、升级后、CI |
| `memory_store.py` | Mode 2 结构化记忆管理（init/status/add/query/pause/undo/forget/destroy） | opt-in 使用 |
| `validate_chat_import.ps1` | 验证导入的聊天记录格式正确 | 导入聊天前 |
| `normalize_timestamps.ps1` | 将聊天时间戳统一为标准格式 | 导入聊天前 |
| `redact_transcript.ps1` | 去除聊天记录中的真实姓名和标识信息 | 分享或存档前 |
| `validate_record.ps1` | 验证记忆记录的字段完整性和格式 | 写入记忆后 |
| `validate_memory_store.ps1` | 检查记忆目录结构完整性 | 首次使用、数据目录变更后 |
| `detect_cross_relationship_leakage.ps1` | 检测不同关系档案间的人物信息泄漏 | 维护多段关系档案时 |
| `search_classics.ps1` | 跨古典原文关键词检索，返回命中位置与上下文 | 需要古典参照时 |

## 进一步阅读

- **[ARCHITECTURE.md](ARCHITECTURE.md)** — 运行逻辑流程图、设计原则、三层洞察架构、五步内核、clean-room 设计说明
- **[CHANGELOG-v1.md](CHANGELOG-v1.md)** — v1-v3 迭代的逐批次修改明细
- **[SKILL.md](SKILL.md)** — 核心路由、不可协商规则、工作流、快速路由表

## Roadmap

- [x] v2: 多对象比较与优先级排序、用户预分析模式识别、事后回忆输入、完整对话导出、发展关系前置条件检查
- [x] v3: 真实意图识别层——10类自我欺骗模式检测、反机制化保护
- [x] v4: 五步内核、单目的消息编排、社交技能伦理转译、投入校准与退出、分手背叛复合评估、伴侣与家庭、多元关系适配、可选结构化记忆、Python 验证器与记忆存储、CI 双平台验证

## 免责声明

Read Between 是一个 AI skill 指令文件，**不是**心理治疗、精神科诊断、法律意见或危机热线。如果你正处于即时人身危险中，请拨打当地急救电话。
