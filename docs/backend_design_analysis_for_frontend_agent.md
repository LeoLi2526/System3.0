# System3.0 后端设计现状说明（供后续前端实现 Agent 使用）

## 1. 文档目的

本文档用于说明当前 `System3.0` 的后端设计现状、已落地能力、接口结构、数据流、状态模型与待补项，供后续 Agent 基于现有后端能力继续实现前端页面与交互。

本文档重点不是重复产品需求，而是回答下面几个问题：

- 当前后端已经能给前端提供什么
- 前端应优先对接哪些接口和字段
- 当前场景状态是如何生成的
- 还有哪些地方是 Demo 级实现，需要前端或后续 Agent 注意

---

## 2. 当前后端总体架构

当前系统已经从原始 CLI 串行处理链，扩展为“**处理链 + 场景服务层 + 轻量 Web API**”的结构。

### 2.1 主处理链

主处理链仍然沿用原有 Worker 架构：

`main.py` → `workers/supervisor.py` → `workers/route_execute.py`

其中：

- `main.py`
  - 仍保留 CLI 入口
  - 已支持 `AUTO_CONFIRM` 非阻塞模式
- `workers/supervisor.py`
  - 负责动作提取、分类、筛选、执行编排
  - 已新增 `process_request(...)`，可被 API 直接调用
- `workers/route_execute.py`
  - 负责根据分类结果执行具体 worker
  - 对 memo 类结果追加落盘、冲突、驾驶态、场景聚合处理

### 2.2 新增服务层

当前新增了 4 个直接服务前端的数据服务：

- `backend/app/services/memo_view_model_service.py`
- `backend/app/services/driving_scene_service.py`
- `backend/app/services/reminder_scheduler_service.py`
- `backend/app/services/ui_scene_service.py`

它们的职责分别是：

1. **Memo 标准化服务**
   - 原始 memo 输出转为统一前端模型
   - 识别 `memo_mode`、`privacy_level`、`importance`
   - 构造卡片与列表项

2. **驾驶场景服务**
   - 根据驾驶数据判定 `parked / low_speed / driving`
   - 给出布局与交互建议

3. **提醒调度服务**
   - 为 reminder 类型 memo 构造提醒状态
   - 支持提醒动作状态流转

4. **UI 场景聚合服务**
   - 将 memo、驾驶数据、视觉数据、冲突数据聚合成统一 `ui_scene_state`
   - 可回收历史记录并重建场景

### 2.3 Web API 层

当前已新增：

- `backend/app/web_demo.py`

该文件基于标准库 `http.server` 提供轻量 API，并默认启用：

- `auto_confirm`
- 非阻塞处理链
- 面向前端轮询的 JSON 返回

仓库内已有记忆约束：

- Web Demo 位于 `backend/app/web_demo.py`
- 处理链调用时必须开启 `auto_confirm`
- 静态页未来建议位于 `backend/app/static/`

---

## 3. 当前后端数据流

### 3.1 输入到场景输出的链路

当前完整链路可概括为：

1. 用户提交文本或语音转写
2. `SupervisorWorker.process_request(...)`
3. `ActionExtractorWorker` 提取动作
4. `IntelligentActionClassifier` 分类动作
5. `RouteExecuter.execute(...)` 执行目标 worker
6. 若是 memo 类结果：
   - 保存原始 memo JSON
   - 生成 `camera_data.json`
   - 生成 `driving_data.json`
   - 生成 `conflict_reminder.json`
   - 标准化 memo
   - 生成 `ui_scene_state.json`
   - 必要时生成 `reminder_state.json`
7. `web_demo.py` 对外暴露最新场景与 memo 数据

### 3.2 当前输出目录

memo 类结果按用户和时间组织在：

`output/memo_extraction/{request_maker}/{start_time}/`

单条记录目录内通常会包含：

