# System3.0 前端 UI 运行逻辑说明

本文档说明当前 `System3.0` Demo 前端界面的实际运行逻辑，重点描述：

- 页面是如何启动的
- 前后端如何通信
- 页面如何根据后端场景数据动态切换布局
- 用户操作如何影响界面与后端状态
- 当前 Demo 的边界与限制

---

## 1. 整体运行方式

当前 UI 采用**原生 HTML + CSS + JavaScript 单页模式**，由后端 `backend/app/web_demo.py` 直接托管。

### 1.1 启动入口

后端启动后：

- 访问 `/` 时返回 `backend/app/static/index.html`
- 访问 `/static/*` 时返回对应静态资源
- 访问 `/api/*` 时返回 JSON 数据

因此当前 Demo 的运行形态是：

**一个轻量 Python Web 服务 + 一个前端单页 + 一组轮询/交互 API**。

---

## 2. 前端文件结构与职责

当前新增前端文件位于 `backend/app/static/`。

### 2.1 页面入口

#### `backend/app/static/index.html`

负责定义页面骨架，分为两大区域：

1. **左侧控制栏**
   - 品牌区
   - 输入控制台
   - 备忘列表与筛选

2. **右侧主舞台**
   - 顶部场景状态栏
   - 当前主场景展示区
   - 动作建议 / 辅助状态 / 系统提示
   - Memo 详情区
   - 操作回执日志区

它本身不包含业务逻辑，只负责挂载 DOM 容器，并加载 `app.js`。

---

### 2.2 状态管理

#### `backend/app/static/js/state.js`

前端运行时状态统一保存在 `store` 中，核心字段包括：

- `scene`
  - 当前主场景对象，来源于 `/api/scene`
- `memos`
  - 当前备忘列表，来源于 `/api/memos`
- `selectedMemoId`
  - 当前选中的 memo id
- `selectedMemoDetail`
  - 当前详情数据，来源于 `/api/memo`
- `reminderState`
  - 提醒动作执行后的临时状态
- `unlockedMemoIds`
  - 已通过验证解锁的敏感 memo 集合
- `pollTimer`
  - 场景轮询定时器
- `pollIntervalMs`
  - 轮询周期，当前为 `3000ms`
- `lastProcessResult`
  - 最近一次 `/api/process` 的返回结果

该文件的作用是让场景、列表、详情、提醒和验证状态能在多个渲染函数之间共享。

---

### 2.3 API 封装

#### `backend/app/static/js/api.js`

该文件统一封装所有前端调用的后端接口，避免在页面逻辑中直接写大量 `fetch(...)`。

当前封装的接口包括：

- `fetchScene()` → `GET /api/scene`
- `fetchMemos()` → `GET /api/memos`
- `fetchMemoDetail()` → `GET /api/memo`
- `processText()` → `POST /api/process`
- `verifyMemo()` → `POST /api/verify`
- `reminderAction()` → `POST /api/reminder/action`
- `fetchConflict()` → `GET /api/conflict`
- `resolveConflict()` → `POST /api/conflict/resolve`
- `rebuildScene()` → `POST /api/rebuild-scene`

其中 `request(...)` 是统一请求函数：

- 自动附带 `Content-Type: application/json`
- 自动解析 JSON
- 对非 2xx 状态抛出异常

因此，前端所有业务动作最终都会收敛到这些 API 调用上。

---

### 2.4 渲染层

#### `backend/app/static/js/renderers.js`

该文件负责把 `store` 中的数据转换成 HTML，并写入页面。

主要分为四类渲染：

1. **主场景渲染**
   - `renderScene(state)`
   - 更新场景标题、驾驶状态、布局模式、交互模式
   - 渲染主卡片、动作建议、辅助卡片、状态标志

2. **备忘列表渲染**
   - `renderMemos(state)`
   - 渲染左侧 memo 列表
   - 根据 `selectedMemoId` 高亮当前选中项

