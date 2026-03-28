# UIST 2026 论文写作思路与方案（基于 System3.0）

更新时间：2026-03-26  
用途：结合当前代码结构与最新车机 UI 设计方案，作为后续写作、改稿、实验设计与 demo 制作的统一基线文档。

---

## 1. 论文核心定位

这篇论文不应写成“一个车机备忘/提醒系统”，而应写成：

**一个由运行时系统输入/输出与驾驶上下文共同驱动的、自适应车载界面重构系统。**

系统持续监听并整合当前：

- 用户输入内容（文本/语音）
- Agent 输出结果（任务类型、摘要、结构化内容、提醒信息）
- 驾驶状态（`parked / low_speed / driving`）
- 场景紧急程度（`low / medium / high / critical`）
- 隐私等级（`normal / verified_required`）
- 冲突状态（`has_conflict`）
- 环境/视觉补充信息（天气、ETA、地点、场景摘要）

并动态调整：

- 布局形态（`layout_mode`）
- 注意力支持强度（`attention_mode`）
- 交互模态（`interaction_mode`）
- 信息展示密度
- 敏感信息可见性
- 主卡片/辅助卡片的组织方式
- 提醒触发时机与视觉存在性

一句话概括：

> We present a scene-driven adaptive in-vehicle interface that transforms runtime system context into safe, task-appropriate UI configurations for memory and reminder interactions.

从 UIST 视角，真正的贡献不在于“做了四个页面”，而在于：

> **将运行时语义状态转译为可执行的界面状态，并在注意力受限条件下动态重构布局、内容与交互。**

---

## 2. 推荐论文 framing

比起“智能备忘系统”，更建议使用如下 framing：

### 推荐主题方向

1. **Scene-driven adaptive in-vehicle UI**
2. **Safety-aware adaptive automotive interface**
3. **From runtime context to interface reconfiguration**
4. **Attention-constrained interaction with agent-mediated UI adaptation**

### 推荐题目风格

- **Scene-Responsive In-Vehicle Interfaces: Dynamically Reconfiguring Layout, Interaction, and Attention Support from Real-Time System Context**
- **Safety-Aware Adaptive In-Vehicle UI for Memory and Reminder Tasks under Varying Driving Attention Conditions**
- **From System I/O to Interface Reconfiguration: An Adaptive Automotive UI that Translates Runtime Context into Safe Interaction**
- **From Agent Output to Interface State: Real-Time Adaptive UI for In-Vehicle Memory and Reminder Tasks**

### 不推荐的 framing

- “A memo system for cars”
- “An intelligent reminder application”
- “A voice note tool in vehicles”

这些表述会把论文降格为应用实现，而不是交互机制与界面系统创新。

---

## 3. 论文应强调的三层核心创新

### 创新 1：运行时上下文到界面形态的映射框架

系统不是静态页面切换，而是：

`Runtime Context -> Scene State Model -> Adaptive UI Configuration`

其中 Runtime Context 包括：

- 任务类型：`inspiration / notebook / long_term / reminder`
- 驾驶状态：`parked / low_speed / driving`
- 紧急度：`low / medium / high / critical`
- 隐私等级：`normal / verified_required`
- 冲突状态：`has_conflict`
- 环境补充：天气、ETA、地点、视觉场景摘要
- 用户触发意图：查看、展开、验证、延后、完成等

输出为统一 scene：

- `layout_mode`
- `attention_mode`
- `interaction_mode`
- `primary_card / secondary_cards`
- `action_hints`
- `status_flags`
- 信息摘要/遮挡/结构化展示形式

这部分在代码中对应：

- `backend/app/services/ui_scene_service.py`
- `backend/app/services/memo_view_model_service.py`
- `backend/app/services/driving_scene_service.py`

### 创新 2：注意力受限下的交互降级机制

系统会随着驾驶负荷提高，自动将界面从富交互形式降级为：

- full
- minimal
- glanceable
- voice-first
- voice-only

具体体现为：

- 压缩布局面积
- 降低信息密度
- 隐藏非关键控件
- 禁止手动编辑
- 保留或强化语音交互
- 延迟非紧急提醒到驻车状态
- 将视觉 UI 替换为听觉提示与轻量视觉锚点

可用于论文中的表述：

> We contribute an attention-aware UI degradation strategy that progressively shifts from rich, touch-accessible interfaces to compressed, voice-first, low-distraction representations as driving demand increases.

### 创新 3：安全与隐私兼顾的信息转译层

