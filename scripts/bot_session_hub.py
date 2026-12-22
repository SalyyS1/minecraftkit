"""Bot sessions that stay open across several MCP calls.

A session is a real player on a server (``live_bot``). A rehearsal without a server exists only when
the caller asks for ``simulate=True``; then the id, the state, every detail and every picture carry
the word SIMULATED. A missing Node.js, package or server is an error, never a silent simulation.
"""

from __future__ import annotations

import atexit
import secrets
import time
from pathlib import Path
from typing import Any

import bot_engine
import live_bot
import visual_capture

MAX_FRAMES = 24
WORD = "SIMULATED"


class BotSessionHub:
    """Registry of open sessions with a limit on number and idle time."""

    def __init__(self, max_sessions: int = 8, idle_timeout_seconds: float = 300.0, kit_root: Path | None = None) -> None:
        self.max_sessions = max(1, max_sessions)
        self.idle_timeout_seconds = max(30.0, idle_timeout_seconds)
        self.kit_root = kit_root or Path(__file__).resolve().parents[1]
        self._sessions: dict[str, dict[str, Any]] = {}
        atexit.register(self.close_all)

    # ----------------------------------------------------------------- bookkeeping

    def _drop(self, sid: str) -> dict[str, Any] | None:
        entry = self._sessions.pop(sid, None)
        if entry is not None and entry["bot"] is not None:
            entry["bot"].close()
        return entry

    def reap_idle(self) -> list[str]:
        """End sessions that were idle too long or whose bot process has ended."""
        now = time.monotonic()
        ended = [sid for sid, entry in self._sessions.items()
                 if now - entry["last_active"] > self.idle_timeout_seconds or (entry["bot"] is not None and not entry["bot"].alive)]
        for sid in ended:
            self._drop(sid)
        return ended

    def close_all(self) -> None:
        for sid in list(self._sessions):
            self._drop(sid)

    def total_ram_mb(self) -> float:
        """Memory of all bot processes as they last reported it."""
        return round(sum(float(e["bot"].state.get("ram_mb") or 0) for e in self._sessions.values() if e["bot"] is not None), 1)

    def _entry(self, session_id: str) -> dict[str, Any]:
        self.reap_idle()
        entry = self._sessions.get(session_id)
        if entry is None:
            raise ValueError(f"No open session {session_id!r}. It may have ended after {self.idle_timeout_seconds:.0f} idle "
                             "seconds; start a new one with mc_bot_session_start.")
        entry["last_active"] = time.monotonic()
        return entry

    def _state(self, entry: dict[str, Any]) -> dict[str, Any]:
        state = dict(entry["bot"].state) if entry["bot"] is not None else entry["simulated"].to_snapshot_dict()
        state["stages"] = list(entry["steps"])
        return state

    def _frame(self, sid: str, entry: dict[str, Any], what: str) -> str:
        kind = "LIVE BOT" if entry["bot"] is not None else WORD
        png = visual_capture.render_bot_snapshot_png(self._state(entry), title=f"{kind}: {what} ({sid})".upper())
        entry["frames"] = [*entry["frames"], png][-MAX_FRAMES:]
        return visual_capture.encode_png_base64(png)

    def _marks(self, entry: dict[str, Any]) -> dict[str, Any]:
        if entry["bot"] is not None:
            return {"simulated": False}
        return {"simulated": True, "simulation_note": f"{WORD}: no player joined a server. Replies are the ones you supplied."}

    # ----------------------------------------------------------------- calls

    def start_session(
        self,
        *,
        host: str = "127.0.0.1",
        port: int = 25565,
        username: str = "MCKitFreeBot",
        version: str = "",
        password: str = "",
        tier: str = "tier1-protocol",
        initial_state: dict[str, Any] | None = None,
        simulate: bool = False,
    ) -> dict[str, Any]:
        self.reap_idle()
        if len(self._sessions) >= self.max_sessions:
            raise RuntimeError(f"{self.max_sessions} sessions are open, which is the limit. Stop one first.")
        if tier != "tier1-protocol":
            raise ValueError("Sessions use bots without graphics (tier1-protocol) only.")
        if initial_state and not simulate:
            raise ValueError("'initial_state' describes a made-up server. Pass simulate=true to use it.")
        kind = "simulated" if simulate else "live"
        sid = f"{kind}-{username.lower()}-{secrets.token_hex(3)}"
        entry: dict[str, Any] = {"bot": None, "simulated": None, "password": password, "last_active": time.monotonic(),
                                 "frames": [], "steps": [], "username": username, "server": f"{host}:{port}"}
        result: dict[str, Any] = {}
        if simulate:
            entry["simulated"] = self._simulated_state(sid, host, port, username, version, password, initial_state)
        else:
            live_bot.check_requirements(self.kit_root)
            probe = bot_engine.ping_minecraft_server(host, port, timeout_seconds=4.0)
            if not probe.get("reachable"):
                raise RuntimeError(f"No Minecraft server answers at {host}:{port}. Start it or correct host and port.")
            entry["bot"] = live_bot.LiveBot(kit_root=self.kit_root, host=host, port=port, username=username, version=version,
                                            password=password, idle_seconds=self.idle_timeout_seconds)
            result["join_ms"] = entry["bot"].join_ms
            login = entry["bot"].step("auth")
            self._remember(entry, "auth", login["passed"], login["detail"])
            result["login"] = {"passed": login["passed"], "detail": login["detail"]}
        self._sessions[sid] = entry
        picture = self._frame(sid, entry, "session start")
        return {"session_id": sid, **self._marks(entry), **result, "active_sessions": len(self._sessions),
                "bot_memory_mb": self.total_ram_mb(), "state": self._state(entry), "snapshot_png_base64": picture}

    @staticmethod
    def _simulated_state(sid: str, host: str, port: int, username: str, version: str, password: str,
                         supplied: dict[str, Any] | None) -> bot_engine.BotSessionState:
        state = bot_engine.BotSessionState(session_id=sid, username=username, server_host=host, server_port=int(port),
                                           version=version or "?", status=WORD, auth_state=WORD)
        hidden = (password,) if password else ()
        supplied = supplied or {}
        state.chat = [bot_engine.redact_bot_text(str(line), hidden) for line in supplied.get("chat") or []]
        state.open_gui = dict(supplied["open_gui"]) if isinstance(supplied.get("open_gui"), dict) else None
        state.scoreboard = dict(supplied["scoreboard"]) if isinstance(supplied.get("scoreboard"), dict) else state.scoreboard
        state.entities = list(supplied.get("entities") or [])
        for key in ("tps", "health", "food"):
            if isinstance(supplied.get(key), (int, float)):
                setattr(state, key, float(supplied[key]))
        return state

    @staticmethod
    def _remember(entry: dict[str, Any], action: str, passed: bool | None, detail: str) -> None:
        entry["steps"].append({"index": len(entry["steps"]) + 1, "name": detail[:80], "action": action, "passed": passed, "detail": detail})

    def execute_action(
        self,
        *,
        session_id: str,
        action: str,
        message: str = "",
        slot: int | None = None,
        position: dict[str, float] | None = None,
        mock_reply: str = "",
        mock_gui: dict[str, Any] | None = None,
        capture_snapshot: bool = True,
    ) -> dict[str, Any]:
        entry = self._entry(session_id)
        act = action.strip().lower()
        if act not in ("command", "chat", "move", "click_slot", "close_gui", "snapshot"):
            raise ValueError(f"Unsupported action: {action!r}")
        if act in ("command", "chat") and not message.strip():
            raise ValueError(f"'message' is required for action={act}.")
        if act == "move" and not (isinstance(position, dict) and {"x", "z"} <= position.keys()):
            raise ValueError("'position' with x and z is required for action=move.")
        if act == "click_slot" and slot is None:
            raise ValueError("'slot' is required for action=click_slot.")
        if entry["bot"] is not None and (mock_reply or mock_gui):
            raise ValueError("'mock_reply' and 'mock_gui' work only in a session started with simulate=true.")
        run = self._live if entry["bot"] is not None else self._simulated
        outcome = run(entry, act, message.strip(), slot, position or {}, mock_reply, mock_gui)
        detail = bot_engine.redact_bot_text(outcome["detail"], (entry["password"],) if entry["password"] else ())
        self._remember(entry, act, outcome["passed"], detail)
        picture = self._frame(session_id, entry, act) if capture_snapshot else None
        result = {"session_id": session_id, **self._marks(entry), "action": act, "passed": outcome["passed"], "detail": detail,
                  "elapsed_ms": outcome.get("elapsed_ms"), "frame_count": len(entry["frames"]), "state": self._state(entry),
                  "snapshot_png_base64": picture}
        if outcome["passed"] is False:
            result.update(ok=False, error=detail)
        return result

    @staticmethod
    def _live(entry: dict[str, Any], act: str, message: str, slot: int | None, position: dict[str, float],
              _reply: str, _gui: dict[str, Any] | None) -> dict[str, Any]:
        values: dict[str, Any] = {}
        if act in ("command", "chat"):
            values["message"] = f"/{message}" if act == "command" and not message.startswith("/") else message
        elif act == "click_slot":
            values["slot"] = int(slot or 0)
        elif act == "move":
            values.update(x=float(position["x"]), z=float(position["z"]))
        return entry["bot"].step(act, **values)

    @staticmethod
    def _simulated(entry: dict[str, Any], act: str, message: str, slot: int | None, position: dict[str, float],
                   reply: str, gui: dict[str, Any] | None) -> dict[str, Any]:
        state: bot_engine.BotSessionState = entry["simulated"]
        hidden = (entry["password"],) if entry["password"] else ()
        passed, detail = True, "Drew the current state"
        if act in ("command", "chat"):
            detail = f"Would send {bot_engine.redact_bot_text(message, hidden)}"
            state.chat.append(f"[{WORD}] {bot_engine.redact_bot_text(message, hidden)}")
        elif act == "move":
            state.position.update({axis: float(position[axis]) for axis in ("x", "y", "z") if axis in position})
            detail = f"Position set to {state.position['x']}, {state.position['y']}, {state.position['z']}"
        elif act in ("click_slot", "close_gui"):
            passed = state.open_gui is not None
            detail = "No window is open" if not passed else f"Would click slot {slot}" if act == "click_slot" else "Closed the window"
            if act == "close_gui":
                state.open_gui = None
        if reply:
            state.chat.append(f"[{WORD}] {bot_engine.redact_bot_text(reply, hidden)}")
        if isinstance(gui, dict):
            state.open_gui = dict(gui)
        return {"passed": passed, "detail": f"{WORD}: {detail}"}

    def export_timelapse(self, session_id: str, output_dir: Path, *, fps: int = 2) -> dict[str, Any]:
        """Write the session's state pictures and join them to a video when ffmpeg is installed."""
        entry = self._entry(session_id)
        output_dir.mkdir(parents=True, exist_ok=True)
        paths: list[Path] = []
        for number, png in enumerate(entry["frames"]):
            paths.append(output_dir / f"{session_id}-frame-{number:03d}.png")
            paths[-1].write_bytes(png)
        video = visual_capture.assemble_timelapse_video(paths, output_dir / f"{session_id}-timelapse.mp4", fps=fps)
        return {"session_id": session_id, **self._marks(entry), "frame_count": len(paths), "frames_dir": str(output_dir),
                "video": video, "latest_png_base64": visual_capture.encode_png_base64(entry["frames"][-1])}

    def stop_session(self, session_id: str) -> dict[str, Any]:
        entry = self._drop(session_id)
        if entry is None:
            raise ValueError(f"No open session {session_id!r}.")
        return {"stopped": True, "session_id": session_id, **self._marks(entry), "active_sessions": len(self._sessions),
                "bot_memory_mb": self.total_ram_mb()}

    def pool_status(self) -> dict[str, Any]:
        ended = self.reap_idle()
        return {
            "active_sessions": len(self._sessions),
            "max_sessions": self.max_sessions,
            "bot_memory_mb": self.total_ram_mb(),
            "ended_sessions": ended,
            "sessions": [
                {"session_id": sid, "simulated": entry["bot"] is None, "username": entry["username"], "server": entry["server"],
                 "frame_count": len(entry["frames"]), "idle_seconds": round(time.monotonic() - entry["last_active"])}
                for sid, entry in sorted(self._sessions.items())
            ],
        }