- `action_xxx.json`：主 memo 数据
- `camera_data.json`：环境/视觉摘要
- `driving_data.json`：驾驶状态数据
- `conflict_reminder.json`：冲突提醒信息
- `memo_view.json`：标准化后的 memo 视图数据
- `ui_scene_state.json`：该记录对应的聚合场景
- `reminder_state.json`：仅 reminder 类型存在

同时，系统还会在：

- `output/memo_extraction/ui_scene_state.json`

维护一份“最新全局场景”。前端若只关心当前主界面，可直接取这份状态。

---

## 4. 前端最应关注的后端能力

从前端实现角度，当前最重要的不是底层 worker，而是以下三层能力：

### 4.1 统一场景状态 `ui_scene_state`

这是前端主页面最核心的依赖对象。

当前由：

- `backend/app/services/ui_scene_service.py`

生成，结构已基本满足前期需求文档中的统一状态模型。

### 4.2 标准化 memo 模型

当前由：

- `backend/app/services/memo_view_model_service.py`

统一生成。前端不应直接依赖原始 `action_xxx.json` 的字段，而应优先依赖标准化后的：

- `memo`
- `primary_card`
- memo list item

### 4.3 Web API

当前前端可直接通过 `backend/app/web_demo.py` 对接 JSON API，而不必调用内部 worker。

---

## 5. 已实现的核心状态模型

## 5.1 统一场景对象

当前 `UISceneService.build_scene_from_record(...)` 生成的场景对象结构如下：

```json
{
  "scene_id": "memo_inspiration_driving",
  "scene_type": "memo|reminder|long_term_memo|system",
  "driving_state": "driving|low_speed|parked",
  "attention_mode": "voice_only|glanceable|minimal|full",
  "layout_mode": "top_banner|right_panel|center_modal|fullscreen|voice_only",
  "interaction_mode": "voice_only|voice_and_touch|touch_only|read_only",
  "priority": "low|medium|high|critical",
  "privacy_level": "normal|sensitive|verified_required",
  "timestamp": "2026-03-24 10:00:00",
  "primary_card": {},
  "secondary_cards": [],
  "action_hints": [],
  "status_flags": {},
  "memo": {},
  "reason": "",
  "evidence": ""
}
```

### 字段用途说明

- `scene_id`
  - 前端最适合用来切具体页面模板
  - 例如：`memo_inspiration_driving`、`long_term_memo_view`
- `scene_type`
  - 控制大类 UI：普通 memo、提醒、长时备忘、系统空闲
- `driving_state`
  - 驱动交互降级与布局压缩
- `attention_mode`
  - 控制页面信息密度
- `layout_mode`
  - 直接影响布局模板选择
- `interaction_mode`
  - 告诉前端哪些按钮应禁用或隐藏
- `primary_card`
  - 主展示卡片
- `secondary_cards`
  - 过期提示、冲突摘要等辅卡
- `action_hints`
  - 前端按钮/语音入口建议
- `status_flags`
  - 一组便于前端直接判断的布尔状态
- `memo`
  - 标准化后的完整 memo 数据

---

## 5.2 标准化 memo 模型

当前标准化模型由 `MemoViewModelService.build_standard_memo(...)` 生成，核心字段包括：

```json
{
  "id": "action_20260311_xxx",
  "title": "商务-客户需求",
  "memo_mode": "inspiration|notebook|long_term|reminder",
  "tag": "商务|生活|学习",
  "importance": "low|medium|high|critical",
  "priority_score": 80,
  "privacy_level": "normal|verified_required",
  "is_sensitive": true,
  "verification_required": true,
  "masked_fields": ["password", "phone"],
  "content_masked": "掩码内容",
  "content_full": "完整内容",
  "structured_points": [],
  "highlight_terms": [],
  "expiry_time": "",
  "expiry_hint": "",
  "is_near_expiry": false,
  "ui_meta": {
    "layout_preference": "top_banner",
    "expandable": true,
    "editable": false,
    "tts_available": true,
    "auto_collapse_seconds": 3,
    "time_text": "14:32",
    "location_text": "徐汇商圈"
  }
}
```

