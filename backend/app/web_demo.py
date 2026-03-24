from __future__ import annotations

import json
import mimetypes
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse


PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from workers.supervisor import SupervisorWorker
from backend.app.services.ui_scene_service import UISceneService
from backend.app.services.conflict_resolution import ConflictResolutionService
from backend.app.services.reminder_scheduler_service import ReminderSchedulerService


OUTPUT_ROOT = PROJECT_ROOT / "output" / "memo_extraction"
STATIC_ROOT = Path(__file__).resolve().parent / "static"


class WebDemoApplication:
    def __init__(self):
        os.environ.setdefault("AUTO_CONFIRM", "true")
        self.scene_service = UISceneService(OUTPUT_ROOT)
        self.supervisor = SupervisorWorker(auto_execute=True)
        self.conflict_service = ConflictResolutionService(PROJECT_ROOT / "output")
        self.reminder_service = ReminderSchedulerService()

    def process_text(self, text: str) -> dict:
        result = self.supervisor.process_request(text_input=text, auto_select_all=True)
        latest_scene = self.scene_service.latest_scene()
        return {
            "ok": True,
            "classified_results": result.get("classified_results", []),
            "final_responses": result.get("final_responses", []),
            "scene": latest_scene,
        }

    def get_scene(self) -> dict:
        return self.scene_service.latest_scene()

    def get_memos(self, memo_mode: str = "", keyword: str = "") -> dict:
        memos = self.scene_service.collect_memos(keyword=keyword, memo_mode=memo_mode)
        return {
            "items": [self.scene_service.memo_service.build_list_item(item) for item in memos],
            "total": len(memos),
        }

    def get_memo_detail(self, memo_id: str) -> dict:
        memo = self.scene_service.get_memo_by_id(memo_id)
        if not memo:
            return {"ok": False, "error": "memo_not_found"}
        return {
            "ok": True,
            "memo": memo,
            "card": self.scene_service.memo_service.build_card(memo),
        }

    def get_conflict(self, request_maker: str = "", start_time: str = "") -> dict:
        target_dir = OUTPUT_ROOT / request_maker / start_time if request_maker and start_time else None
        if target_dir and (target_dir / "conflict_reminder.json").exists():
            with (target_dir / "conflict_reminder.json").open("r", encoding="utf-8") as f:
                return json.load(f)
        latest_scene = self.get_scene()
        secondary_cards = latest_scene.get("secondary_cards", [])
        for card in secondary_cards:
            if card.get("card_type") == "conflict_summary":
                return card
        return {
            "has_conflict": False,
            "summary": "",
            "options": [],
        }

    def resolve_conflict(self, payload: dict) -> dict:
        records = self.conflict_service.resolve(
            directory=payload.get("directory", ""),
            record_id=payload.get("record_id", ""),
            action=payload.get("action", "keep_both"),
            detail=payload.get("detail", ""),
            updated_memo=payload.get("updated_memo") if isinstance(payload.get("updated_memo"), dict) else None,
            history_updates=payload.get("history_updates") if isinstance(payload.get("history_updates"), list) else None,
        )
        directory = str(payload.get("directory", "") or "")
        if directory:
            self.scene_service.refresh_scene_for_directory(Path(directory))
        return {
            "ok": True,
            "records": records,
            "scene": self.get_scene(),
        }

    def verify_sensitive(self, payload: dict) -> dict:
        memo_id = str(payload.get("memo_id", "") or "")
        verification_method = str(payload.get("verification_method", "voice") or "voice")
        verification_value = str(payload.get("verification_value", "") or "")
        memo = self.scene_service.get_memo_by_id(memo_id)
        if memo:
            expected = "1234"
            passed = verification_method == "voice" or verification_value == expected
            return {
                "ok": passed,
                "verification_method": verification_method,
                "unlocked": passed,
                "content_full": memo.get("content_full", memo.get("desc", "")) if passed else "",
                "valid_seconds": 300 if passed else 0,
                "error": "verification_failed" if not passed else "",
            }
        return {"ok": False, "error": "memo_not_found"}

    def reminder_action(self, payload: dict) -> dict:
        reminder_state = payload.get("reminder_state") if isinstance(payload.get("reminder_state"), dict) else {}
        action = str(payload.get("action", "") or "")
        updated = self.reminder_service.apply_action(reminder_state, action)
        return {"ok": True, "reminder_state": updated}

    def rebuild_scene(self, payload: dict) -> dict:
        memo_id = str(payload.get("memo_id", "") or "")
        user_intent = str(payload.get("user_intent", "") or "")
        directory = self.scene_service.find_record_directory(memo_id)
        if not directory:
            return {"ok": False, "error": "memo_not_found"}
        scene = self.scene_service.refresh_scene_for_directory(directory, user_intent=user_intent)
        return {"ok": True, "scene": scene}


