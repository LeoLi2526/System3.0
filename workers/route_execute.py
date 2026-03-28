from utils.load_selector import load_config, load_prompt_template, call_llm_dashscope
from agents.multimodel_agent import EventDescriptionAgent
from agents.driving_data_agent import DrivingDataAgent
from workers.conflict_reminder_worker import ConflictReminderWorker
from backend.app.services.conflict_resolution import ConflictResolutionService
from backend.app.services.ui_scene_service import UISceneService
from backend.app.services.memo_view_model_service import MemoViewModelService
from backend.app.services.reminder_scheduler_service import ReminderSchedulerService
from typing import Optional, List, Dict, Any
from pathlib import Path
import os
import json
import re
import sys
from dotenv import load_dotenv
load_dotenv()
config_path = os.getenv("CONFIG_PATH")
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

class RouteExecuter:
    def __init__(self, auto_confirm: bool | None = None):
        self.config = load_config(config_path)
        self.EventDescriptionAgent = EventDescriptionAgent(prompt_name="multimodal_snapshot")
        self.DrivingDataAgent = DrivingDataAgent()
        self.conflict_reminder_worker = ConflictReminderWorker()
        self.conflict_resolution_service = ConflictResolutionService(PROJECT_ROOT / "output")
        self.ui_scene_service = UISceneService(PROJECT_ROOT / "output" / "memo_extraction")
        self.memo_view_service = MemoViewModelService(PROJECT_ROOT / "output" / "memo_extraction")
        self.reminder_scheduler_service = ReminderSchedulerService()
        self.auto_confirm = auto_confirm if auto_confirm is not None else (str(os.getenv("AUTO_CONFIRM", "false")).strip().lower() in {"1", "true", "yes", "y"})

    def _safe_filename(self, s: Any) -> str:
        """将任意值转换为适合作为文件/目录名的安全字符串。"""
        if s is None:
            return "unknown"
        text = str(s).strip() or "unknown"
        text = re.sub(r"\s+", "_", text)
        # 仅保留常见安全字符
        text = re.sub(r"[^0-9A-Za-z_\-\u4e00-\u9fff]", "-", text)
        # 避免过长路径
        return text[:80]

    def _persist_json(self, path: Path, data: Dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def _read_json(self, path: Path) -> Dict[str, Any] | None:
        try:
            with path.open("r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else None
        except Exception:
            return None

    def _build_fallback_camera_data(self, inputs_dir: Path) -> Dict[str, Any]:
        return {
            "status": "missing_inputs",
            "description": "未找到可供分析的多模态输入目录，已跳过图像/文本场景分析。",
            "reason": f"Folder not found: {inputs_dir}",
            "confidence": 0.0,
        }

    def _build_fallback_driving_data(self, start_time_window: str, error: str = "") -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "status": "fallback",
            "start_time_window": start_time_window,
            "summary": {
                "point_count": 0,
                "avg_speed_kmh": 0.0,
                "max_speed_kmh": 0.0,
                "min_speed_kmh": 0.0,
            },
            "trajectory": [],
        }
        if error:
            payload["error"] = error
        return payload

    def _build_memo_paths(self, action_id: Any, merged_response: Dict[str, Any]) -> Dict[str, Path]:
        request_maker = merged_response.get("source_request_maker", "unknown")
        start_time = merged_response.get("source_start_time", "unknown")

        maker_part = self._safe_filename(request_maker)
        time_part = self._safe_filename(start_time)
        action_part = self._safe_filename(action_id)

        base_dir = PROJECT_ROOT / "output" / "memo_extraction" / maker_part / time_part
        file_path = base_dir / f"{action_part}.json"
        return {
            "base_dir": base_dir,
            "file_path": file_path,
            "conflict_path": base_dir / "conflict_reminder.json",
            "camera_path": base_dir / "camera_data.json",
            "driving_path": base_dir / "driving_data.json",
            "inputs_dir": PROJECT_ROOT / "process_results" / "multidata" / time_part,
        }

    def _has_conflict(self, conflict_result: Dict[str, Any]) -> bool:
        return str(conflict_result.get("has_conflict", "false")).strip().lower() == "true"

    def _prepare_conflict_file(self, conflict_result: Dict[str, Any], base_dir: Path, record_id: str) -> Dict[str, Any]:
        prepared = dict(conflict_result)
        prepared["current_record"] = {
            "directory": str(base_dir),
            "record_id": record_id,
        }
        if self._has_conflict(prepared) and "resolution" not in prepared:
            prepared["resolution"] = {
                "status": "pending",
                "selected_action": "",
                "detail": "",
                "resolved_at": "",
            }
        return prepared

    def _print_conflict_summary(self, conflict_result: Dict[str, Any]) -> None:
        print("=" * 20 + " 冲突提醒 " + "=" * 20)
        print(f"冲突描述: {conflict_result.get('conflicts_description', '')}")
        print(f"判定依据: {conflict_result.get('evidence', '')}")

        suggestions = conflict_result.get("suggestions", [])
        if isinstance(suggestions, list) and suggestions:
            print("建议:")
            for idx, item in enumerate(suggestions, start=1):
                if not isinstance(item, dict):
                    continue
                print(f"  {idx}. {item.get('action', '')} - {item.get('detail', '')}")

        candidates = conflict_result.get("resolution_candidates", [])
        if isinstance(candidates, list) and candidates:
            print("候选冲突记录:")
            for idx, item in enumerate(candidates, start=1):
                if not isinstance(item, dict):
                    continue
                print(
                    f"  {idx}. {item.get('item', '')} | time={item.get('time', '')} | "
                    f"location={item.get('location', '')} | path={item.get('path', '')}"
                )
        print("=" * 50)

    def _select_resolution_action(self, conflict_result: Dict[str, Any]) -> str:
        options = conflict_result.get("resolution_options", [])
        normalized_options = [item for item in options if isinstance(item, dict) and item.get("action")]
        if not normalized_options:
            return "keep_both"

        if self.auto_confirm:
            return "keep_both"

        print("可选解决方案:")
        for idx, option in enumerate(normalized_options, start=1):
            print(f"  {idx}. {option.get('label', option.get('action', ''))} ({option.get('action', '')})")

        while True:
            user_input = input("请选择解决方案编号或动作名（默认 keep_both）: ").strip()
            if not user_input:
                return "keep_both"

            if user_input.isdigit():
                index = int(user_input) - 1
                if 0 <= index < len(normalized_options):
                    return str(normalized_options[index].get("action"))

            for option in normalized_options:
                if user_input == option.get("action"):
                    return str(option.get("action"))

            print("无效输入，请重试。")

    def _collect_updated_memo(self) -> Dict[str, Any] | None:
        if self.auto_confirm:
            return None

        print("请输入要更新到新备忘中的 JSON 对象，例如 {\"start_ts\": \"2026-03-23 10:00:00\"}。")
        print("直接回车表示不额外修改。")
        while True:
            raw_input_text = input("更新内容: ").strip()
            if not raw_input_text:
                return None
            try:
                parsed = json.loads(raw_input_text)
            except json.JSONDecodeError:
                print("JSON 格式无效，请重试。")
                continue
            if not isinstance(parsed, dict):
                print("只接受 JSON 对象，请重试。")
                continue
            return parsed

    def _collect_history_updates(self, conflict_result: Dict[str, Any], selected_action: str) -> List[Dict[str, Any]] | None:
        if self.auto_confirm:
            return None

        candidates = [item for item in conflict_result.get("resolution_candidates", []) if isinstance(item, dict)]
        if not candidates:
            return None

        force_linked = selected_action in {"replace_old_with_new", "merge_into_new", "merge_into_old"}
        if not force_linked:
            choice = input("是否联动处理历史冲突记录？(y/n): ").strip().lower()
            if choice not in {"y", "yes"}:
                return None

        print("可联动的历史记录:")
        for idx, item in enumerate(candidates, start=1):
            print(f"  {idx}. {item.get('item', '')} | time={item.get('time', '')} | path={item.get('path', '')}")

        while True:
            selected = input("输入要联动的编号，多个用逗号分隔: ").strip()
            if not selected:
                return None
            try:
                indexes = sorted({int(part.strip()) - 1 for part in selected.split(",") if part.strip()})
            except ValueError:
                print("编号格式无效，请重试。")
                continue
            if any(index < 0 or index >= len(candidates) for index in indexes):
                print("存在越界编号，请重试。")
                continue
            break

        action_mapping = {
            "replace_old_with_new": "replace_with_new",
            "merge_into_old": "merge_from_new",
        }
        history_action = action_mapping.get(selected_action, "acknowledge")
        if not force_linked:
            print("历史记录联动动作：archive=归档旧记录，update=更新旧记录，acknowledge=仅标记已处理")
            history_action = input("请选择历史动作（默认 acknowledge）: ").strip().lower() or "acknowledge"
            if history_action not in {"archive", "update", "acknowledge"}:
                history_action = "acknowledge"

        history_updated_memo = None
        if history_action == "update":
            print("请输入要更新到历史记录中的 JSON 对象。直接回车表示不修改字段。")
            while True:
                raw_input_text = input("历史更新内容: ").strip()
                if not raw_input_text:
                    break
                try:
                    parsed = json.loads(raw_input_text)
                except json.JSONDecodeError:
                    print("JSON 格式无效，请重试。")
                    continue
                if not isinstance(parsed, dict):
                    print("只接受 JSON 对象，请重试。")
                    continue
                history_updated_memo = parsed
                break

        detail = input("请输入历史联动说明（可留空）: ").strip()

        updates: List[Dict[str, Any]] = []
        for index in indexes:
            candidate = candidates[index]
            updates.append(
                {
                    "directory": candidate.get("directory", ""),
                    "record_id": candidate.get("record_id", ""),
                    "history_action": history_action,
                    "updated_memo": history_updated_memo if isinstance(history_updated_memo, dict) else None,
                    "detail": detail,
                }
            )
        return updates

    def _handle_conflict_resolution(
        self,
        base_dir: Path,
        file_path: Path,
        action_id: str,
        merged_response: Dict[str, Any],
        conflict_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        if not self._has_conflict(conflict_result):
            return merged_response

        self._print_conflict_summary(conflict_result)
        selected_action = self._select_resolution_action(conflict_result)
        detail = "自动确认，默认保留两条记录。" if self.auto_confirm and selected_action == "keep_both" else ""
        updated_memo = None
        history_updates = None

        if selected_action in {"update_new", "merge_into_new"}:
            updated_memo = self._collect_updated_memo()
            if updated_memo:
                detail = f"用户更新新备忘字段: {', '.join(updated_memo.keys())}"
        elif not self.auto_confirm:
            detail = input("请输入本次解决说明（可留空）: ").strip()

        history_updates = self._collect_history_updates(conflict_result, selected_action)

        self.conflict_resolution_service.resolve(
            directory=str(base_dir),
            record_id=action_id,
            action=selected_action,
            detail=detail,
            updated_memo=updated_memo,
            history_updates=history_updates,
        )

        resolved_data = self._read_json(file_path)
        return resolved_data if isinstance(resolved_data, dict) else merged_response

    def _persist_memo_output(self, action_id: Any, merged_response: Dict[str, Any]) -> Dict[str, Any]:
        """将 memo 最终输出按 source_request_maker/source_start_time 落盘到 output 目录。"""
        try:
            paths = self._build_memo_paths(action_id, merged_response)
            base_dir = paths["base_dir"]
            file_path = paths["file_path"]
            agent = self.EventDescriptionAgent
            driving_agent = self.DrivingDataAgent
            inputs_dir = paths["inputs_dir"]
            default_inputs_dir = str(inputs_dir)

            conflict_result = self.conflict_reminder_worker.detect_conflicts(merged_response)
            conflict_result = self._prepare_conflict_file(conflict_result, base_dir, self._safe_filename(action_id))

            if inputs_dir.exists():
                try:
                    result = agent.analyze_event(default_inputs_dir)
                except Exception as exc:
                    result = {
                        "status": "analysis_error",
                        "description": "多模态场景分析失败，已回退为占位结果。",
                        "reason": str(exc),
                        "confidence": 0.0,
                    }
            else:
                result = self._build_fallback_camera_data(inputs_dir)

            try:
                driving_result = driving_agent.analyze_event(default_inputs_dir, paths["base_dir"].name)
            except Exception as exc:
                driving_result = self._build_fallback_driving_data(paths["base_dir"].name, str(exc))

            standard_memo = self.memo_view_service.build_standard_memo(merged_response, action_id=self._safe_filename(action_id))
            if standard_memo.get("memo_mode") == "reminder":
                standard_memo.update(
                    self.reminder_scheduler_service.build_reminder_state(
                        standard_memo,
                        "parked",
                        result if isinstance(result, dict) else {},
                    )
                )

            self._persist_json(file_path, standard_memo)
            self._persist_json(paths["conflict_path"], conflict_result)
            self._persist_json(paths["camera_path"], result if isinstance(result, dict) else {"error": str(result)})
            self._persist_json(paths["driving_path"], driving_result if isinstance(driving_result, dict) else {"error": str(driving_result)})
            self.ui_scene_service.persist_scene_bundle(
                base_dir=base_dir,
                memo=standard_memo,
                driving_data=driving_result if isinstance(driving_result, dict) else {},
                camera_data=result if isinstance(result, dict) else {},
                conflict_data=conflict_result,
            )

            return self._handle_conflict_resolution(
                base_dir=base_dir,
                file_path=file_path,
                action_id=self._safe_filename(action_id),
                merged_response=standard_memo,
                conflict_result=conflict_result,
            )
        except Exception as e:
            # 落盘失败不影响主流程
            print(f"[WARN] memo 输出保存失败: {e}")
            return merged_response

    def _build_final_response(self, worker_type_name: str, action_id: Any, response: Any, action_extractor_result: Dict[str, Any]) -> Dict[str, Any]:
        if worker_type_name != "MemoExtractionWorker":
            return {action_id: response}

        metadata = {
            "source_request_maker": action_extractor_result.get("request_maker", []),
            "source_start_time": action_extractor_result.get("start_time", ""),
            "source_description": action_extractor_result.get("descriptions", {})
        }

        if isinstance(response, dict):
            merged_response = {**response, **metadata}
            merged_response = self._persist_memo_output(action_id, merged_response)
        else:
            merged_response = {
                "worker_output": response,
                **metadata
            }

            # 非 dict 情况也落盘，便于排查（字段名保持一致）
            merged_response = self._persist_memo_output(action_id, merged_response)

        return {action_id: merged_response}


    def execute(self, worker_types: List[Dict[str, List]], action_extractor_results: Dict[str, Any]) -> List[Dict[str, Any]]:
        final_responses = []
        for worker_type_dict in worker_types:
            # worker_types 实际上是 [{worker_type: id}, ...] 这种结构
            worker_type_name = list(worker_type_dict.keys())[0]
            id = worker_type_dict[worker_type_name]
            last_response = None
            user_advice = None
            prompt_template = load_prompt_template(worker_type_name, for_worker=True)
            
            # 直接通过字典查找
            action_extractor_result = action_extractor_results.get(id)
            
            if not action_extractor_result:
                print(f"警告：未找到 ID 为 {id} 的动作详情，跳过执行。")
                continue
            prompt = prompt_template.format_map({"descriptions":action_extractor_result})
            print(f"正在执行任务 [{worker_type_name}] (ID: {id})...")
            
            response = call_llm_dashscope(prompt, "worker_model")

            
            while True:  
                print("" + "="*20 + " 执行结果 " + "="*20)
                if isinstance(response, (dict, list)):
                    print(json.dumps(response, indent=2, ensure_ascii=False))
                else:
                    print(response)
                print("="*50)
                
                # 用户确认环节
                user_input = "y" if self.auto_confirm else input("结果是否满意？(y/输入修改意见): ").strip()  
                if user_input.lower() in ['y', 'yes', '']:
                    final_responses.append(
                        self._build_final_response(worker_type_name, id, response, action_extractor_result)
                    )
                    print("结果已确认。")
                    break
                else:
                    user_advice = user_input
                    last_response = response
                    print("已收到修改意见，正在重新生成...")
           
                
                # 如果有修改意见，插入修正 Prompt 片段
                    if user_advice and last_response:
                        correction_part = f"【修正模式】\n上一次的输出结果："+"{"+"last_response"+"}\n用户的修改意见："+"{"+"user_advice"+"}\n请根据用户的修改意见，对上一次的输出结果进行修改和完善。"
                    
                    # 尝试插入到格式指令之前
                        anchor = "请严格按照以下JSON格式输出："
                        if anchor in prompt_template:
                        # 在锚点之前插入
                        # split一次以防多个锚点（虽然不太可能）
                            parts = prompt.split(anchor, 1)
                            correction_part = correction_part.format_map({"last_response":last_response, "user_advice":user_advice})
                            current_prompt = parts[0] + correction_part + "" + anchor + parts[1]
                        else:
                        # 未找到锚点，追加到末尾
                            current_prompt = prompt_template + "" + correction_part

                    try:
                        #cycle_prompt = current_prompt_template.format_map({"last_response":last_response, "user_advice":user_advice})
                        cycle_response = call_llm_dashscope(current_prompt, "worker_model")
                        response = cycle_response
                    except Exception as e:
                        print(f"Prompt 构造失败: {e}")
                        break

                
        return final_responses
                