3. **详情渲染**
   - `renderMemoDetailPanel(state)`
   - 渲染 memo 详情区
   - 支持显示掩码内容、结构化要点、高亮关键词

4. **日志渲染**
   - `appendLog(message)`
   - 在操作回执区写入时间戳日志

---

### 2.5 页面逻辑控制器

#### `backend/app/static/js/app.js`

这是整个前端的主控制文件，负责：

- 页面初始化
- 首次拉取数据
- 事件绑定
- 定时轮询
- 调用 API 并刷新 UI

可以把它理解为当前前端的“调度器”。

---

## 3. 页面启动后的运行流程

## 3.1 页面加载

浏览器打开首页后，`index.html` 会加载 `app.js`，然后执行：

- `bootstrap()`

### `bootstrap()` 当前执行顺序

1. `bindEvents()`
   - 绑定所有按钮、输入框、列表项的事件

2. `refreshScene()`
   - 获取当前最新场景
   - 渲染主场景区

3. `refreshMemos()`
   - 获取当前备忘列表
   - 渲染左侧列表
   - 如果列表非空，自动选中第一条 memo

4. 如果已有选中的 memo：
   - `openMemoDetail(selectedMemoId)`
   - 拉取详情并渲染右下区域

5. 追加日志：
   - “System3.0 前端已连接。”

6. 启动轮询：
   - 每 `3000ms` 执行一次 `refreshScene()`

这意味着前端在加载完成后，会立刻形成一个完整闭环：

**当前场景 + 列表 + 当前详情 + 后续自动刷新**。

---

## 4. 场景驱动逻辑

当前 UI 的核心不是传统菜单切页，而是由后端返回的 `scene` 对象直接驱动。

### 4.1 主数据源

前端主界面以 `/api/scene` 为最高优先级数据源。

返回对象中最关键的字段有：

- `scene_id`
- `scene_type`
- `driving_state`
- `layout_mode`
- `interaction_mode`
- `primary_card`
- `secondary_cards`
- `action_hints`
- `status_flags`
- `memo`

### 4.2 布局切换逻辑

在 `renderScene(state)` 中，页面容器的 class 会被更新为：

- `scene-layout-${layout_mode}`
- `driving-${driving_state}`

例如：

- `scene-layout-top_banner`
- `scene-layout-right_panel`
- `scene-layout-fullscreen`
- `scene-layout-center_modal`
- `scene-layout-voice_only`

CSS 再根据这些 class 切换布局表现。

也就是说，**布局不是前端自己猜的，而是后端场景服务给建议，前端按建议渲染**。

---

## 5. 主卡片的运行逻辑

主卡片由 `primary_card.card_type` 决定渲染分支。

### 5.1 灵感记录

当 `card_type = memo_inspiration` 时：

- 显示“短时备忘 · 灵感记录”样式
- 展示标题、时间、地点、重要级别
- 展示展开内容区域
- 显示自动收起秒数

对应后端语义：

- 高频驾驶场景
- 快速记录
- 信息密度低
- 以 glanceable / voice 为主

---

### 5.2 电子笔记本

当 `card_type = memo_notebook` 时：

- 显示完整内容
- 如有 `structured_points`，则按有序列表展示
- 根据 `editable` 显示“可编辑 / 只读”状态

对应后端语义：

- 驻车或低速场景
- 允许查看更多内容
- 支持较高信息密度

---

### 5.3 长时备忘

当 `card_type = long_term_memo` 时：

- 默认显示 `content_masked`
- 如果该 memo 已解锁，则显示 `content_full`
- 显示“需验证 / 可直接查看”状态
- 如有 `expiry_hint` 则一起显示

对应后端语义：

- 敏感信息保护
- 解锁前只展示掩码内容
- 驾驶中优先限制高风险展示

---

### 5.4 系统提醒

当 `card_type = system_reminder` 时：

- 显示事件、时间、人物、地点
- 显示天气或倒计时提示
- 渲染提醒动作按钮

对应后端语义：

