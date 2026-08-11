# Read Between v4 迭代报告

## v4.0 — 能力级融合（2026-08-11）

基于 goutoujunshi 项目审计（advice/3）的 Route B 能力级 clean-room 融合。保留 read-between 的安全分流、真实意图检测、自我欺骗分类、聊天证据协议、隐私威胁模型、古典语料层等核心差异化的前提下，独立实现流程增强和全生命周期覆盖。

### 架构变更

- **统一五步内核**：情绪承接 → 事实拆解（三个篮子）→ 用户利益判断（10 维度）→ 明确建议（3 风格 + 代价披露）→ 行动闭合（事件绑定观察窗口 + 停止条件）
- **单目的消息编排器**：每条消息只承载一个主动目的。自然/轻快/坚定三种风格
- **三种记忆模式**：Mode 0 关闭（默认）/ Mode 1 手动存档 / Mode 2 有界结构化记忆（opt-in）

### 新增能力模块（11 文件）

- `social-skill-translation.md`：9 个伦理能力原子 + 14 条明确禁令
- `investment-calibration.md`：四区投入模型，事件绑定观察窗口，退出自查
- `breakup-betrayal-reconciliation.md`：分手决策→背叛恢复→复合评估→不可复合清单
- `inclusive-relationships.md`：7 个校准模块（LGBTQ+/跨性别/非一对一/跨文化/残障/再婚/异地）
- `partnership-family.md`：同居→财务→育儿→人生转折→婚前协商清单
- `chatlab-adapter.md`：可选的聊天分析工具零依赖降级适配
- `structured-memory.md`：Mode 2 有界结构化记忆规范
- `self-deception-index.md` + `self-deception-patterns/`：从 1208 行单文件拆分为索引 + 模式文件
- `practical/` 目录：24 份场景化聊天话术指南 + 伦理转译使用守则

### 新增工具（4 文件）

- `scripts/memory_store.py`：同意门控本地 SQLite 记忆存储
- `scripts/validate_skill.py`：跨平台 Python 项目完整性验证器
- `.github/workflows/validate.yml`：Windows + Linux 双平台 CI
- `CHANGELOG-v2.md`：本文件

### 文件操作

- 删除：`past-wis-bridge.md`、`partnership-marriage-overview.md`
- 拆分：`self-deception-taxonomy.md`（1208 行 → 3 文件）
- 压缩：`classical-interpretation.md`（~590 → ~350 行）、`classical-voices.md`（~390 → ~250 行）
- 移动：`references/classical-corpus/` → `assets/classical-corpus/`
- 升级：`source-registry.md`（五级 → 六级证据层级）

### 修改的核心文件

- `SKILL.md`：扩展触发词、五步内核嵌入工作流、完整路由表、三模式记忆
- `reply-drafting.md`：单目的编排器、三层诊断、风格重命名
- `output-contracts.md`：新增 Section 0 通用五步内核
- `lifecycle-routing.md`：阶段 6-11 充分展开、新增交叉引用
- `README.md` / `README.en.md`：v4.0 能力清单、新目录结构
- `ARCHITECTURE.md`：流更新程图、文件统计更新
- `agents/openai.yaml`：更新触发词和能力描述

### 验证

- Python validate_skill.py（完整 + 运行时）：零错误
- PowerShell validate_contract.ps1：零错误零警告
- CI：Windows + Linux 双平台通过
- 所有交叉引用可解析、所有不变量确认、预算在限制内

---

## v4.1 — 聊天话术库与伦理转译层（2026-08-11）

- 从 goutoujunshi 复制 23 份场景化话术文件到 `references/practical/`
- 创建 `00-伦理转译与使用边界.md`：自由裁量声明、硬边界、场景路由
- SKILL.md：添加 practical/ 路由、Quick Routing 话术入口
- README.md：添加话术库能力条目

## v4.1.1 — 伦理转译重写为灵活指南（2026-08-11）

- 从刚性操作规程重写为 agent 自由裁量信任声明
- 硬边界从 8 条精简至 5 条
- 场景路由从"必须匹配"改为"大致指向"
