from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from .aggregator import aggregate_time_directory
from .io_utils import read_json


AUXILIARY_FILENAMES = {
    "camera_data.json",
    "driving_data.json",
    "conflict_reminder.json",
    "priority_score.json",
}


class ConflictResolutionService:
    def __init__(self, output_root: Path):
        self.output_root = output_root

    def _write_json(self, path: Path, data: Dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def _find_memo_file(self, directory: Path, record_id: str) -> Path:
        candidates = [directory / f"{record_id}.json", directory / f"action_{record_id}.json"]
        for candidate in candidates:
            if candidate.exists():
                return candidate

        for candidate in directory.glob("*.json"):
            if candidate.name in AUXILIARY_FILENAMES:
                continue
            data = read_json(candidate) or {}
            if str(data.get("id") or candidate.stem) == str(record_id):
                return candidate

        raise FileNotFoundError(f"memo record not found: {record_id}")

    def _normalize_directory(self, directory: str) -> Path:
        time_dir = Path(directory)
        if not time_dir.is_absolute():
            time_dir = (self.output_root / directory).resolve()
        return time_dir

    def _update_history_record(
        self,
        directory: Path,
        record_id: str,
        updates: Dict[str, Any] | None,
        resolution: Dict[str, Any],
    ) -> None:
        memo_file = self._find_memo_file(directory, record_id)
        memo_data = read_json(memo_file) or {}
        if isinstance(updates, dict):
            memo_data.update(updates)
        memo_data["conflict_resolution"] = {
            **resolution,
            "applied_to": "history_record",
        }
        self._write_json(memo_file, memo_data)

    def _collect_affected_directories(
        self,
        current_directory: Path,
        history_updates: List[Dict[str, Any]] | None,
    ) -> List[Path]:
        directories = {current_directory}
        for item in history_updates or []:
            directory_value = item.get("directory")
            if not directory_value:
                continue
            directories.add(self._normalize_directory(str(directory_value)))
        return sorted(directories)

    def _build_resolution_entry(self, action: str, detail: str | None) -> Dict[str, Any]:
        return {
            "action": action,
            "detail": detail or "",
            "resolved_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    def resolve(
        self,
        directory: str,
        record_id: str,
        action: str,
        detail: str | None = None,
        updated_memo: Dict[str, Any] | None = None,
        history_updates: List[Dict[str, Any]] | None = None,
    ) -> List[Dict[str, Any]]:
        time_dir = self._normalize_directory(directory)
        if not time_dir.exists() or not time_dir.is_dir():
            raise FileNotFoundError(f"directory not found: {directory}")

        memo_file = self._find_memo_file(time_dir, record_id)
        memo_data = read_json(memo_file) or {}
        conflict_file = time_dir / "conflict_reminder.json"
        conflict_data = read_json(conflict_file) or {}

        history = conflict_data.get("resolution_history", [])
        if not isinstance(history, list):
            history = []
        history.append(self._build_resolution_entry(action, detail))

        resolution = {
            "status": "resolved",
            "selected_action": action,
            "detail": detail or "",
            "resolved_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

        if action == "update_new" and isinstance(updated_memo, dict):
            memo_data.update(updated_memo)
        elif action == "ignore_new":
            memo_data["is_archived"] = True
            memo_data["archived_reason"] = detail or "ignored due to conflict"
        elif action == "keep_both":
            memo_data["conflict_acknowledged"] = True

        memo_data["conflict_resolution"] = resolution

        conflict_data["has_conflict"] = False
        conflict_data["resolution"] = resolution
        conflict_data["resolution_history"] = history

        self._write_json(memo_file, memo_data)
        self._write_json(conflict_file, conflict_data)

        for item in history_updates or []:
            history_directory = item.get("directory")
            history_record_id = item.get("record_id")
            if not history_directory or not history_record_id:
                continue
            normalized_history_directory = self._normalize_directory(str(history_directory))
            self._update_history_record(
                normalized_history_directory,
                str(history_record_id),
                item.get("updated_memo") if isinstance(item.get("updated_memo"), dict) else None,
                {
                    **resolution,
                    "detail": item.get("detail") or detail or "",
                },
            )

        records: List[Dict[str, Any]] = []
        for affected_directory in self._collect_affected_directories(time_dir, history_updates):
            records.extend(record.to_dict() for record in aggregate_time_directory(affected_directory))
        return records