- 到时提醒
- 驾驶态可能只保留语音确认
- 驻车态可显示更多交互按钮

---

## 6. 备忘列表与详情联动逻辑

## 6.1 列表来源

左侧列表来自 `/api/memos`。

前端支持两个筛选条件：

- `memo_mode`
- `keyword`

用户切换类型或输入关键词后，会重新调用 `refreshMemos()`。

---

## 6.2 列表项点击

点击某条 memo 后：

1. 读取 `data-memo-id`
2. 调用 `openMemoDetail(memoId)`
3. 请求 `/api/memo?memo_id=...`
4. 写入 `store.selectedMemoDetail`
5. 重新渲染：
   - 左侧列表高亮
   - 右下详情区

因此当前实现是：

**列表负责选中，详情区负责展开。**

---

## 6.3 详情区显示内容

详情区展示的信息包括：

- memo 类型
- 标题
- 重要级别
- 隐私级别
- 时间、地点、标签、时效
- 内容
- 结构化要点
- 高亮关键词
- 操作按钮

详情区按钮主要有两个：

1. **验证查看完整内容**
2. **基于该记录重建场景**

---

## 7. 用户操作逻辑

## 7.1 提交输入

输入区点击“提交到系统”后，执行 `handleSubmitProcess()`：

1. 获取文本框内容
2. 调用 `POST /api/process`
3. 后端处理链执行
4. 返回新的 `scene`
5. 前端立即刷新：
   - 主场景
   - memo 列表
   - 新生成 memo 的详情
6. 记录操作日志

这代表：

**输入不是只更新列表，而是会直接推动当前主场景切换。**

---

## 7.2 敏感内容验证

点击详情区验证按钮后，执行 `handleVerifyMemo(memoId)`：

1. 调用 `POST /api/verify`
2. 当前 Demo 默认使用 `voice` 验证方式
3. 验证通过后，把 `memoId` 写入 `store.unlockedMemoIds`
4. 重新渲染主卡片和详情区

也就是说，当前前端并不会直接修改 memo 原始数据，而是通过“已解锁集合”控制显示内容。

---

## 7.3 提醒动作

点击 reminder 卡片按钮或 action hint 按钮时，执行 `handleReminderAction(action)`：

1. 从 `store.scene.memo` 和 `store.reminderState` 组合提醒状态
2. 调用 `POST /api/reminder/action`
3. 保存后端返回的最新 reminder 状态到 `store.reminderState`
4. 输出日志

当前 Demo 中该状态主要用于演示动作闭环，未完全持久化到文件。

---

## 7.4 场景重建

点击“基于该记录重建场景”后，执行 `handleRebuildScene(memoId)`：

1. 调用 `POST /api/rebuild-scene`
2. 对长时备忘，附带 `user_intent = view_long_term`
3. 后端重新基于该 memo 计算场景
4. 返回新的 `scene`
5. 前端重新渲染主舞台

这个机制主要用于：

- 从列表切回某条记录对应的场景
- 主动查看某条长时备忘
- 将“详情查看”同步回“主界面场景”

---

## 7.5 冲突处理

如果 `secondary_cards` 中存在 `conflict_summary`：

- 前端会渲染冲突摘要卡
- 同时把 `resolution_options` 渲染为按钮

点击冲突动作按钮后，执行 `handleConflictResolution(action)`：

1. 从当前 memo 中读取：
   - `source_request_maker`
   - `source_start_time`
2. 构造对应输出目录
3. 调用 `POST /api/conflict/resolve`
4. 调用 `refreshScene()`
5. 调用 `refreshMemos()`
6. 输出日志

因此冲突处理属于：

**二级卡片触发 → 后端更新 → 主场景再刷新**。

---

## 8. 轮询逻辑

当前 UI 没有使用 WebSocket，而是使用轮询。

### 当前策略

- 启动时调用一次 `refreshScene()`
- 然后每 `3s` 调用一次 `refreshScene()`

### 轮询带来的效果

