from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from .driving_scene_service import DrivingSceneService
from .memo_view_model_service import MemoViewModelService
from .reminder_scheduler_service import ReminderSchedulerService


class UISceneService:
    AUXILIARY_FILENAMES = {
        "camera_data.json",
        "driving_data.json",
        "conflict_reminder.json",
        "ui_scene_state.json",
        "memo_view.json",
        "reminder_state.json",
    }

    def __init__(self, output_root: Path):
        self.output_root = Path(output_root)
        self.memo_service = MemoViewModelService(output_root=self.output_root)
        self.driving_service = DrivingSceneService()
        self.reminder_service = ReminderSchedulerService()

    def build_scene_from_record(
        self,
        memo: Dict[str, Any],
        driving_data: Dict[str, Any] | None = None,
        camera_data: Dict[str, Any] | None = None,
        conflict_data: Dict[str, Any] | None = None,
        user_intent: str = "",
    ) -> Dict[str, Any]:
        standard_memo = self.memo_service.build_standard_memo(memo, action_id=str(memo.get("id", "")))
        driving_meta = self.driving_service.resolve_driving_state(driving_data)

        if standard_memo.get("memo_mode") == "reminder":
            reminder_state = self.reminder_service.build_reminder_state(
                standard_memo,
                driving_meta["driving_state"],
                camera_data,
            )
            standard_memo.update(reminder_state)

        if isinstance(conflict_data, dict):
            standard_memo["has_conflict"] = str(conflict_data.get("has_conflict", "false")).lower() == "true"

        card = self.memo_service.build_card(standard_memo, driving_meta["driving_state"])
        priority = self._resolve_priority(standard_memo, conflict_data)
        layout_mode = self.driving_service.recommend_layout(
            str(standard_memo.get("memo_mode", "notebook")),
            priority,
            driving_meta["driving_state"],
            str(standard_memo.get("privacy_level", "normal")),
        )
        interaction_mode = driving_meta["interaction_mode"]
        if standard_memo.get("memo_mode") == "long_term" and driving_meta["driving_state"] != "parked":
            interaction_mode = "read_only"
        scene_id = self._build_scene_id(standard_memo, driving_meta["driving_state"], user_intent=user_intent)

        return {
            "scene_id": scene_id,
            "scene_type": self._scene_type(standard_memo),
            "driving_state": driving_meta["driving_state"],
            "attention_mode": driving_meta["attention_mode"],
            "layout_mode": layout_mode,
            "interaction_mode": interaction_mode,
            "priority": priority,
            "privacy_level": standard_memo.get("privacy_level", "normal"),
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "primary_card": card,
            "secondary_cards": self._secondary_cards(standard_memo, conflict_data),
            "action_hints": self._build_action_hints(standard_memo, driving_meta["driving_state"], layout_mode),
            "status_flags": {
                "has_conflict": bool(standard_memo.get("has_conflict", False)),
                "tts_required": layout_mode == "voice_only" or standard_memo.get("memo_mode") == "reminder",
                "verification_required": bool(standard_memo.get("verification_required", False)),
                "delayed_until_parked": bool(standard_memo.get("delayed_until_parked", False)),
            },
            "memo": standard_memo,
            "reason": standard_memo.get("reason", ""),
            "evidence": standard_memo.get("evidence", ""),
        }

    def collect_memos(self, keyword: str = "", memo_mode: str = "") -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        if not self.output_root.exists():
            return results

        for file_path in sorted(self.output_root.rglob("*.json"), reverse=True):
            if file_path.name in self.AUXILIARY_FILENAMES:
                continue
            raw = self._read_json(file_path)
            if not raw:
                continue
            raw.setdefault("id", file_path.stem)
            standard = self.memo_service.build_standard_memo(raw, action_id=file_path.stem)
            if memo_mode and standard.get("memo_mode") != memo_mode:
                continue
            if keyword and keyword not in json.dumps(standard, ensure_ascii=False):
                continue
            results.append(standard)
        return results

    def latest_scene(self) -> Dict[str, Any]:
        latest_state_file = self.output_root / "ui_scene_state.json"
        if latest_state_file.exists():
            data = self._read_json(latest_state_file)
            if data:
                return data

        memos = self.collect_memos()
        if not memos:
            return self.default_scene()
        latest = memos[0]
        return self.build_scene_from_record(latest)

    def get_memo_by_id(self, memo_id: str) -> Dict[str, Any] | None:
        target_id = str(memo_id or "").strip()
        if not target_id:
            return None
        for memo in self.collect_memos():
            if str(memo.get("id", "")) == target_id:
                return memo
        return None

    def find_record_directory(self, memo_id: str) -> Path | None:
        target_id = str(memo_id or "").strip()
        if not target_id or not self.output_root.exists():
            return None
        for file_path in self.output_root.rglob("*.json"):
            if file_path.name in self.AUXILIARY_FILENAMES:
                continue
            if file_path.stem == target_id:
                return file_path.parent
            raw = self._read_json(file_path)
            if raw and str(raw.get("id", "")) == target_id:
                return file_path.parent
        return None

    def refresh_scene_for_directory(self, base_dir: Path, user_intent: str = "") -> Dict[str, Any]:
        base_dir = Path(base_dir)
        if not base_dir.exists():
            return self.default_scene()

        memo: Dict[str, Any] | None = None
        for file_path in sorted(base_dir.glob("*.json")):
            if file_path.name in self.AUXILIARY_FILENAMES:
                continue
            memo = self._read_json(file_path)
            if memo:
                memo.setdefault("id", file_path.stem)
                break

        if not memo:
            return self.default_scene()

        driving_data = self._read_json(base_dir / "driving_data.json") or {}
        camera_data = self._read_json(base_dir / "camera_data.json") or {}
        conflict_data = self._read_json(base_dir / "conflict_reminder.json") or {}
        return self.persist_scene_bundle(base_dir, memo, driving_data, camera_data, conflict_data, user_intent=user_intent)

    def persist_scene_bundle(
        self,
        base_dir: Path,
        memo: Dict[str, Any],
        driving_data: Dict[str, Any] | None,
        camera_data: Dict[str, Any] | None,
        conflict_data: Dict[str, Any] | None,
        user_intent: str = "",
    ) -> Dict[str, Any]:
        scene = self.build_scene_from_record(memo, driving_data, camera_data, conflict_data, user_intent=user_intent)
        base_dir.mkdir(parents=True, exist_ok=True)
        self._write_json(base_dir / "memo_view.json", scene.get("memo", {}))
        if scene.get("memo", {}).get("memo_mode") == "reminder":
            reminder_payload = {
                key: scene.get("memo", {}).get(key)
                for key in (
                    "event_text",
                    "person_text",
                    "location_text",
                    "suggested_trigger_time",
                    "delay_allowed",
                    "delayed_until_parked",
                    "eta_text",
                    "weather_hint",
                    "available_actions",
                    "priority",
                )
            }
            self._write_json(base_dir / "reminder_state.json", reminder_payload)
        self._write_json(base_dir / "ui_scene_state.json", scene)
        self._write_json(self.output_root / "ui_scene_state.json", scene)
        return scene

    def default_scene(self) -> Dict[str, Any]:
        return {
            "scene_id": "system_idle",
            "scene_type": "system",
            "driving_state": "parked",
            "attention_mode": "full",
            "layout_mode": "right_panel",
            "interaction_mode": "voice_and_touch",
            "priority": "low",
            "privacy_level": "normal",
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "primary_card": {
                "card_type": "system_idle",
                "title": "等待新输入",
                "summary": "当前无新的备忘或提醒",
            },
            "secondary_cards": [],
            "action_hints": [
                {"action": "process", "label": "提交语音或文本", "trigger": "touch_or_voice"}
            ],
            "status_flags": {
                "has_conflict": False,
                "tts_required": False,
                "verification_required": False,
            },
        }

    def _resolve_priority(self, memo: Dict[str, Any], conflict_data: Dict[str, Any] | None) -> str:
        if memo.get("memo_mode") == "reminder":
            return str(memo.get("priority", memo.get("importance", "high")))
        if isinstance(conflict_data, dict) and str(conflict_data.get("has_conflict", "false")).lower() == "true":
            return "high"
        return str(memo.get("importance", "medium"))

    def _scene_type(self, memo: Dict[str, Any]) -> str:
        memo_mode = memo.get("memo_mode", "notebook")
        if memo_mode == "reminder":
            return "reminder"
        if memo_mode == "long_term":
            return "long_term_memo"
        return "memo"

    def _build_scene_id(self, memo: Dict[str, Any], driving_state: str, user_intent: str = "") -> str:
        memo_mode = str(memo.get("memo_mode", "notebook"))
        if user_intent == "view_long_term":
            return "long_term_memo_view"
        return f"memo_{memo_mode}_{driving_state}"

    def _secondary_cards(self, memo: Dict[str, Any], conflict_data: Dict[str, Any] | None) -> List[Dict[str, Any]]:
        cards: List[Dict[str, Any]] = []
        if memo.get("is_near_expiry"):
            cards.append({
                "card_type": "expiry_hint",
                "text": memo.get("expiry_hint", ""),
            })
        if isinstance(conflict_data, dict) and str(conflict_data.get("has_conflict", "false")).lower() == "true":
            cards.append({
                "card_type": "conflict_summary",
                "summary": conflict_data.get("conflicts_description", ""),
                "options": conflict_data.get("resolution_options", []),
            })
        return cards

    def _build_action_hints(self, memo: Dict[str, Any], driving_state: str, layout_mode: str) -> List[Dict[str, Any]]:
        memo_mode = memo.get("memo_mode", "notebook")
        hints: List[Dict[str, Any]] = []
        if memo_mode == "inspiration":
            hints.append({"action": "expand", "label": "查看灵感", "trigger": "voice"})
        if memo_mode == "reminder":
            trigger = "voice" if driving_state == "driving" else "touch_or_voice"
            hints.extend(
                [
                    {"action": "done", "label": "已完成", "trigger": trigger},
                    {"action": "delay_10m", "label": "延后10分钟", "trigger": trigger},
                ]
            )
        if memo_mode == "long_term":
            hints.append({"action": "verify", "label": "显示完整", "trigger": "voice" if layout_mode == "voice_only" else "touch_or_voice"})
        if memo_mode == "notebook" and driving_state == "parked":
            hints.append({"action": "edit", "label": "编辑备忘", "trigger": "touch"})
        return hints

    def _read_json(self, path: Path) -> Dict[str, Any] | None:
        try:
            with path.open("r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else None
        except Exception:
            return None

    def _write_json(self, path: Path, data: Dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
