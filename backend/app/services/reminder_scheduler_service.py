from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List


class ReminderSchedulerService:
    def build_reminder_state(
        self,
        memo: Dict[str, Any],
        driving_state: str,
        camera_data: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        raw_camera = camera_data if isinstance(camera_data, dict) else {}
        reminder_time = self._pick_reminder_time(memo)
        suggested_trigger_time = reminder_time.strftime("%Y-%m-%d %H:%M:%S") if reminder_time else ""
        is_due_soon = False
        priority = memo.get("importance", "medium")
        if reminder_time:
            delta = reminder_time - datetime.now()
            is_due_soon = delta <= timedelta(hours=1)
            if delta <= timedelta(hours=1):
                priority = "critical"
            elif delta <= timedelta(days=1) and priority != "critical":
                priority = "high"

        weather = str(raw_camera.get("weather", "") or "")
        location = str(memo.get("location", "") or memo.get("source_description", {}).get("request_location", "") if isinstance(memo.get("source_description"), dict) else "")
        eta_text = ""
        if location:
            eta_text = "距离目的地20分钟"

        weather_hint = f"今日{weather}，建议提前出发" if weather else ""
        delayed_until_parked = driving_state == "driving" and priority != "critical"
        available_actions = ["voice_ack"] if driving_state == "driving" else ["done", "delay_10m", "dismiss", "voice_ack"]

        return {
            "event_text": memo.get("title", memo.get("item", "")),
            "person_text": self._person_text(memo),
            "location_text": location,
            "suggested_trigger_time": suggested_trigger_time,
            "delay_allowed": True,
            "delayed_until_parked": delayed_until_parked,
            "eta_text": eta_text,
            "weather_hint": weather_hint,
            "available_actions": available_actions,
            "priority": priority,
            "is_due_soon": is_due_soon,
        }

    def apply_action(self, reminder_state: Dict[str, Any], action: str) -> Dict[str, Any]:
        updated = dict(reminder_state)
        normalized_action = str(action or "").strip().lower()
        updated["last_action"] = normalized_action
        if normalized_action == "done":
            updated["status"] = "completed"
        elif normalized_action == "delay_10m":
            updated["status"] = "delayed"
            updated["delay_minutes"] = 10
        elif normalized_action in {"dismiss", "voice_ack"}:
            updated["status"] = "acknowledged"
        else:
            updated["status"] = updated.get("status", "pending")
        return updated

    def _pick_reminder_time(self, memo: Dict[str, Any]) -> datetime | None:
        for field in ("reminder_ts", "start_ts", "deadline_ts"):
            value = str(memo.get(field, "") or "").strip()
            if not value:
                continue
            parsed = self._parse_datetime(value)
            if parsed:
                return parsed
        return None

    def _parse_datetime(self, value: str) -> datetime | None:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%Y-%m-%d_%H-%M-%S"):
            try:
                return datetime.strptime(value, fmt)
            except ValueError:
                continue
        return None

    def _person_text(self, memo: Dict[str, Any]) -> str:
        participants = memo.get("participants", [])
        if isinstance(participants, list) and participants:
            return f"与{'、'.join([str(item) for item in participants[:2]])}"
        return str(memo.get("assignee", "") or "")