### 前端使用建议

- 标题、摘要展示优先使用：
  - `title`
  - `content_masked`
  - `structured_points`
- 敏感数据相关展示优先使用：
  - `privacy_level`
  - `verification_required`
  - `content_masked`
- 按钮可用性优先使用：
  - `ui_meta.editable`
  - `ui_meta.tts_available`
- 卡片折叠/展开行为优先使用：
  - `ui_meta.expandable`
  - `ui_meta.auto_collapse_seconds`

---

## 5.3 当前 memo_mode 判定逻辑

系统已支持 4 类 memo：

- `inspiration`
- `notebook`
- `long_term`
- `reminder`

当前主要是规则判定：

- `category == reminder` 或存在提醒时间 → `reminder`
- 含账号、密码、银行卡、验证码等长期敏感信息 → `long_term`
- 内容结构化明显 → `notebook`
- 内容较短、偏灵感记录 → `inspiration`

这意味着：

1. 前端已经可以按 `memo_mode` 切四大页面类型
2. 但这仍是规则版，不是强模型分类
3. 前端不要假设所有 memo_mode 都绝对准确，应允许 fallback UI

建议前端兜底策略：

- 未知或异常值统一按 `notebook` 兜底展示

---

## 6. 驾驶状态与布局策略

当前驾驶状态由 `DrivingSceneService` 负责解析，最低规则如下：

- 无有效轨迹或车速 ≤ 0 → `parked`
- 车速 ≤ 30 → `low_speed`
- 车速 > 30 → `driving`

系统同时会推导：

- `attention_mode`
- `interaction_mode`
- `layout_mode`

### 当前可直接供前端消费的结果

- `driving_state`
- `attention_mode`
- `layout_mode`
- `interaction_mode`

### 前端建议映射

#### 1. `driving_state = driving`

- 优先使用：`top_banner` / `voice_only`
- 手动交互弱化或隐藏
- 展示高优先级、低复杂度信息

#### 2. `driving_state = low_speed`

- 可使用：`right_panel`
- 允许有限触控
- 可展开更多内容，但不建议全屏编辑

#### 3. `driving_state = parked`

- 可使用：`fullscreen` / `center_modal` / `right_panel`
- 支持完整内容查看与编辑

---

## 7. 当前卡片模型

## 7.1 inspiration 卡片

由 `MemoViewModelService.build_card(...)` 生成：

```json
{
  "card_type": "memo_inspiration",
  "title": "商务-客户需求",
  "time_text": "14:32",
  "location_text": "徐汇商圈",
  "summary": "记录成功",
  "tag": "商务",
  "importance": "high",
  "expandable": true,
  "expanded_content": "完整灵感内容",
  "auto_collapse_seconds": 3
}
```

适合前端用作：

- 驾驶中顶部轻卡片
- 右侧轻提示卡

## 7.2 notebook 卡片

```json
{
  "card_type": "memo_notebook",
  "title": "会议-车机优化",
  "content": "完整内容",
  "structured_points": [],
  "time_text": "2026-03-16 14:32",
  "location_text": "XX停车场",
  "editable": true,
  "read_aloud_available": true
}
```

适合前端用作：

- 驻车大面板
- 低速侧栏

## 7.3 long_term 卡片

```json
{
  "card_type": "long_term_memo",
  "title": "宽带账号",
  "content_masked": "已掩码内容",
  "content_full": "完整内容",
  "is_sensitive": true,
  "verification_required": true,
  "expiry_hint": "即将到期",
  "searchable": true
}
```

适合前端用作：

- 长时备忘列表详情页
- 敏感信息查看页

## 7.4 reminder 卡片

```json
{
  "card_type": "system_reminder",
  "time_text": "15:00",
  "event_text": "发送周报",
  "person_text": "项目经理",
  "location_text": "",
  "countdown_text": "",
  "weather_hint": "",
  "actions": ["done", "delay_10m"],
  "voice_only": true
}
```

