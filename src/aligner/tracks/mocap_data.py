# tracks/mocap_data.py
from __future__ import annotations

from typing import Any, Dict, Optional

import ezc3d
import numpy as np
import pandas as pd

from aligner.tracks.data import TrackData
from aligner.tracks.timebase import TrackTimeBase
from aligner.tracks.type import TrackType


class MocapData(TrackData):
    """
    mocap representation using C3D files.
    provides marker positions per frame and optional intensity curve.
    """

    def __init__(self, timebase: TrackTimeBase, path: str):
        self.path = path
        self.data: Optional[pd.DataFrame] = None
        self.num_frames = 0
        self.num_markers = 0
        self.sample_rate = 0.0

        self._load_c3d(path)
        super().__init__(timebase, TrackType.MOCAP)

    def extract_duration(self) -> float:
        if self.sample_rate <= 0:
            return 0.0
        return self.num_frames / self.sample_rate

    def get_sample_rate(self) -> float:
        return self.sample_rate

    def render_at_time(self, time_sec: float) -> Dict[str, float]:
        """return marker positions at time t (scaled to meters)."""
        if self.data is None:
            return {}

        frame_idx = int(time_sec * self.sample_rate)
        frame_idx = min(frame_idx, self.num_frames - 1)

        if frame_idx < 0:
            return []

        row = self.data.iloc[frame_idx]

        values: Dict[str, float] = {}

        for m in range(self.num_markers):
            # read raw values
            x = row.get(f"X{m}", np.nan)
            y = row.get(f"Y{m}", np.nan)
            z = row.get(f"Z{m}", np.nan)

            # fallback if missing
            if np.isnan(x) or np.isnan(y) or np.isnan(z):
                if frame_idx > 0:
                    prev = self.data.iloc[frame_idx - 1]
                    x = prev.get(f"X{m}", 0.0)
                    y = prev.get(f"Y{m}", 0.0)
                    z = prev.get(f"Z{m}", 0.0)
                else:
                    x = y = z = 0.0

            # convert mm → meters
            values[f"X{m}"] = float(x) / 1000.0
            values[f"Y{m}"] = float(y) / 1000.0
            values[f"Z{m}"] = float(z) / 1000.0

        return values

        row = self.data.iloc[frame_idx].dropna()
        values = row.to_dict()

        # convert mm → meters
        for k in values.keys():
            if k.startswith(("X", "Y", "Z")):
                values[k] = float(values[k]) / 1000.0

        return values

    def sample_at_time(self, time_sec: float) -> Dict[str, float]:
        """like render"""
        return self.render_at_time(time_sec)

    def intensity_at_time(self, time_sec: float) -> float:
        """Compute simple motion energy = L2 norm of all marker positions."""
        frame = self.render_at_time(time_sec)
        if not frame:
            return 0.0

        coords = [v for k, v in frame.items() if k.startswith(("X", "Y", "Z"))]
        arr = np.array(coords, dtype=np.float32)
        return float(np.linalg.norm(arr))

    def precompute_intensity_curve(
        self,
        progress_callback=None,
        start_time=None,
        end_time=None,
    ):
        if self.intensity_curve is not None:
            return self.intensity_curve

        total_frames = len(self.data)
        if total_frames == 0:
            self.intensity_curve = np.zeros(1, dtype=np.float32)
            return self.intensity_curve

        start_idx = int(start_time * self.sample_rate) if start_time is not None else 0
        end_idx = (
            int(end_time * self.sample_rate) if end_time is not None else total_frames
        )

        start_idx = max(0, min(start_idx, total_frames))
        end_idx = max(start_idx + 1, min(end_idx, total_frames))

        n = end_idx - start_idx
        self.intensity_curve = self.ensure_intensity_capacity(total_frames)

        self.intensity_curve[:start_idx] = 0.5
        self.intensity_curve[end_idx + 1 :] = 0.5

        for i, frame_idx in enumerate(range(start_idx, end_idx)):
            if frame_idx == 0:
                self.intensity_curve[frame_idx] = 0.0
            else:
                curr = self.data.iloc[frame_idx]
                prev = self.data.iloc[frame_idx - 1]
                vel = np.linalg.norm((curr - prev).values)
                self.intensity_curve[frame_idx] = vel

            if progress_callback:
                try:
                    progress_callback(i + 1, n)
                except StopIteration:
                    break

        self.normalize_intensity()
        return self.intensity_curve

    def _load_c3d(self, path: str) -> None:
        c3d = ezc3d.c3d(path)

        pts = c3d["data"]["points"][:3]  # shape: (3, markers, frames)
        n_markers = pts.shape[1]
        n_frames = pts.shape[2]

        data: Dict[str, Any] = {}
        for m in range(n_markers):
            data[f"X{m}"] = pts[0, m, :]
            data[f"Y{m}"] = pts[1, m, :]
            data[f"Z{m}"] = pts[2, m, :]

        df = pd.DataFrame(data)
        df["Frame"] = np.arange(n_frames)

        self.data = df
        self.num_frames = n_frames
        self.num_markers = n_markers

        self.sample_rate = float(c3d["parameters"]["POINT"]["RATE"]["value"][0])
        self.duration = n_frames / self.sample_rate if self.sample_rate > 0 else 0.0
