"""
Append-only record of every CST solve the refinement performed.

Why a store at all
------------------
A refinement of a few dozen elements at roughly twenty solves each is a
multi-hour run on a machine that also has to do other things. Two properties
follow from that:

*   **Nothing may be lost.** Every solve is appended and flushed immediately, so
    a crash costs at most the solve in flight.
*   **Nothing may be repeated.** A geometry that has already been solved is
    looked up by key rather than re-solved. This matters most during
    development, when the search is re-run over the same seeds repeatedly, and
    it makes the run resumable by simply starting it again.

Format
------
One JSON object per line, ``refine_runs.jsonl``. JSONL rather than CSV because
the payload is nested (target, geometry, measurement, residual) and because a
partially written last line is recoverable: it is dropped on read with a
warning, whereas a truncated CSV row would poison a column-wise parse.

The file is the ground truth. ``report.py`` reads it and derives the CSV and the
JSON summary; nothing downstream writes back to it.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

import config
import objective


# --------------------------------------------------------------------------- #
# One solve
# --------------------------------------------------------------------------- #

@dataclass
class RunRecord:
    """
    One CST solve of one geometry, in the context of one target.

    ``target_label`` is stored on the record even though a run is uniquely
    identified by its geometry, because the same geometry can legitimately be
    solved for two different targets and the report needs to attribute it.

    ``stage`` and ``role`` are bookkeeping for the trajectory: which refinement
    stage produced the point and whether it was the seed, a gradient probe, a
    Newton step or a verification re-solve. Without them the report can only
    show a cloud of points, not the path through it.
    """

    target_label: str
    geometry: objective.Geometry
    measurement: objective.Measurement
    residual: objective.Residual

    stage: int = 0
    role: str = "seed"                 # seed | probe | step | verify | cache
    run_id: str = ""
    solved_at: str = ""                # ISO 8601, filled by the caller
    wall_time_s: float = float("nan")
    mesh_steps_per_wave: float = float("nan")

    @property
    def key(self) -> str:
        return self.geometry.key

    def to_dict(self) -> dict:
        return {
            "target_label": self.target_label,
            "geometry": self.geometry.to_dict(),
            "measurement": self.measurement.to_dict(),
            "residual": self.residual.to_dict(),
            "stage": self.stage,
            "role": self.role,
            "run_id": self.run_id,
            "solved_at": self.solved_at,
            "wall_time_s": self.wall_time_s,
            "mesh_steps_per_wave": self.mesh_steps_per_wave,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "RunRecord":
        return cls(
            target_label=str(d["target_label"]),
            geometry=objective.Geometry.from_dict(d["geometry"]),
            measurement=objective.Measurement.from_dict(d["measurement"]),
            residual=objective.Residual(
                dphi_deg=float(d["residual"]["dphi_deg"]),
                phi_deg=float(d["residual"]["phi_deg"]),
            ),
            stage=int(d.get("stage", 0)),
            role=str(d.get("role", "")),
            run_id=str(d.get("run_id", "")),
            solved_at=str(d.get("solved_at", "")),
            wall_time_s=float(d.get("wall_time_s", float("nan"))),
            mesh_steps_per_wave=float(d.get("mesh_steps_per_wave", float("nan"))),
        )


# --------------------------------------------------------------------------- #
# The store
# --------------------------------------------------------------------------- #

@dataclass
class RunStore:
    """
    Append-only JSONL of solves, with an in-memory geometry index.

    The index maps ``geometry.key`` to the first record that solved it. Geometry
    is the key rather than target label because the solve does not depend on the
    target: if two elements want different phases and happen to need the same
    pillar, the second one reuses the first one's numbers and only the residual
    differs.

    Not thread-safe and not meant to be. CST solves are serialised by the
    solver's own licence queue, so concurrency here would only add failure
    modes.
    """

    path: Path
    _index: dict[str, RunRecord] = field(default_factory=dict, repr=False)
    _loaded: bool = field(default=False, repr=False)

    def __post_init__(self) -> None:
        self.path = Path(self.path)

    # -- reading ----------------------------------------------------------- #

    def load(self) -> "RunStore":
        """
        Populate the index from disk. Idempotent; safe to call more than once.

        A trailing partial line -- the signature of a process killed mid-write --
        is skipped with a warning instead of raising, because losing the last
        solve is exactly the case this file exists to survive.
        """
        if self._loaded:
            return self

        self._index.clear()
        if not self.path.exists():
            self._loaded = True
            return self

        n_bad = 0
        with self.path.open("r", encoding="utf-8") as fh:
            for lineno, line in enumerate(fh, start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    record = RunRecord.from_dict(json.loads(line))
                except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
                    n_bad += 1
                    if lineno == self._count_lines():
                        print(f"  store: dropping partial final line ({exc})")
                    else:
                        print(f"  store: skipping unreadable line {lineno} ({exc})")
                    continue
                self._index.setdefault(record.key, record)

        self._loaded = True
        if self._index:
            print(
                f"  store: {len(self._index)} solved geometries already on disk "
                f"({self.path.name})" + (f", {n_bad} bad line(s)" if n_bad else "")
            )
        return self

    def _count_lines(self) -> int:
        """Only used to tell a truncated tail from corruption in the middle."""
        with self.path.open("rb") as fh:
            return sum(1 for _ in fh)

    # -- lookup ------------------------------------------------------------ #

    def get(self, geometry: objective.Geometry) -> RunRecord | None:
        """The record for a geometry, or None. Loads lazily on first call."""
        if not self._loaded:
            self.load()
        return self._index.get(geometry.key)

    def __contains__(self, geometry: objective.Geometry) -> bool:
        return self.get(geometry) is not None

    def __len__(self) -> int:
        if not self._loaded:
            self.load()
        return len(self._index)

    def records(self) -> Iterator[RunRecord]:
        """Every solved geometry, in first-solved order."""
        if not self._loaded:
            self.load()
        yield from self._index.values()

    def records_for(self, target_label: str) -> list[RunRecord]:
        """Every solve attributed to one target, in the order they happened."""
        return [r for r in self.records() if r.target_label == target_label]

    # -- writing ----------------------------------------------------------- #

    def append(self, record: RunRecord) -> RunRecord:
        """
        Write one record and index it.

        Flush and fsync before returning. Without the fsync a kill during the
        next solve can still lose the previous line, which defeats the point.
        The cost is a few milliseconds against a solve measured in minutes.
        """
        self.path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(record.to_dict(), separators=(",", ":"))

        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
            fh.flush()
            os.fsync(fh.fileno())

        self._index.setdefault(record.key, record)
        return record

    def append_all(self, records: list[RunRecord]) -> None:
        for record in records:
            self.append(record)


def open_store(out_dir: Path | str = config.DEFAULT_OUT_DIR) -> RunStore:
    """Convenience constructor: the store at its default location under out_dir."""
    return RunStore(Path(out_dir) / config.STORE_FILENAME).load()
