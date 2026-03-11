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

    def _fallback_result(self) -> Dict[str, Any]:
        return {
            "has_conflict": "false",
            "conflicts_description": "",
            "evidence": "",
            "conflict_targets": [],
            "suggestions": [
                {
                    "action": "no_action",
                    "detail": "冲突检测结果为空，未生成有效提醒。"
                }
            ],
            "confidence": 0.0,
        }

    def _normalize_result(self, response: Dict[str, Any]) -> Dict[str, Any]:
        normalized = self._fallback_result()
        normalized["has_conflict"] = "true" if str(response.get("has_conflict", "false")).lower() == "true" else "false"
        normalized["conflicts_description"] = str(response.get("conflicts_description", "") or "")
        normalized["evidence"] = str(response.get("evidence", "") or "")
        normalized["confidence"] = float(response.get("confidence", 0.0) or 0.0)

        suggestions = response.get("suggestions", [])
        if isinstance(suggestions, list):
            normalized["suggestions"] = [
                {
                    "action": str(item.get("action", "") or ""),
                    "detail": str(item.get("detail", "") or ""),
                }
                for item in suggestions
                if isinstance(item, dict)
            ] or normalized["suggestions"]

        targets = response.get("conflict_targets", [])
        if isinstance(targets, list):
            normalized["conflict_targets"] = [
                {
                    "path": str(item.get("path", "") or ""),
                    "item": str(item.get("item", "") or ""),
                    "request_time": str(item.get("request_time", "") or ""),
                    "request_location": str(item.get("request_location", "") or ""),
                    "reason": str(item.get("reason", "") or ""),
                }
                for item in targets
                if isinstance(item, dict)
            ]

        return normalized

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
        if isinstance(response, dict):
            return self._normalize_result(response)

        return self._fallback_result()