系统不只改变布局，还改变内容本身的表达方式：

- 完整内容 -> 标题摘要
- 长文本 -> 结构化要点
- 敏感信息 -> 掩码显示 + 验证解锁
- 非关键提醒 -> 延迟触发
- 普通提醒 -> 时间/事件优先呈现
- 场景相关信息 -> ETA / 天气 / 地点补充

因此它不是简单的 responsive UI，而是：

> **A safety-preserving information transformation pipeline.**

---

## 4. 基于现有代码可支撑的论文主张

### 已有关键后端结构

- `backend/app/services/ui_scene_service.py`
- `backend/app/services/driving_scene_service.py`
- `backend/app/services/memo_view_model_service.py`
- `backend/app/services/reminder_scheduler_service.py`
- `backend/app/services/conflict_resolution.py`
- `backend/app/web_demo.py`

### 已有关键前端结构

- `/api/scene` 作为主场景数据源
- `/api/memos`、`/api/memo` 提供列表与详情
- `/api/verify`、`/api/reminder/action`、`/api/rebuild-scene` 形成闭环交互
- 前端根据 `scene` 动态渲染，而不是自己推断业务状态
- `layout_mode` 已支持 `top_banner`、`right_panel`、`center_modal`、`fullscreen`、`voice_only`

### 现有代码已体现的学术价值

1. **Scene-driven rendering**：前端按统一 scene object 渲染，而不是手写分散业务判断。
2. **Attention-aware adaptation**：驾驶状态影响布局、交互与展示密度。
3. **Content transformation**：标题提炼、敏感信息遮挡、要点结构化、提醒增强已经存在于标准化层。
4. **Closed-loop interaction**：用户操作可触发 `rebuild_scene`，形成运行时重建闭环。
5. **Task unification**：灵感、笔记、长时备忘、提醒被统一纳入同一渲染框架。

### 可在论文中明确引用的代码事实

- `UISceneService.build_scene_from_record(...)` 已经将 memo、driving、camera、conflict 聚合为统一场景对象。
- `DrivingSceneService.resolve_driving_state(...)` 已经将速度特征转成 `parked / low_speed / driving`。
- `DrivingSceneService.recommend_layout(...)` 已经将 `memo_mode + priority + privacy + driving_state` 映射到布局模式。
- `MemoViewModelService.build_standard_memo(...)` 已经提供 `title / memo_mode / privacy / structured_points / expiry_hint / ui_meta`。
- `renderers.js` 已经根据 `card_type` 区分渲染四类主卡片。

---

## 5. 将当前四个场景重写为论文中的代表性设计实例

当前四个场景不要写成功能列表，而应写成**设计空间中的四个代表性实例**。

### 设计空间维度

#### Axis 1: Temporal intent

- Immediate capture
- Review / edit
- Long-term retrieval
- Time-critical reminder

#### Axis 2: Attention availability

- Parked
- Low-speed
- Driving

#### Axis 3: Information sensitivity

- Public / glanceable
- Sensitive / verified

#### Axis 4: Triggering source

- User-initiated
- System-initiated

### 场景 A：Driving-time Inspiration Capture

#### Scene A Runtime context

- 短时备忘中的灵感记录
- `driving` 状态
- 语音触发为主
- 用户注意力高度受限

#### Scene A System decision

- `memo_mode = inspiration`
- `layout_mode = top_banner` 或右侧极简浮层
- `interaction_mode = voice_only`
- 仅显示标题、时间、地点

#### Scene A UI transformation

- 顶部或右侧显示半透明极简弹窗，占屏不超过约 1/6
- 显示 AI 提炼的 5-7 字标题
- 完整内容默认隐藏
- 允许通过语音“查看灵感”临时展开
- 3 秒无操作自动收起

#### Scene A Rationale

- 驾驶中只保留“记录是否成功”和“稍后能否找回”的核心信息
- 通过轻量视觉锚点降低遗漏感，同时避免遮挡导航和车速

#### Scene A AI differentiator

1. 自动补充地点、标签与上下文，例如“商务-客户需求”。
2. 对高优先级工作类灵感提高对比度或延长停留时长。

### 场景 B：Notebook Review in Low-Speed / Parked Conditions

#### Scene B Runtime context

- 短时备忘中的电子笔记本
- `low_speed` 或 `parked`
- 目标是查看、整理、编辑较长内容

#### Scene B System decision

- `memo_mode = notebook`
- 低速时 `layout_mode = right_panel`
- 驻车时 `layout_mode = fullscreen`
- 低速时弱化编辑，驻车时开放编辑

