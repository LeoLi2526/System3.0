from __future__ import annotations

import re
from copy import deepcopy
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List


class MemoViewModelService:
    SENSITIVE_PATTERNS = {
        "password": re.compile(r"(密码|password|passwd)\s*[:：]?\s*([A-Za-z0-9@#_\-!$%^&*]+)", re.IGNORECASE),
        "account": re.compile(r"(账号|account)\s*[:：]?\s*([A-Za-z0-9_\-.@]+)", re.IGNORECASE),
        "phone": re.compile(r"(1\d{10})"),
        "id_card": re.compile(r"(\d{17}[\dXx])"),
        "code": re.compile(r"(验证码|code)\s*[:：]?\s*(\d{4,8})", re.IGNORECASE),
    }

    LONG_TERM_HINTS = (
        "账号",
        "密码",
        "长期",
        "宽带",
        "会员",
        "身份证",
        "银行卡",
        "验证码",
    )

    WORK_TAGS = (
        "客户",
        "会议",
        "方案",
        "商务",
        "需求",
        "出差",
        "项目",
    )

    LIFE_TAGS = (
        "购物",
        "生活",
        "家人",
        "孩子",
        "羽绒服",
        "超市",
        "商场",
    )

    def __init__(self, output_root: Path | None = None):
        self.output_root = Path(output_root) if output_root else None

    def build_standard_memo(self, memo: Dict[str, Any], action_id: str | None = None) -> Dict[str, Any]:
        raw = deepcopy(memo) if isinstance(memo, dict) else {}
        desc = str(raw.get("desc", "") or raw.get("worker_output", "") or "")
        source_description = raw.get("source_description") if isinstance(raw.get("source_description"), dict) else {}
        details = str(source_description.get("details", "") or "")
        content = desc or details

        memo_id = str(raw.get("id") or action_id or "")
        category = str(raw.get("category", "") or "").strip().lower()
        title = self._build_title(raw)
        memo_mode = self._determine_memo_mode(raw, content)
        tag = self._infer_tag(raw, content)
        importance = self._infer_importance(raw, memo_mode, content)
        privacy_meta = self._detect_privacy(content)
        structured_points = self._extract_structured_points(content)
        highlight_terms = self._extract_highlight_terms(title, content, tag)
        expiry_time, expiry_hint, is_near_expiry = self._infer_expiry(raw)
        time_text = self._format_time_text(raw)
        location_text = str(raw.get("location", "") or source_description.get("request_location", "") or "")

        standard = dict(raw)
        standard.update(
            {
                "id": memo_id,
                "title": title,
                "memo_mode": memo_mode,
                "tag": tag,
                "importance": importance,
                "priority_score": self._priority_score(importance),
                "privacy_level": privacy_meta["privacy_level"],
                "is_sensitive": privacy_meta["is_sensitive"],
                "verification_required": privacy_meta["verification_required"],
                "masked_fields": privacy_meta["masked_fields"],
                "content_masked": privacy_meta["content_masked"],
                "content_full": content,
                "structured_points": structured_points,
                "highlight_terms": highlight_terms,
                "expiry_time": expiry_time,
                "expiry_hint": expiry_hint,
                "is_near_expiry": is_near_expiry,
                "ui_meta": {
                    "layout_preference": self._layout_preference(memo_mode),
                    "expandable": memo_mode in {"inspiration", "long_term"},
                    "editable": memo_mode in {"notebook", "long_term"},
                    "tts_available": memo_mode in {"notebook", "reminder", "long_term"},
                    "auto_collapse_seconds": 3 if memo_mode == "inspiration" else 0,
                    "masked_fields": privacy_meta["masked_fields"],
                    "highlight_terms": highlight_terms,
                    "time_text": time_text,
                    "location_text": location_text,
                },
                "reason": raw.get("reason", "rule_based_memo_standardization"),
                "evidence": raw.get("evidence", self._build_evidence(raw, memo_mode, privacy_meta)),
            }
        )
        return standard

    def build_card(self, memo: Dict[str, Any], driving_state: str = "parked") -> Dict[str, Any]:
        memo_mode = str(memo.get("memo_mode", "notebook") or "notebook")
        location_text = memo.get("ui_meta", {}).get("location_text", "") if isinstance(memo.get("ui_meta"), dict) else ""
        time_text = memo.get("ui_meta", {}).get("time_text", "") if isinstance(memo.get("ui_meta"), dict) else ""

        if memo_mode == "inspiration":
            return {
                "card_type": "memo_inspiration",
                "title": memo.get("title", ""),
                "time_text": time_text,
                "location_text": location_text,
                "summary": "记录成功",
                "tag": memo.get("tag", ""),
                "importance": memo.get("importance", "medium"),
                "expandable": True,
                "expanded_content": memo.get("content_full", memo.get("desc", "")),
                "auto_collapse_seconds": 3,
            }

        if memo_mode == "long_term":
            return {
                "card_type": "long_term_memo",
                "title": memo.get("title", ""),
                "content_masked": memo.get("content_masked", ""),
                "content_full": memo.get("content_full", ""),
                "is_sensitive": bool(memo.get("is_sensitive", False)),
                "verification_required": bool(memo.get("verification_required", False)),
                "expiry_hint": memo.get("expiry_hint", ""),
                "searchable": True,
            }

        if memo_mode == "reminder":
            return {
                "card_type": "system_reminder",
                "time_text": time_text or self._format_reminder_label(memo),
                "event_text": memo.get("title", memo.get("item", "")),
                "person_text": self._person_text(memo),
                "location_text": location_text,
                "countdown_text": memo.get("eta_text", ""),
                "weather_hint": memo.get("weather_hint", ""),
                "actions": memo.get("available_actions", ["done", "delay_10m"]),
                "voice_only": driving_state == "driving",
            }

        return {
            "card_type": "memo_notebook",
            "title": memo.get("title", ""),
            "content": memo.get("content_full", memo.get("desc", "")),
            "structured_points": memo.get("structured_points", []),
            "time_text": time_text,
            "location_text": location_text,
            "editable": bool(memo.get("ui_meta", {}).get("editable", False)) and driving_state == "parked",
            "read_aloud_available": bool(memo.get("ui_meta", {}).get("tts_available", False)),
        }

    def build_list_item(self, memo: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": memo.get("id", ""),
            "title": memo.get("title", ""),
            "memo_mode": memo.get("memo_mode", ""),
            "importance": memo.get("importance", "medium"),
            "privacy_level": memo.get("privacy_level", "normal"),
            "time_text": memo.get("ui_meta", {}).get("time_text", "") if isinstance(memo.get("ui_meta"), dict) else "",
            "location_text": memo.get("ui_meta", {}).get("location_text", "") if isinstance(memo.get("ui_meta"), dict) else "",
            "tag": memo.get("tag", ""),
            "expiry_hint": memo.get("expiry_hint", ""),
            "has_conflict": bool(memo.get("has_conflict", False)),
        }

    def _build_title(self, memo: Dict[str, Any]) -> str:
        item = str(memo.get("item", "") or "").strip()
        source_description = memo.get("source_description") if isinstance(memo.get("source_description"), dict) else {}
        details = str(source_description.get("details", "") or memo.get("desc", "") or "").strip()
        tag = self._infer_tag(memo, details)
        base = item or details[:12] or "未命名备忘"
        short_base = re.sub(r"\s+", "", base)
        if len(short_base) > 7:
            short_base = short_base[:7]
        return f"{tag}-{short_base}" if tag and tag not in short_base else short_base

    def _determine_memo_mode(self, memo: Dict[str, Any], content: str) -> str:
        category = str(memo.get("category", "") or "").lower()
        if category == "reminder" or memo.get("reminder_ts"):
            return "reminder"
        if any(keyword in content for keyword in self.LONG_TERM_HINTS):
            return "long_term"
        if self._looks_like_structured_content(content):
            return "notebook"
        if len(content) <= 60 or "灵感" in content or "记一下" in content:
            return "inspiration"
        return "notebook"

    def _infer_tag(self, memo: Dict[str, Any], content: str) -> str:
        text = " ".join(
            [
                str(memo.get("item", "") or ""),
                str(memo.get("category", "") or ""),
                content,
            ]
        )
        for word in self.WORK_TAGS:
            if word in text:
                return "商务"
        for word in self.LIFE_TAGS:
            if word in text:
                return "生活"
        if "学校" in text or "学习" in text:
            return "学习"
        return ""

    def _infer_importance(self, memo: Dict[str, Any], memo_mode: str, content: str) -> str:
        if memo_mode == "reminder":
            return "high"
        if memo_mode == "long_term":
            return "medium"
        if memo_mode == "inspiration" and ("客户" in content or "会议" in content or "需求" in content):
            return "high"
        confidence = float(memo.get("confidence", 0.0) or 0.0)
        if confidence >= 0.95:
            return "high"
        if confidence >= 0.6:
            return "medium"
        return "low"

    def _priority_score(self, importance: str) -> int:
        return {"low": 20, "medium": 50, "high": 80, "critical": 100}.get(importance, 50)

    def _detect_privacy(self, content: str) -> Dict[str, Any]:
        masked_content = content
        masked_fields: List[str] = []
        for field_name, pattern in self.SENSITIVE_PATTERNS.items():
            if not pattern.search(masked_content):
                continue
            masked_fields.append(field_name)
            masked_content = pattern.sub(lambda match: self._mask_match(match), masked_content)

        is_sensitive = bool(masked_fields)
        privacy_level = "verified_required" if is_sensitive else "normal"
        return {
            "is_sensitive": is_sensitive,
            "privacy_level": privacy_level,
            "verification_required": is_sensitive,
            "masked_fields": masked_fields,
            "content_masked": masked_content,
        }

    def _mask_match(self, match: re.Match[str]) -> str:
        groups = [group for group in match.groups() if group is not None]
        if not groups:
            value = match.group(0)
            return self._mask_token(value)
        if len(groups) == 1:
            return self._mask_token(groups[0])
        prefix = groups[0]
        value = groups[-1]
        return f"{prefix}：{self._mask_token(value)}"

    def _mask_token(self, token: str) -> str:
        token = str(token or "")
        if len(token) <= 2:
            return "*" * len(token)
        if len(token) <= 6:
            return token[0] + ("*" * (len(token) - 2)) + token[-1]
        return token[:2] + ("*" * (len(token) - 4)) + token[-2:]

    def _looks_like_structured_content(self, content: str) -> bool:
        return any(marker in content for marker in ("1.", "2.", "3.", "；", "\n", "会议"))

    def _extract_structured_points(self, content: str) -> List[str]:
        if not content:
            return []
        normalized = content.replace("；", "\n").replace(";", "\n")
        normalized = re.sub(r"\s*[0-9]+[.、]\s*", "\n", normalized)
        points = [item.strip(" \n-") for item in normalized.splitlines() if item.strip(" \n-")]
        if len(points) <= 1 and "，" in normalized:
            points = [item.strip() for item in normalized.split("，") if item.strip()]
        return points[:6]

    def _extract_highlight_terms(self, title: str, content: str, tag: str) -> List[str]:
        candidates = [title, tag]
        for keyword in ("客户", "会议", "方案", "机场", "学校", "出差", "密码", "账号"):
            if keyword in content:
                candidates.append(keyword)
        result = []
        for item in candidates:
            item = str(item or "").strip()
            if item and item not in result:
                result.append(item)
        return result[:5]

    def _infer_expiry(self, memo: Dict[str, Any]) -> tuple[str, str, bool]:
        for field in ("deadline_ts", "end_ts", "reminder_ts", "start_ts"):
            value = str(memo.get(field, "") or "").strip()
            parsed = self._parse_datetime(value)
            if not parsed:
                continue
            delta = parsed - datetime.now()
            if delta <= timedelta(days=3):
                days = max(delta.days, 0)
                hint = "今天到期" if days == 0 else f"{days}天后到期"
                return parsed.strftime("%Y-%m-%d %H:%M:%S"), hint, True
            return parsed.strftime("%Y-%m-%d %H:%M:%S"), "", False
        return "", "", False

    def _parse_datetime(self, value: str) -> datetime | None:
        if not value:
            return None
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%Y-%m-%d_%H-%M-%S"):
            try:
                return datetime.strptime(value, fmt)
            except ValueError:
                continue
        return None

    def _format_time_text(self, memo: Dict[str, Any]) -> str:
        for field in ("reminder_ts", "start_ts", "deadline_ts", "source_start_time"):
            value = str(memo.get(field, "") or "").strip()
            if not value:
                continue
            parsed = self._parse_datetime(value)
            if parsed:
                if field == "source_start_time":
                    return parsed.strftime("%H:%M")
                return parsed.strftime("%Y-%m-%d %H:%M")
            return value
        return ""

    def _layout_preference(self, memo_mode: str) -> str:
        return {
            "inspiration": "top_banner",
            "notebook": "right_panel",
            "long_term": "center_modal",
            "reminder": "top_banner",
        }.get(memo_mode, "right_panel")

    def _build_evidence(self, memo: Dict[str, Any], memo_mode: str, privacy_meta: Dict[str, Any]) -> str:
        evidence_parts = [f"memo_mode={memo_mode}"]
        if privacy_meta["masked_fields"]:
            evidence_parts.append(f"masked_fields={','.join(privacy_meta['masked_fields'])}")
        if memo.get("category"):
            evidence_parts.append(f"category={memo.get('category')}")
        return "; ".join(evidence_parts)

    def _format_reminder_label(self, memo: Dict[str, Any]) -> str:
        raw = str(memo.get("reminder_ts", "") or memo.get("start_ts", "") or "")
        parsed = self._parse_datetime(raw)
        if parsed:
            return parsed.strftime("%H:%M 提醒")
        return raw or "提醒"

    def _person_text(self, memo: Dict[str, Any]) -> str:
        participants = memo.get("participants", [])
        if isinstance(participants, list) and participants:
            return f"与{'、'.join([str(item) for item in participants[:2]])}"
        assignee = str(memo.get("assignee", "") or "")
        return assignee