APP = WebDemoApplication()


class WebDemoHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)

        if parsed.path == "/":
            return self._send_static_file(STATIC_ROOT / "index.html")
        if parsed.path.startswith("/static/"):
            relative_path = parsed.path.removeprefix("/static/")
            return self._send_static_file(STATIC_ROOT / relative_path)

        if parsed.path == "/api/scene":
            return self._send_json(200, APP.get_scene())
        if parsed.path == "/api/memos":
            return self._send_json(
                200,
                APP.get_memos(
                    memo_mode=self._first(query.get("memo_mode")),
                    keyword=self._first(query.get("keyword")),
                ),
            )
        if parsed.path == "/api/memo":
            return self._send_json(200, APP.get_memo_detail(self._first(query.get("memo_id"))))
        if parsed.path == "/api/conflict":
            return self._send_json(
                200,
                APP.get_conflict(
                    request_maker=self._first(query.get("request_maker")),
                    start_time=self._first(query.get("start_time")),
                ),
            )

        return self._send_json(404, {"ok": False, "error": "not_found"})

    def do_POST(self):
        parsed = urlparse(self.path)
        payload = self._read_json_body()

        if parsed.path == "/api/process":
            text = str(payload.get("text", "") or payload.get("full_text", ""))
            return self._send_json(200, APP.process_text(text))
        if parsed.path == "/api/conflict/resolve":
            return self._send_json(200, APP.resolve_conflict(payload))
        if parsed.path == "/api/verify":
            return self._send_json(200, APP.verify_sensitive(payload))
        if parsed.path == "/api/reminder/action":
            return self._send_json(200, APP.reminder_action(payload))
        if parsed.path == "/api/rebuild-scene":
            return self._send_json(200, APP.rebuild_scene(payload))

        return self._send_json(404, {"ok": False, "error": "not_found"})

    def log_message(self, format: str, *args):
        return

    def _read_json_body(self) -> dict:
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            content_length = 0
        if content_length <= 0:
            return {}
        raw = self.rfile.read(content_length)
        try:
            data = json.loads(raw.decode("utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _send_json(self, status: int, payload: dict):
        body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_static_file(self, path: Path):
        try:
            resolved = path.resolve()
            static_root = STATIC_ROOT.resolve()
            if static_root not in resolved.parents and resolved != static_root:
                return self._send_json(403, {"ok": False, "error": "forbidden"})
            if not resolved.exists() or not resolved.is_file():
                return self._send_json(404, {"ok": False, "error": "not_found"})

            content_type, _ = mimetypes.guess_type(str(resolved))
            body = resolved.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", content_type or "application/octet-stream")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except Exception:
            return self._send_json(500, {"ok": False, "error": "static_file_error"})

    def _first(self, values):
        if not values:
            return ""
        return values[0]


def run(host: str = "127.0.0.1", port: int = 8000):
    server = ThreadingHTTPServer((host, port), WebDemoHandler)
    print(f"Web demo running at http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    run(host=os.getenv("WEB_DEMO_HOST", "127.0.0.1"), port=int(os.getenv("WEB_DEMO_PORT", "8000")))