#### Scene B UI transformation

- 驻车时显示完整内容和可编辑控件
- 低速时显示右侧结构化内容面板
- 使用 AI 结构化要点、高亮关键词

#### Scene B Rationale

- 该类任务不是瞬时确认，而是理解与整理
- 因而需要在注意力充足时提供更高信息密度和更强操作能力

#### Scene B AI differentiator

1. 将杂乱口述转成编号要点。
2. 自动突出关键信息，降低回看成本。

### 场景 C：Verified Long-Term Memo Retrieval

#### Scene C Runtime context

- 长时备忘显示
- 用户主动触发
- 内容常含账号、密码、证件、有效期等

#### Scene C System decision

- `memo_mode = long_term`
- 驻车时 `layout_mode = center_modal`
- 非驻车时强制 `voice_only` 或 `read_only`
- 敏感内容默认掩码，查看完整内容需验证

#### Scene C UI transformation

- 使用中置 modal 展示标题与掩码内容
- 支持搜索
- 支持验证后查看完整内容
- 临近到期时叠加时效提示

#### Scene C Rationale

- 长时备忘不应常显，否则带来无关干扰与隐私风险
- 标题优先、内容谨慎披露，体现按需访问原则

#### Scene C AI differentiator

1. 自动识别并掩码敏感字段。
2. 自动附加“3天后到期”等时效提示。

### 场景 D：Safety-Prioritized Proactive Reminder

#### Scene D Runtime context

- 系统主动提醒
- 关键变量包括时间接近度、驾驶状态、优先级
- 目标是提醒有效且不额外干扰驾驶

#### Scene D System decision

- `memo_mode = reminder`
- 行驶中优先 `voice_only`
- 驻车时显示可操作面板
- 优先展示时间与事件，人物/地点按需附加

#### Scene D UI transformation

- 预提醒采用顶部半透明极简弹窗
- 当天提醒在驻车或低负荷时显示操作按钮
- 行驶中保留语音提醒，不显示复杂 UI

#### Scene D Rationale

- 提醒是系统主动发起的高风险交互，必须安全优先
- 行驶中不强求视觉确认，驻车后再开放操作

#### Scene D AI differentiator

1. 按用户驾驶节律调整提醒提前量。
2. 精简事件文本，并补充 ETA / 天气等上下文。

---

## 6. 推荐系统架构写法

### 整体 pipeline

1. **Multi-source runtime input**
   - 用户文本/语音输入
   - 驾驶数据
   - 环境/视觉数据
   - 冲突信息
2. **Semantic interpretation and normalization**
   - 动作提取
   - 意图分类
   - 备忘标准化
3. **Scene synthesis**
   - 聚合为统一 `ui_scene_state`
4. **UI reconfiguration**
   - 根据 `layout_mode / attention_mode / interaction_mode / privacy_level` 重构界面
5. **Feedback loop**
   - 用户点击/语音反馈
   - 系统更新状态
   - 重新生成 scene

### 可采用的公式化表达

定义系统时刻 $t$ 的运行时上下文：

$$
S_t = f(I_t, O_t, D_t, U_t)
$$

其中：

- $I_t$：用户输入
- $O_t$：Agent 输出语义结果
- $D_t$：驾驶与环境上下文
- $U_t$：当前用户意图与操作状态

进一步输出界面配置：

$$
UI_t = g(S_t) = \{layout, interaction, disclosure, prompts, actions\}
$$

这可以直接对应代码中的：

- `build_standard_memo(...)`
- `resolve_driving_state(...)`
- `recommend_layout(...)`
- `build_scene_from_record(...)`

### 论文中建议强调的机制名词

1. **Runtime Scene Synthesis**
2. **Attention-Adaptive Interaction Downgrading**
3. **Safety-Preserving Information Transformation**
4. **Scene-Driven UI Recomposition**

---

## 7. 推荐论文结构

### 1. Introduction

- 车载系统越来越智能，输入输出越来越多。
- 驾驶员注意力是动态变化的。
- 静态车机 UI 无法根据运行时语境重构界面。

### 2. Related Work

- in-vehicle HMI 与驾驶分心研究
- adaptive / context-aware interfaces
- AI-mediated interaction / agent-based UI
- personal information management / reminders in mobile settings

### 3. Motivation / Formative Analysis

- **C1. Attention variability**
- **C2. Heterogeneous task demands**
- **C3. Safety vs. utility vs. privacy**

### 4. Design Goals

