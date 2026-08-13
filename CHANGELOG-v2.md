# Read Between v4 迭代报告

## v4.2.0 — 2026-08-13

### 关系合同与跨平台可靠性

- 修复 Windows 非 UTF-8 控制台在输出中文诊断时触发的 `UnicodeEncodeError`，并加入 CP1252 子进程回归测试。
- 将 GitHub Actions 升级并固定到官方 `actions/checkout@v6` 与 `actions/setup-python@v6`，在 Windows 和 Ubuntu 上统一使用 UTF-8。
- 清除验证器扫描自身检测字面量产生的噪音，同时保留对真实文档占位符的检测。
- 将关系决策从固定天数与次数改为事件结果、证据变化、降级信号和停止条件；保留稳定情绪、练习等非关系配额时长。
- 增加真实行为回归测试，覆盖多行检测器、标题上下文、同一行多个数值、活动时长与关系阈值的逐项判定。

### GitHub 产品化

- 重写中英文首页，统一公开版本为 `4.2.0`，并准确说明 24 文件实用库由 23 份场景指南和 1 份伦理使用边界组成。
- 增加 Windows、macOS、Linux 与项目范围的精确安装命令、显式 `$read-between` 调用、紧凑输出预览、限制与验证说明。
- 增加三个不含真实个人数据的合成示例，覆盖暧昧证据、边界退出与高风险安全/隐私分流。
- 增加项目专属贡献、安全、支持、Issue 与 PR 模板，以及 Codex 插件元数据、图标和社交预览图。
- 扩展自动验证范围，使 README、示例、插件包和视觉资产都能在发布前被检查。

### 发布安全加固

- 结构化记忆的所有对象数据写入都执行 active 状态门禁；暂停后拒绝 event、fact 与 hypothesis 写入，恢复后才重新接受。
- `undo-last` 现在在单个事务内删除最近一条仍可逆的数据记录、标记原审计并写入不复制敏感内容的撤回审计；旧库审计会清除重复的正文副本并安全迁移为不可逆，避免猜测目标。
- 每次 SQLite 连接都启用外键；迁移会清理由旧版忘记行为遗留的孤儿记录；`forget-object` 在单个事务内级联清除对象数据及相关审计，任一步失败都会回滚；`destroy` 继续硬删除整个数据库与同意文件。
- 全部 PowerShell 脚本采用 Windows PowerShell 5.1 可识别的 UTF-8 BOM，并加入全量解析、脱敏与记忆验证 smoke；CI 执行同一检查。
- 插件构建器只接收 basename 为 `read-between` 的外部目标，从 Git index 构建并在 staging 内完成严格 manifest、full/runtime、PowerShell 及可选官方验证；目录元数据与 zip 固定化，两次构建可得到相同哈希。

---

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
- `practical/` 目录：共 24 文件，包括 23 份场景化聊天话术指南和 1 份伦理转译使用守则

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
