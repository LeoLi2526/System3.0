from __future__ import annotations

import json
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer


# --- Config ---
ROOT_DIR = Path(__file__).resolve().parents[2]  # .../System2.0
OUTPUT_DIR = ROOT_DIR / "output"
MEMO_ROOT = OUTPUT_DIR / "memo_extraction"

# We keep schema fixed and UI-controllable.


class UIBlock(BaseModel):
    id: str
    kind: str  # conflict|todo|memo|driving|environment
    title: str
    summary: str
    score: float = Field(ge=0.0, le=1.0)
    region: str  # primary|secondary|tertiary
    emphasis: str  # high|medium|low
    color: str  # css color token
    icon: str  # token
    source: Dict[str, Any] = Field(default_factory=dict)


class UIState(BaseModel):
    ts: float
    session_key: str
    speaker: str
    blocks: List[UIBlock]
    meta: Dict[str, Any] = Field(default_factory=dict)


@dataclass
class LatestSession:
    speaker: str
    session_key: str
    path: Path


def _safe_read_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _list_sessions() -> List[LatestSession]:
    sessions: List[LatestSession] = []
    if not MEMO_ROOT.exists():
        return sessions

    for speaker_dir in sorted(MEMO_ROOT.glob("Speaker_*")):
        if not speaker_dir.is_dir():
            continue
        speaker = speaker_dir.name
        for session_dir in sorted(speaker_dir.iterdir()):
            if not session_dir.is_dir():
                continue
            sessions.append(LatestSession(speaker=speaker, session_key=session_dir.name, path=session_dir))

    # newest by folder mtime
    sessions.sort(key=lambda s: s.path.stat().st_mtime, reverse=True)
    return sessions


def _pick_latest_session(prefer_speaker: Optional[str] = None) -> Optional[LatestSession]:
    sessions = _list_sessions()
    if prefer_speaker:
        for s in sessions:
            if s.speaker == prefer_speaker:
                return s
    return sessions[0] if sessions else None


def _compute_context(session_path: Path) -> Dict[str, Any]:
    # Optional context that affects salience in driving environment.
    driving = _safe_read_json(session_path / "driving_data.json") or {}
    camera = _safe_read_json(session_path / "camera_data.json") or {}

    avg_speed = None
    try:
        avg_speed = float(driving.get("summary", {}).get("avg_speed_kmh"))
    except Exception:
        avg_speed = None

    weather = str(camera.get("weather", ""))
    road = str(camera.get("road_condition", ""))

    # Simple risk heuristic: rain/wet + speed => reduce cognitive load, emphasize only critical items.
    env_risk = 0.0
    if "雨" in weather:
        env_risk += 0.25
    if "湿" in road:
        env_risk += 0.25
    if avg_speed is not None:
        if avg_speed >= 60:
            env_risk += 0.35
        elif avg_speed >= 40:
            env_risk += 0.2

    env_risk = max(0.0, min(1.0, env_risk))

    return {
        "avg_speed_kmh": avg_speed,
        "weather": weather,
        "road_condition": road,
        "env_risk": env_risk,
    }


def _score_conflict(conflict_json: Dict[str, Any], env_risk: float) -> float:
    has_conflict = str(conflict_json.get("has_conflict", "false")).lower() == "true"
    conf = float(conflict_json.get("confidence", 0.0) or 0.0)
    if not has_conflict:
        return 0.0
    # Conflicts are always important; in high env risk, we keep it high but avoid extra clutter elsewhere.
    base = 0.85 + 0.1 * conf
    return min(1.0, base + 0.05 * env_risk)


def _score_action(action_json: Dict[str, Any], env_risk: float) -> float:
    category = str(action_json.get("category", ""))
    conf = float(action_json.get("confidence", 0.0) or 0.0)
    desc = str(action_json.get("desc", ""))

    urgency = 0.35
    if category in {"schedule", "todo"}:
        urgency += 0.25
    if "今天" in desc or "明天" in desc or "后天" in desc:
        urgency += 0.2

    base = urgency + 0.2 * conf

    # In higher env risk, we down-rank non-critical blocks to reduce distraction.
    base *= (1.0 - 0.25 * env_risk)
    return max(0.0, min(1.0, base))


def _region_from_score(score: float) -> Tuple[str, str]:
    if score >= 0.8:
        return "primary", "high"
    if score >= 0.55:
        return "secondary", "medium"
    return "tertiary", "low"


def _color_for(kind: str, emphasis: str) -> str:
    # Car-friendly: dark background, limited saturated colors.
    if kind == "conflict":
        return "var(--c-danger)" if emphasis == "high" else "var(--c-danger-dim)"
    if kind in {"todo", "schedule"}:
        return "var(--c-accent)" if emphasis != "low" else "var(--c-accent-dim)"
    if kind == "environment":
        return "var(--c-info)" if emphasis != "low" else "var(--c-info-dim)"
    if kind == "driving":
        return "var(--c-neutral)"
    return "var(--c-neutral)"


