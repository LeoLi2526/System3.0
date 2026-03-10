# Dynamic Car UI（Web）

不改动现有系统代码：此 UI 仅**监听** `output/` 下的固定格式 JSON，并根据车载场景规则动态调整信息的显眼程度与布局。

## 目录
- `backend/`：FastAPI 状态服务（文件监听 + 规则打分 + 输出 UI state）
- `frontend/`：纯静态页面（轮询 `/version`，有变化则拉取 `/state` 并重绘）

## 后端启动
在你的 Python 环境里安装依赖：
- 依赖文件：`ui_dynamic_web/backend/requirements.txt`

启动服务（工作目录任意）：
- 运行：`python -m uvicorn ui_dynamic_web.backend.app:app --host 127.0.0.1 --port 8000`

接口：
- `GET /health`
- `GET /version`（文件变更版本号）
- `GET /state`（规则融合后的 UI 状态）

## 前端打开
直接用浏览器打开：
- `ui_dynamic_web/frontend/index.html`

如果浏览器拦截跨域/本地 file 访问，建议用一个静态文件服务（任意方式）把 `frontend/` 目录起起来。

## 车载规则（当前实现）
- 冲突提醒（`conflict_reminder.json`）永远优先，置顶并高显眼。
- 从 `action_*.json` 生成事项卡片（schedule/todo/memo）。
- 从 `camera_data.json` + `driving_data.json` 计算 `env_risk`：雨天/湿滑/较高车速 => 风险更高。
- 当 `env_risk >= 0.5`：自动收敛信息，只保留 primary/secondary，减少分心。

## 扩展点（可选 LLM）
你可以在后端 `build_ui_state()` 中加入：
- `one_line_summary`、`tags`、`recommended_action` 的模型调用
- 但务必保持最终输出 `UIState/UIBlock` schema 固定，并对模型输出做校验与回退