1. 后端全局 `ui_scene_state.json` 更新后，前端可以自动感知
2. 如果用户刚提交过文本，场景会较快同步
3. 如果后端外部有其他流程更新场景，页面也能自动看到变化

### 当前轮询范围

轮询只针对主场景，不自动轮询 memo 列表。

这是一个有意的设计：

- `/api/scene` 是主界面最高优先级数据源
- 列表只在用户刷新、筛选、搜索、提交处理、冲突处理后主动更新

这样能减少不必要请求，并突出“场景优先”的设计逻辑。

---

## 9. 驾驶场景自适应逻辑

当前 UI 的“动态自适应”主要体现为三层：

### 9.1 后端决定语义

后端根据 `driving_state`、`memo_mode`、`priority`、`privacy_level` 给出：

- `layout_mode`
- `interaction_mode`
- `attention_mode`

### 9.2 前端决定呈现

前端不重新推理这些状态，而是：

- 根据 `layout_mode` 切布局
- 根据 `card_type` 切组件
- 根据 `status_flags` 和 `action_hints` 切交互入口

### 9.3 样式决定驾驶感

CSS 中通过如下 class 进一步强化驾驶态差异：

- `driving-driving`
- `driving-low_speed`
- `driving-parked`

例如：

- `voice_only` 时隐藏侧边辅助列
- `top_banner` 时主卡片更偏横向条幅
- `fullscreen/right_panel` 时展示更多信息密度

所以这个 UI 的核心创新点不只是换皮肤，而是：

**后端场景推理 + 前端模板切换 + 样式层驾驶态降级**。

---

## 10. 日志与反馈逻辑

页面底部右侧的“操作回执”区用于记录所有关键动作，例如：

- 页面初始化成功
- 场景刷新
- 打开某条 memo
- 提交文本成功
- 提醒动作已执行
- 验证通过/失败
- 冲突处理已提交

日志的作用不是业务存储，而是：

- 让 Demo 演示时更清晰
- 便于观察当前 UI 做了什么
- 帮助调试异步交互流程

---

## 11. 当前 UI 的运行边界

虽然前端已经形成完整 Demo 闭环，但当前仍有一些限制：

### 11.1 编辑功能只是入口

当前 notebook 的“编辑备忘”只记录日志，还没有真实写回接口。

### 11.2 reminder 动作以演示为主

`/api/reminder/action` 已可返回新状态，但不保证完整持久化。

### 11.3 验证是 Demo 级

`/api/verify` 当前是模拟验证：

- `voice` 默认通过
- 或 PIN `1234`

### 11.4 场景轮询优先于列表轮询

主界面更强调场景同步，而不是后台实时刷新整个 memo 仓库。

### 11.5 前端没有自行推断业务逻辑

前端依赖后端给定的：

- 场景类型
- 布局模式
- 卡片类型
- 动作建议

这保证了前后端逻辑一致，但也意味着当前 UI 的“智能性”主要来自后端场景聚合。

---

## 12. 一句话总结当前运行逻辑

当前 UI 的运行逻辑可以概括为：

> 前端加载后先获取当前场景和备忘列表，再通过轮询持续监听 `/api/scene`；后端根据 memo、驾驶状态、提醒与冲突生成统一场景对象，前端再依据 `layout_mode + card_type + action_hints + status_flags` 动态切换布局、展示内容和交互入口，从而形成一个面向车机场景的自适应 Demo 界面。

---

## 13. 相关代码索引

- `backend/app/web_demo.py`
- `backend/app/static/index.html`
- `backend/app/static/js/app.js`
- `backend/app/static/js/api.js`
- `backend/app/static/js/renderers.js`
- `backend/app/static/js/state.js`
- `backend/app/static/styles/main.css`
- `backend/app/services/ui_scene_service.py`
- `backend/app/services/memo_view_model_service.py`
- `backend/app/services/driving_scene_service.py`
- `backend/app/services/reminder_scheduler_service.py`

