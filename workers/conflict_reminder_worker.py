from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from dotenv import load_dotenv

from utils.load_selector import load_config, load_prompt_template, call_llm_dashscope
import os

load_dotenv()
config_path = os.getenv("CONFIG_PATH")
PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_ROOT = PROJECT_ROOT / "output"


class ConflictReminderWorker:
    def __init__(self):
        self.config = load_config(config_path)
        self.prompt_template = load_prompt_template("conflict_reminder")

    def _default_resolution_options(self) -> List[Dict[str, str]]:
        return [
            {
                "action": "ignore_new",
                "label": "忽略新的备忘",
            },
            {
                "action": "update_new",
                "label": "修改新的备忘后保留",
            },
            {
                "action": "keep_both",
                "label": "保留两条记录",
            },
            {
                "action": "replace_old_with_new",
                "label": "用新的备忘替换旧记录",
            },
            {
                "action": "merge_into_new",
                "label": "把旧记录信息合并到新备忘",
            },
            {
                "action": "merge_into_old",
                "label": "把新备忘信息合并到旧记录",
            },
        ]

    def _normalize_candidate(self, candidate: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "path": str(candidate.get("path", "") or ""),
            "directory": str(candidate.get("directory", "") or ""),
            "record_id": str(candidate.get("record_id", "") or ""),
            "item": str(candidate.get("item", "") or ""),
            "time": str(candidate.get("time", "") or ""),
            "location": str(candidate.get("location", "") or ""),
            "score": int(candidate.get("score", 0) or 0),
        }

    def _normalize_option(self, option: Dict[str, Any]) -> Dict[str, str]:
        action_aliases = {
            "keep_old_ignore_new": "ignore_new",
            "delete_old_keep_new": "update_new",
            "replace_old_with_new": "update_new",
            "modify_new": "update_new",
            "preserve_both": "keep_both",
        }
        raw_action = str(option.get("action", "") or "").strip()
        action = action_aliases.get(raw_action, raw_action)
        if action not in {"ignore_new", "update_new", "keep_both", "replace_old_with_new", "merge_into_new", "merge_into_old"}:
            action = "keep_both"

        default_labels = {
            "ignore_new": "忽略新的备忘",
            "update_new": "修改新的备忘后保留",
            "keep_both": "保留两条记录",
            "replace_old_with_new": "用新的备忘替换旧记录",
            "merge_into_new": "把旧记录信息合并到新备忘",
            "merge_into_old": "把新备忘信息合并到旧记录",
        }
        label = str(option.get("label", "") or default_labels[action])
        return {
            "action": action,
            "label": label,
        }

    def _build_fallback_candidates(self, new_item: Dict[str, Any], history_items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        new_source_desc = new_item.get("source_description") if isinstance(new_item.get("source_description"), dict) else {}
        new_time = str(new_source_desc.get("request_time", "") or new_item.get("start_ts", "") or new_item.get("deadline_ts", "") or "")
        new_location = str(new_source_desc.get("request_location", "") or new_item.get("location", "") or "")
        new_item_name = str(new_item.get("item", "") or "")
        candidates: List[Dict[str, Any]] = []

        for history_item in history_items:
            history_source_desc = history_item.get("source_description") if isinstance(history_item.get("source_description"), dict) else {}
            history_time = str(history_source_desc.get("request_time", "") or history_item.get("start_ts", "") or history_item.get("deadline_ts", "") or "")
            history_location = str(history_source_desc.get("request_location", "") or history_item.get("location", "") or "")

            score = 0
            if new_time and history_time and new_time == history_time:
                score += 3
            elif new_time and history_time and new_time[:10] == history_time[:10]:
                score += 1

            if new_location and history_location and new_location == history_location:
                score += 1

            if new_item_name and new_item_name == str(history_item.get("item", "") or ""):
                score += 1

            if score <= 0:
                continue

            history_path = str(history_item.get("path", "") or "")
            history_record_id = Path(history_path).stem if history_path else ""
            candidates.append(
                {
                    "path": history_path,
                    "directory": str(Path(history_path).parent) if history_path else "",
                    "record_id": history_record_id,
                    "item": str(history_item.get("item", "") or ""),
                    "time": history_time,
                    "location": history_location,
                    "score": score,
                }
            )

        candidates.sort(key=lambda item: item.get("score", 0), reverse=True)
        return candidates[:5]

    def _normalize_response(self, response: Dict[str, Any] | None, new_item: Dict[str, Any], history_items: List[Dict[str, Any]]) -> Dict[str, Any]:
        raw = response if isinstance(response, dict) else {}

        has_conflict_value = str(raw.get("has_conflict", "false") or "false").strip().lower()
        has_conflict = "true" if has_conflict_value in {"true", "1", "yes"} else "false"

        candidates_raw = raw.get("resolution_candidates")
        candidates: List[Dict[str, Any]] = []
        if isinstance(candidates_raw, list):
            candidates = [self._normalize_candidate(item) for item in candidates_raw if isinstance(item, dict)]

        if not candidates:
            candidates = self._build_fallback_candidates(new_item, history_items)

        options_raw = raw.get("resolution_options")
        options: List[Dict[str, str]] = []
        if isinstance(options_raw, list):
            options = [self._normalize_option(item) for item in options_raw if isinstance(item, dict)]

        if not options:
            options = self._default_resolution_options()

        suggestions_raw = raw.get("suggestions")
        suggestions: List[Dict[str, str]] = []
        if isinstance(suggestions_raw, list):
            for item in suggestions_raw:
                if not isinstance(item, dict):
                    continue
                suggestions.append(
                    {
                        "action": str(item.get("action", "") or ""),
                        "detail": str(item.get("detail", "") or ""),
                    }
                )

        if not suggestions:
            suggestions = [{"action": "", "detail": ""}]

        try:
            confidence = float(raw.get("confidence", 0.0) or 0.0)
        except (TypeError, ValueError):
            confidence = 0.0

        return {
            "has_conflict": has_conflict,
            "conflicts_description": str(raw.get("conflicts_description", "") or ""),
            "evidence": str(raw.get("evidence", "") or ""),
            "suggestions": suggestions,
            "confidence": confidence,
            "resolution_candidates": candidates,
            "resolution_options": options,
        }

    def _read_json_file(self, file_path: Path) -> Dict[str, Any] | None:
        try:
            with file_path.open("r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else None
        except Exception:
            return None

    def _extract_history_item(self, file_path: Path, data: Dict[str, Any]) -> Dict[str, Any] | None:
        if file_path.name in {"camera_data.json", "driving_data.json", "conflict_reminder.json"}:
            return None

        source_desc = data.get("source_description") if isinstance(data.get("source_description"), dict) else {}

        return {
            "path": str(file_path.relative_to(PROJECT_ROOT)),
            "item": data.get("item", ""),
            "category": data.get("category", ""),
            "start_ts": data.get("start_ts", ""),
            "end_ts": data.get("end_ts", ""),
            "deadline_ts": data.get("deadline_ts", ""),
            "location": data.get("location", ""),
            "participants": data.get("participants", []),
            "assignee": data.get("assignee", ""),
            "desc": data.get("desc", ""),
            "source_request_maker": data.get("source_request_maker", ""),
            "source_start_time": data.get("source_start_time", ""),
            "source_description": {
                "request_time": source_desc.get("request_time", ""),
                "request_location": source_desc.get("request_location", ""),
            },
        }

    def collect_history_items(self) -> List[Dict[str, Any]]:
        history_items: List[Dict[str, Any]] = []
        if not OUTPUT_ROOT.exists():
            return history_items

        for file_path in OUTPUT_ROOT.rglob("*.json"):
            data = self._read_json_file(file_path)
            if not data:
                continue
            item = self._extract_history_item(file_path, data)
            if item:
                history_items.append(item)

        return history_items

    def build_input_payload(self, new_item: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "new_item": new_item,
            "history_items": self.collect_history_items(),
            "now_context": {
                "current_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            },
        }

    def detect_conflicts(self, new_item: Dict[str, Any]) -> Dict[str, Any]:
        payload = self.build_input_payload(new_item)
        prompt = f"{self.prompt_template}\n\n输入JSON：\n{json.dumps(payload, ensure_ascii=False, indent=2)}"

        response = call_llm_dashscope(prompt, "worker_model")
        return self._normalize_response(response, new_item, payload.get("history_items", []))
