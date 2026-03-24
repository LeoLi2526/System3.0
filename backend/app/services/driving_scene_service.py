from __future__ import annotations

from typing import Any, Dict


class DrivingSceneService:
    def resolve_driving_state(self, driving_data: Dict[str, Any] | None) -> Dict[str, Any]:
        data = driving_data if isinstance(driving_data, dict) else {}
        summary = data.get("summary") if isinstance(data.get("summary"), dict) else {}
        trajectory = data.get("trajectory") if isinstance(data.get("trajectory"), list) else []

        avg_speed = self._to_float(summary.get("avg_speed_kmh", 0.0))
        max_speed = self._to_float(summary.get("max_speed_kmh", 0.0))
        current_speed = avg_speed
        if trajectory:
            latest = trajectory[-1] if isinstance(trajectory[-1], dict) else {}
            current_speed = self._to_float(latest.get("speed_kmh", avg_speed))

        reference_speed = max(current_speed, avg_speed, max_speed)
        if not trajectory and reference_speed <= 0:
            driving_state = "parked"
        elif reference_speed <= 0:
            driving_state = "parked"
        elif reference_speed <= 30:
            driving_state = "low_speed"
        else:
            driving_state = "driving"

        attention_mode = {
            "parked": "full",
            "low_speed": "minimal",
            "driving": "voice_only",
        }[driving_state]
        interaction_mode = {
            "parked": "voice_and_touch",
            "low_speed": "voice_only",
            "driving": "voice_only",
        }[driving_state]

        return {
            "driving_state": driving_state,
            "attention_mode": attention_mode,
            "interaction_mode": interaction_mode,
            "current_speed_kmh": round(current_speed, 2),
            "avg_speed_kmh": round(avg_speed, 2),
            "allows_manual_edit": driving_state == "parked",
            "allows_fullscreen": driving_state == "parked",
            "allows_expand": driving_state != "driving",
            "voice_only": driving_state == "driving",
        }

    def recommend_layout(self, memo_mode: str, priority: str, driving_state: str, privacy_level: str) -> str:
        if driving_state == "driving" and priority == "critical":
            return "top_banner"
        if driving_state == "driving" and privacy_level == "verified_required":
            return "voice_only"
        if memo_mode == "long_term":
            return "center_modal" if driving_state == "parked" else "voice_only"
        if memo_mode == "inspiration":
            return "top_banner" if driving_state == "driving" else "right_panel"
        if memo_mode == "reminder":
            return "voice_only" if driving_state == "driving" else "top_banner"
        return "fullscreen" if driving_state == "parked" else "right_panel"

    def _to_float(self, value: Any) -> float:
        try:
            return float(value or 0.0)
        except (TypeError, ValueError):
            return 0.0