def _icon_for(kind: str) -> str:
    return {
        "conflict": "alert",
        "todo": "check",
        "schedule": "calendar",
        "memo": "note",
        "environment": "cloud",
        "driving": "speed",
    }.get(kind, "dot")


def build_ui_state(prefer_speaker: Optional[str] = None) -> UIState:
    latest = _pick_latest_session(prefer_speaker)
    if not latest:
        return UIState(ts=time.time(), session_key="", speaker="", blocks=[], meta={"error": "no output found"})

    ctx = _compute_context(latest.path)
    env_risk = float(ctx.get("env_risk", 0.0) or 0.0)

    blocks: List[UIBlock] = []

    # 1) Environment status block (low attention, but helps explain why UI is sparse)
    env_score = 0.3 + 0.4 * env_risk
    env_region, env_emph = _region_from_score(env_score)
    blocks.append(
        UIBlock(
            id=f"env::{latest.speaker}::{latest.session_key}",
            kind="environment",
            title="驾驶环境",
            summary=f"天气：{ctx.get('weather') or '未知'}；路况：{ctx.get('road_condition') or '未知'}；均速：{ctx.get('avg_speed_kmh') or '未知'} km/h",
            score=env_score,
            region=env_region,
            emphasis=env_emph,
            color=_color_for("environment", env_emph),
            icon=_icon_for("environment"),
            source=ctx,
        )
    )

    # 2) Conflict reminder (highest priority)
    conflict_path = latest.path / "conflict_reminder.json"
    conflict_json = _safe_read_json(conflict_path)
    if conflict_json:
        c_score = _score_conflict(conflict_json, env_risk)
        c_region, c_emph = _region_from_score(c_score)
        blocks.append(
            UIBlock(
                id=f"conflict::{latest.speaker}::{latest.session_key}",
                kind="conflict",
                title="冲突提醒",
                summary=str(conflict_json.get("conflicts_description", "无")),
                score=c_score,
                region=c_region,
                emphasis=c_emph,
                color=_color_for("conflict", c_emph),
                icon=_icon_for("conflict"),
                source=conflict_json,
            )
        )

    # 3) Action extractions (schedule/todo/memo)
    for p in sorted(latest.path.glob("action_*.json"), key=lambda x: x.stat().st_mtime, reverse=True)[:8]:
        a = _safe_read_json(p)
        if not a:
            continue
        kind = str(a.get("category") or "memo")
        score = _score_action(a, env_risk)
        region, emph = _region_from_score(score)
        blocks.append(
            UIBlock(
                id=f"action::{p.name}",
                kind=kind,
                title=str(a.get("item") or "记录"),
                summary=str(a.get("desc") or ""),
                score=score,
                region=region,
                emphasis=emph,
                color=_color_for(kind, emph),
                icon=_icon_for(kind),
                source=a,
            )
        )

    # 4) If env risk is high, reduce tertiary noise
    if env_risk >= 0.5:
        blocks = [b for b in blocks if b.region != "tertiary" or b.kind in {"environment"}]

    # Sort by score desc
    blocks.sort(key=lambda b: b.score, reverse=True)

    return UIState(
        ts=time.time(),
        session_key=latest.session_key,
        speaker=latest.speaker,
        blocks=blocks,
        meta={
            "output_dir": str(OUTPUT_DIR),
            "env_risk": env_risk,
        },
    )


# --- File watching + SSE event fanout ---

class ChangeBus:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._version = 0

    def bump(self) -> int:
        with self._lock:
            self._version += 1
            return self._version

    def version(self) -> int:
        with self._lock:
            return self._version


BUS = ChangeBus()


class OutputEventHandler(FileSystemEventHandler):
    def on_any_event(self, event):  # type: ignore[override]
        # any write in output triggers UI refresh
        if event.is_directory:
            return
        path = str(getattr(event, "src_path", ""))
        if "/output/" in path and path.endswith(".json"):
            BUS.bump()


def start_watcher() -> Observer:
    observer = Observer()
    handler = OutputEventHandler()
    watch_path = str(OUTPUT_DIR)
    if not os.path.exists(watch_path):
        os.makedirs(watch_path, exist_ok=True)
    observer.schedule(handler, watch_path, recursive=True)
    observer.start()
    return observer


app = FastAPI(title="Dynamic Car UI State Server", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"] ,
    allow_headers=["*"],
)

_observer: Optional[Observer] = None


@app.on_event("startup")
def _on_startup() -> None:
    global _observer
    _observer = start_watcher()


@app.on_event("shutdown")
def _on_shutdown() -> None:
    global _observer
    if _observer:
        _observer.stop()
        _observer.join(timeout=2)
        _observer = None


@app.get("/health")
def health() -> Dict[str, Any]:
    return {"ok": True, "version": BUS.version(), "output": str(OUTPUT_DIR)}


@app.get("/state")
def get_state(speaker: Optional[str] = None) -> JSONResponse:
    state = build_ui_state(prefer_speaker=speaker)
    return JSONResponse(state.model_dump())


@app.get("/version")
def get_version() -> Dict[str, Any]:
    return {"version": BUS.version(), "ts": time.time()}
