"""File-backed kill-switch latch: survives restarts and works even if DB/Redis are down."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class KillSwitch:
    def __init__(self, data_dir: Path) -> None:
        data_dir.mkdir(parents=True, exist_ok=True)
        self.path = data_dir / "KILL_SWITCH"

    @property
    def engaged(self) -> bool:
        return self.path.exists()

    def engage(self, by: str, reason: str) -> None:
        self.path.write_text(json.dumps({"by": by, "reason": reason, "at": datetime.now(UTC).isoformat()}))

    def release(self) -> None:
        self.path.unlink(missing_ok=True)

    def info(self) -> dict[str, Any] | None:
        if not self.engaged:
            return None
        try:
            data: dict[str, Any] = json.loads(self.path.read_text())
            return data
        except (OSError, ValueError):
            return {"by": "unknown"}
