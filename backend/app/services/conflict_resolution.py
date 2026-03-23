from __future__ import annotations

import json
import importlib
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List


AUXILIARY_FILENAMES = {
    "camera_data.json",
    "driving_data.json",
    "conflict_reminder.json",
    "priority_score.json",
}


class ConflictResolutionService:
    def __init__(self, output_root: Path):
        self.output_root = output_root

    def _load_optional_symbol(self, module_name: str, symbol_name: str) -> Any:
        try:
            module = importlib.import_module(module_name, package=__package__)
            return getattr(module, symbol_name, None)
        except Exception:
            return None

    def _read_json(self, path: Path) -> Dict[str, Any] | None:
        read_json = self._load_optional_symbol(".io_utils", "read_json")
        if callable(read_json):
            result = read_json(path)
            return result if isinstance(result, dict) else None

        try:
            with path.open("r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else None
        except Exception:
            return None

    def _aggregate_directory_records(self, directory: Path) -> List[Dict[str, Any]]:
        aggregate_time_directory = self._load_optional_symbol(".aggregator", "aggregate_time_directory")
        if callable(aggregate_time_directory):
            results = []
            for record in aggregate_time_directory(directory):
                if hasattr(record, "to_dict"):
                    results.append(record.to_dict())
                elif isinstance(record, dict):
                    results.append(record)
            return results

        aggregated: List[Dict[str, Any]] = []
        for candidate in sorted(directory.glob("*.json")):
            if candidate.name in AUXILIARY_FILENAMES:
                continue
            data = self._read_json(candidate)
            if not data:
                continue
            aggregated.append(data)
        return aggregated

    def _normalize_action(self, action: str) -> str:
        action_aliases = {
            "keep_old_ignore_new": "ignore_new",
            "delete_old_keep_new": "update_new",
            "modify_new": "update_new",
            "preserve_both": "keep_both",
        }
        normalized = action_aliases.get(str(action or "").strip(), str(action or "").strip())
        if normalized not in {"ignore_new", "update_new", "keep_both", "replace_old_with_new", "merge_into_new", "merge_into_old"}:
            raise ValueError(f"unsupported conflict resolution action: {action}")
        return normalized

    def _is_empty_value(self, value: Any) -> bool:
        return value in {None, "", [], {}}

    def _merge_records(self, base: Dict[str, Any], incoming: Dict[str, Any], prefer_base: bool) -> Dict[str, Any]:
        merged = dict(base)
        for key, value in incoming.items():
            if key == "conflict_resolution":
                continue
            if key not in merged or self._is_empty_value(merged.get(key)):
                merged[key] = value
                continue
            if isinstance(merged.get(key), dict) and isinstance(value, dict):
                merged[key] = self._merge_records(merged[key], value, prefer_base)
                continue
            if not prefer_base and not self._is_empty_value(value):
                merged[key] = value
        return merged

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
            data = self._read_json(candidate) or {}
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
        history_action: str | None = None,
    ) -> None:
        memo_file = self._find_memo_file(directory, record_id)
        memo_data = self._read_json(memo_file) or {}
        normalized_history_action = str(history_action or "acknowledge").strip() or "acknowledge"
        if normalized_history_action == "replace_with_new" and isinstance(updates, dict):
            memo_data = dict(updates)
        elif normalized_history_action == "merge_from_new" and isinstance(updates, dict):
            memo_data = self._merge_records(memo_data, updates, prefer_base=True)
        elif isinstance(updates, dict):
            memo_data.update(updates)

        if normalized_history_action == "archive":
            memo_data["is_archived"] = True
            memo_data["archived_reason"] = resolution.get("detail", "") or "archived due to conflict resolution"
        elif normalized_history_action == "update":
            pass
        else:
            memo_data["conflict_acknowledged"] = True

        memo_data["conflict_resolution"] = {
            **resolution,
            "applied_to": "history_record",
            "history_action": normalized_history_action,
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
        normalized_action = self._normalize_action(action)
        time_dir = self._normalize_directory(directory)
        if not time_dir.exists() or not time_dir.is_dir():
            raise FileNotFoundError(f"directory not found: {directory}")

        memo_file = self._find_memo_file(time_dir, record_id)
        memo_data = self._read_json(memo_file) or {}
        conflict_file = time_dir / "conflict_reminder.json"
        conflict_data = self._read_json(conflict_file) or {}

        history = conflict_data.get("resolution_history", [])
        if not isinstance(history, list):
            history = []
        history.append(self._build_resolution_entry(normalized_action, detail))

        resolution = {
            "status": "resolved",
            "selected_action": normalized_action,
            "detail": detail or "",
            "resolved_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

        if normalized_action == "update_new" and isinstance(updated_memo, dict):
            memo_data.update(updated_memo)
        elif normalized_action == "ignore_new":
            memo_data["is_archived"] = True
            memo_data["archived_reason"] = detail or "ignored due to conflict"
        elif normalized_action == "keep_both":
            memo_data["conflict_acknowledged"] = True
        elif normalized_action == "merge_into_new":
            merged_from_records: List[str] = []
            for item in history_updates or []:
                history_directory = item.get("directory")
                history_record_id = item.get("record_id")
                if not history_directory or not history_record_id:
                    continue
                history_file = self._find_memo_file(self._normalize_directory(str(history_directory)), str(history_record_id))
                history_data = self._read_json(history_file) or {}
                memo_data = self._merge_records(memo_data, history_data, prefer_base=True)
                merged_from_records.append(str(history_record_id))
            if isinstance(updated_memo, dict):
                memo_data.update(updated_memo)
            if merged_from_records:
                memo_data["merged_from_records"] = merged_from_records
                memo_data["conflict_acknowledged"] = True
        elif normalized_action == "merge_into_old":
            memo_data["is_archived"] = True
            memo_data["archived_reason"] = detail or "merged into history record"
        elif normalized_action == "replace_old_with_new":
            memo_data["is_archived"] = True
            memo_data["archived_reason"] = detail or "replaced history record with new memo"

        memo_data["conflict_resolution"] = resolution

        conflict_data["has_conflict"] = "false"
        conflict_data["resolution"] = resolution
        conflict_data["resolution_history"] = history

        self._write_json(memo_file, memo_data)
        self._write_json(conflict_file, conflict_data)

        for item in history_updates or []:
            history_directory = item.get("directory")
            history_record_id = item.get("record_id")
            if not history_directory or not history_record_id:
                continue
            item_history_action = str(item.get("history_action") or "acknowledge")
            item_updates = item.get("updated_memo") if isinstance(item.get("updated_memo"), dict) else None
            if normalized_action == "replace_old_with_new":
                item_history_action = "replace_with_new"
                item_updates = dict(memo_data)
            elif normalized_action == "merge_into_old":
                item_history_action = "merge_from_new"
                item_updates = dict(memo_data)
            normalized_history_directory = self._normalize_directory(str(history_directory))
            self._update_history_record(
                normalized_history_directory,
                str(history_record_id),
                item_updates,
                {
                    **resolution,
                    "detail": item.get("detail") or detail or "",
                },
                item_history_action,
            )

        records: List[Dict[str, Any]] = []
        for affected_directory in self._collect_affected_directories(time_dir, history_updates):
            records.extend(self._aggregate_directory_records(affected_directory))
        return records