适合前端用作：

- 到时提醒卡
- 驾驶场景快捷响应条

---

## 8. 当前 API 设计

当前 Web API 位于：

- `backend/app/web_demo.py`

## 8.1 已实现接口

### `GET /api/scene`

获取当前最新聚合场景。

**前端用途：**

- 主页面轮询
- 统一驱动布局切换

### `GET /api/memos`

查询标准化 memo 列表。

支持参数：

- `memo_mode`
- `keyword`

**前端用途：**

- 备忘列表页
- 分类筛选页
- 搜索页

### `GET /api/memo?memo_id=xxx`

获取单条 memo 详情。

**前端用途：**

- 详情页
- 查看完整内容
- 发起重建场景

### `GET /api/conflict`

获取冲突信息。

支持：

- 指定 `request_maker` + `start_time`
- 或从最新场景的 `secondary_cards` 中推断

**前端用途：**

- 冲突提示页
- 冲突摘要小卡

### `POST /api/process`

提交文本内容，触发处理链。

请求体示例：

```json
{
  "text": "提醒我今天下午3点给项目经理发送周报"
}
```

**前端用途：**

- 输入框提交
- 语音识别完成后提交文本

### `POST /api/conflict/resolve`

提交冲突解决动作。

**前端用途：**

- 冲突处理确认
- 合并、保留、替换等操作

### `POST /api/verify`

长时备忘敏感内容验证。

当前为 Demo 级验证逻辑：

- `verification_method = voice` 默认通过
- 或 `verification_value == 1234` 通过

**前端用途：**

- 敏感内容解锁
- 二次确认弹窗

### `POST /api/reminder/action`

提醒动作状态流转。

例如：

- `done`
- `delay_10m`
- `dismiss`
- `voice_ack`

**前端用途：**

- 提醒卡操作按钮
- 驾驶中语音确认后的状态变更

### `POST /api/rebuild-scene`

根据 `memo_id` 重新构建场景。

**前端用途：**

- 用户从列表进入详情时刷新对应场景
- 冲突解决或查看场景后触发 UI 重算

---

## 9. 当前前端对接建议

## 9.1 主页面建议

主页面建议以：

- `GET /api/scene`

作为最高优先级数据源。

前端逻辑建议：

1. 定时轮询 `/api/scene`
2. 根据 `scene_id + layout_mode + interaction_mode` 切换页面结构
3. 使用 `primary_card` 渲染主卡
4. 使用 `secondary_cards` 渲染冲突/过期/补充信息
5. 使用 `action_hints` 生成按钮或语音提示入口

## 9.2 列表页建议

备忘列表页建议使用：

- `GET /api/memos`

列表点击后：

1. 调用 `GET /api/memo`
2. 再根据需要调用 `POST /api/rebuild-scene`
3. 让主 UI 同步切到对应场景

## 9.3 敏感内容展示建议

对于 `verification_required = true` 的 memo：

- 默认只显示 `content_masked`
- 验证通过后再显示 `content_full`
- 驾驶中若 `interaction_mode = read_only`，建议前端不要直接显示完整明文

## 9.4 提醒操作建议

当前 reminder 动作可调接口，但**尚未完全持久化到具体记录文件**。

这意味着：

- 前端现在可以做交互演示
- 但不能假设刷新后状态一定长期保留

前端应把当前提醒动作视为：

- 已具备演示闭环
- 仍属于待增强的持久化闭环

---

## 10. 当前设计中的关键限制

以下内容对后续前端 Agent 非常重要。

## 10.1 已有 API，但更偏 Demo

当前 `web_demo.py` 已足够支持页面联调，但仍是轻量实现：

- 无鉴权
- 无真正会话层
- 无 websocket
- 当前更适合轮询而不是订阅

因此前端第一阶段建议：

