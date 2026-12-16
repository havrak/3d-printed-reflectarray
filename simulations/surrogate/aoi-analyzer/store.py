"""
Append-only record of every solve, so a sweep can be resumed.

One JSON object per line. The file is the record of truth; a rerun reads it
first and only solves the points it has never seen. Nothing here knows about
CST, and nothing in the solver knows about the file format.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import config


# --------------------------------------------------------------------------- #
# Keys
# --------------------------------------------------------------------------- #

def point_key(a_mm: float, ratio: float, h_pillar_mm: float,
              phi_deg: float, theta_deg: float) -> tuple:
    """
    Hashable identity of one sweep point.

    Rounded, because a value that has been through CST and back is not bitwise
    equal to the one that was written. Without the rounding a resumed sweep
    would re-solve everything.
    """
    return tuple(
        round(float(v), config.ROUND_DECIMALS)
        for v in (a_mm, ratio, h_pillar_mm, phi_deg, theta_deg)
    )


# --------------------------------------------------------------------------- #
# Records
# --------------------------------------------------------------------------- #

@dataclass
class RunRecord:
    """One solved point: where it was solved, and what came out."""

    a_mm: float
    ratio: float
    h_pillar_mm: float
    phi_deg: float
    theta_deg: float
    d_mm: float

    phi_major_deg: float
    phi_minor_deg: float
    delta_phi_deg: float
    mag_major: float
    mag_minor: float
    axial_ratio: float

    residual_linear: float
    residual_relative: float
    recovered_angle_deg: float
    angle_offset_deg: float

    role: str = "sweep"                 # "sweep" | "cache" | "baseline"
    solved_at: str = ""
    wall_time_s: float = float("nan")
    mesh_steps_per_wave: float = float("nan")
    problems: list[str] = field(default_factory=list)

    @property
    def key(self) -> tuple:
        return point_key(self.a_mm, self.ratio, self.h_pillar_mm,
                         self.phi_deg, self.theta_deg)

    def to_json(self) -> str:
        return json.dumps(asdict(self), sort_keys=True)


# --------------------------------------------------------------------------- #
# The store
# --------------------------------------------------------------------------- #

class RunStore:
    """A JSONL file of ``RunRecord``s, indexed by point key."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._index: dict[tuple, RunRecord] = {}
        self._load()

    def _load(self) -> None:
        if not self.path.is_file():
            return

        with self.path.open("r", encoding="utf-8") as handle:
            for lineno, line in enumerate(handle, start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    payload = json.loads(line)
                except json.JSONDecodeError:
                    # A truncated last line is what a killed run leaves behind.
                    # Skipping it is right; failing to open the store because of
                    # it would lose every point solved before the crash.
                    print(f"  warning: {self.path.name}:{lineno} is not valid JSON, skipped")
                    continue
                record = RunRecord(**payload)
                # Later lines win: a re-solved point supersedes the earlier one.
                self._index[record.key] = record

    def get(self, key: tuple) -> RunRecord | None:
        return self._index.get(key)

    def append(self, record: RunRecord) -> None:
        if not record.solved_at:
            record.solved_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(record.to_json() + "\n")
        self._index[record.key] = record

    def records(self) -> list[RunRecord]:
        """Every stored point, in the order it was solved."""
        return list(self._index.values())

    def __len__(self) -> int:
        return len(self._index)


def open_store(out_dir: Path | str) -> RunStore:
    """
    Open the store in one configuration's output directory.

    No default: the directory is ``config.geometry_out_dir(a, ratio, h)``, and
    this module has no way of knowing which cell that is.
    """
    return RunStore(Path(out_dir) / config.STORE_FILENAME)