- **G1 Safety-aware presentation**
- **G2 Task-fit information shaping**
- **G3 Runtime adaptability**
- **G4 Explainable scene-to-UI mapping**
- **G5 Seamless multimodal interaction**

### 5. System Design

- scene state model
- adaptation rules
- information transformation layer
- renderer architecture
- feedback loop

### 6. Interaction Scenarios

- context
- decision
- transformation
- rationale

### 7. Evaluation

- 自适应 UI 与固定 UI 的比较实验
- 专家评审 / heuristic evaluation
- 如条件允许，再做小规模驾驶模拟用户研究

### 8. Discussion

- 泛化性
- 安全边界
- 当前规则驱动策略的局限
- 从规则到学习式自适应的未来方向

---

## 8. 推荐 contribution 写法

### Contribution 1

We propose a **scene-driven adaptive in-vehicle UI framework** that translates runtime system input/output context into dynamic interface configurations.

### Contribution 2

We introduce an **attention-aware interaction downgrading strategy** that continuously adapts layout, interaction, and information density across parked, low-speed, and driving conditions.

### Contribution 3

We present a **safety- and privacy-preserving information transformation layer** that reformulates raw system outputs into scene-appropriate summaries, structured notes, masked sensitive views, and proactive reminder cues.

### Contribution 4

We implement the full pipeline in a working end-to-end prototype and demonstrate it through four representative in-vehicle scenarios: driving-time inspiration capture, low-speed notebook review, verified long-term memo retrieval, and safety-prioritized proactive reminders.

---

## 9. 推荐评估设计

### 方案 A：固定 UI vs 自适应 UI 对比

#### 比较对象

- Baseline：固定布局、固定信息密度、固定交互方式的车机 UI
- Ours：scene-driven adaptive UI

#### 任务集合

- 驾驶中记录灵感
- 低速查看会议笔记
- 驻车查看敏感长时备忘
- 行驶/驻车状态下处理主动提醒

#### 测量维度

- perceived distraction
- mental workload
- task appropriateness
- response clarity
- user preference
- trust / perceived safety
- information recall accuracy
- task completion time

### 方案 B：场景 walkthrough + 专家评审

- 适配合理性
- 安全性
- 创新性
- 可解释性
- 任务/上下文匹配度

### 方案 C：小规模用户研究

- 视频对比 study
- Wizard-of-Oz 场景实验
- 驾驶模拟器中的简化任务实验

### 建议优先级

若时间有限，优先做：

1. **Baseline 对比实验**
2. **专家评审**

---

## 10. 论文中最值得展示的图

### Figure 1 — Problem Overview

静态车机 UI 在不同驾驶负荷与任务类型下的不适配，对比 scene-driven adaptive UI 的动态重构。

### Figure 2 — System Pipeline

`Runtime context -> Semantic normalization -> Scene state -> Adaptive rendering -> Feedback loop`

### Figure 3 — Four Scenario Instantiations

- inspiration driving
- notebook low-speed/parked
- long-term memo retrieval
- proactive reminder

### Figure 4 — Scene Model Mapping

输入字段：`driving_state`、`memo_mode`、`privacy_level`、`priority`、`has_conflict`。  
输出字段：`layout_mode`、`interaction_mode`、`attention_mode`、`information density`、`visual disclosure`。

### Figure 5 — Attention-Aware Degradation Strategy

展示从 `parked -> low_speed -> driving` 时，信息展示、布局面积、手动操作权限、语音依赖程度如何连续变化。

---

## 11. 建议在文中使用的论文化命名

| 代码模块 | 论文表达 |
| --- | --- |
| `memo_view_model_service.py` | Task Normalization Layer |
| `driving_scene_service.py` | Driving Context Interpreter |
| `ui_scene_service.py` | Scene Abstraction and UI Orchestration Layer |
| `reminder_scheduler_service.py` | Reminder Timing and Action Scheduler |
| `renderers.js` | Runtime Adaptive Renderer |
| `app.js` | Interaction Runtime Controller |
| `web_demo.py` | Interactive Prototype Backend |

---

## 12. 当前最需要补强的投稿要点

### 1. 强化实时适配表达

- 这不是固定规则页面跳转。
- 这是对运行时上下文的持续监听与 scene 重建。

### 2. 给出明确的 context-to-UI mapping 表