- 采用轮询模式
- 不要预设复杂登录态
- 不要依赖严格事务一致性

## 10.2 敏感验证是模拟实现

`POST /api/verify` 当前是 Demo 级：

- `voice` 直接通过
- PIN 为 `1234` 通过

前端可先实现验证流程和状态切换，但不要把这当真实安全方案。

## 10.3 reminder 动作未完全落盘

`POST /api/reminder/action` 当前能返回更新后的状态，但还没有完全把动作结果写回所有 reminder 文件。

因此前端若做提醒页面：

- 可先展示即时操作反馈
- 刷新恢复逻辑需要容错

## 10.4 当前历史数据样本偏少

现有输出样本里，目前已验证的数据偏向 `inspiration`。

因此：

- `notebook`
- `long_term`
- `reminder`
- `conflict`

这些分支在真实样本覆盖上仍不足。前端实现时应保留兜底 UI，不要强依赖每个字段都完整存在。

---

## 11. 对后续前端 Agent 的落地建议

如果后续 Agent 要实现前端，推荐按下面顺序推进：

### 第一阶段：先跑通主界面

- 启动 `backend/app/web_demo.py`
- 轮询 `/api/scene`
- 根据 `layout_mode` 切 3~4 种基础布局模板
- 渲染 `primary_card`

### 第二阶段：补列表与详情

- 接 `/api/memos`
- 接 `/api/memo`
- 建立 memo 列表页、详情页、敏感信息页

### 第三阶段：补提醒和冲突

- 接 `/api/reminder/action`
- 接 `/api/conflict`
- 接 `/api/conflict/resolve`
- 为 `secondary_cards` 增加冲突/过期提示区域

### 第四阶段：增强真实感

- 根据 `driving_state`、`attention_mode`、`interaction_mode` 做动态禁用/隐藏
- 将 `action_hints` 转成按钮或语音提示文案
- 增加空闲态、无数据态、异常态页面

---

## 12. 推荐的前端最小实现策略

后续前端 Agent 可以优先假设如下策略：

### 页面层级

- 首页：当前场景页
- 列表页：memo 列表
- 详情页：memo 详情
- 验证弹层：敏感内容解锁
- 冲突处理弹层：冲突摘要与解决动作

### 布局模板

至少先做 4 套：

- `top_banner`
- `right_panel`
- `fullscreen`
- `voice_only`

### 状态切换主键

优先顺序建议：

1. `scene_id`
2. `layout_mode`
3. `interaction_mode`
4. `primary_card.card_type`

---

## 13. 当前后端设计总结

当前后端已经不是单纯的离线脚本，而是具备了前端可消费的基础服务形态：

- 有统一场景对象
- 有标准化 memo 模型
- 有基础 API 闭环
- 有驾驶态与布局建议
- 有敏感内容与提醒的演示逻辑
- 有冲突处理后的场景刷新

因此，后续前端 Agent 可以直接基于现有后端先做 Demo 版前端，不必等待后端重构完成。

但也需要明确：

当前后端仍然是“**可联调、可演示、可迭代**”状态，还不是完整生产级服务。前端实现时应：

- 保留字段缺省容错
- 对 reminder/verify 等流程做 Demo 级适配
- 以 `/api/scene` 为主，以 `/api/memos` 和 `/api/memo` 为辅
- 避免把当前规则型逻辑当成最终稳定协议

---

## 14. 相关代码位置索引

后续 Agent 如需继续查看实现，建议优先阅读：

- `backend/app/web_demo.py`
- `backend/app/services/ui_scene_service.py`
- `backend/app/services/memo_view_model_service.py`
- `backend/app/services/reminder_scheduler_service.py`
- `backend/app/services/driving_scene_service.py`
- `workers/route_execute.py`
- `workers/supervisor.py`
- `main.py`

如果要理解原始需求，再结合阅读：

- `docs/frontend_requirements_for_backend_agent.md`
- `docs/Background_design.txt`