| Context | UI Adaptation |
| --- | --- |
| driving + inspiration | top banner, title/time/location only, voice-only |
| low_speed + notebook | right panel, structured content, no manual edit |
| parked + notebook | fullscreen, full content, editable |
| parked + long_term + sensitive | center modal, masked content, verification |
| driving + reminder | voice-first or voice-only |
| parked + urgent reminder | actionable panel with quick actions |

### 3. 尽快确定 evaluation 路线

投稿前最关键的不是继续堆功能，而是明确评估方式。

### 4. 强调通用性

- 虽然当前实例聚焦 memo/reminder。
- 但 scene-driven adaptation 机制可推广到通知、消息、导航附加提示等车载信息任务。

---

## 13. 可直接复用的一段摘要式表述

> We present a context-adaptive in-vehicle interface system that continuously translates runtime agent outputs, driving conditions, privacy requirements, and reminder urgency into scene-level UI decisions. Instead of presenting a fixed interface, the system dynamically reconfigures layout, interaction modality, and information disclosure to better match the driver’s available attention and task needs. We instantiate this approach in four representative memory and reminder scenarios and show how scene-driven adaptation can support safer and more appropriate in-vehicle interaction.

---

## 14. 本文档对应的代码基础

本方案已与以下现有实现对齐：

- `docs/UI_design2.txt`
- `docs/backend_design_analysis_for_frontend_agent.md`
- `docs/ui_runtime_logic.md`
- `backend/app/services/ui_scene_service.py`
- `backend/app/services/driving_scene_service.py`
- `backend/app/services/memo_view_model_service.py`
- `backend/app/web_demo.py`
- `backend/app/static/js/renderers.js`
- `backend/app/static/js/app.js`

后续若继续完善论文与 demo，应优先保持“设计叙事 - scene model - runtime rendering - evaluation plan”四者一致。

---

## 15. 摘要写作思路

摘要建议按四句逻辑：

1. 问题：车载系统输出增加，但驾驶员注意力与任务需求动态变化，静态 UI 不适配。
2. 方法：提出 scene-driven adaptive interface，将系统当前输入输出转译为统一场景状态，并动态配置布局、交互和信息可见性。
3. 实现：在备忘与提醒任务中实现，覆盖灵感记录、笔记查看、长时备忘和主动提醒四类场景。
4. 结果：通过用户研究或专家评估表明，该方法提高了任务适配性、可理解性与感知安全性。

---

## 16. 必须避免的写法

### 不要过度强调

- “我们用了很多 agent”
- “后端很复杂”
- “有很多 JSON 文件和 worker”
- “这是一个功能很全的备忘系统”

### 要重点强调

- runtime context 如何驱动界面重构
- 安全与可用性如何被共同优化
- scene model 如何作为 AI 与前端之间的可解释桥梁
- 该机制为何优于静态 UI

---

## 17. 最稳妥的投稿定位

### 推荐定位

UIST systems paper / interaction technique + end-to-end prototype

而不是：

- 纯算法论文
- 纯产品论文
- 纯工程实现论文

---

## 18. 当前最推荐的一句话贡献

> We propose a scene-driven adaptive in-vehicle UI framework that dynamically reconfigures layout, interaction, and information presentation from runtime system context to support safe memory and reminder interactions while driving.

---

## 19. 后续写作任务优先级

1. 写一版 UIST 风格 `Introduction`
2. 写 `Contributions`
3. 写 `Design Goals`
4. 写 `System Overview`
5. 将四个场景改写成论文式 interaction scenarios
6. 设计评估方案与 baseline
7. 统一 figure 规划与 caption

---

## 20. 对后续写作的约束

- 不要把论文写成功能说明书
- 不要按“场景一/场景二”堆功能点
- 优先突出“runtime context -> scene state -> adaptive UI”主线
- 所有场景描述都必须回到：context / decision / transformation / rationale
- 论文语气应偏 HCI / UIST，而非工程说明文档

---

## 21. 可直接复用的中文总述

本工作提出了一种面向车载场景的运行时自适应界面机制。系统不再使用固定布局和固定功能展示，而是根据当前输入输出数据、驾驶状态、任务类型、紧急度、隐私级别以及冲突信息，实时合成统一场景状态，并据此动态调整界面布局、交互方式与信息呈现策略。该机制特别关注驾驶员注意力受限时的安全需求，通过信息摘要化、交互降级、敏感信息遮挡与提醒延迟等方式，在保证任务可完成性的同时降低视觉与操作负担。基于此，我们实现了一个覆盖灵感记录、电子笔记本、长时备忘和系统提醒四类代表场景的端到端原型，为 UIST 风格的交互系统论文提供了清晰的设计主线。

