# tracks/subtitle_data.py
from typing import List, Tuple

import numpy as np

from aligner.tracks.data import TrackData
from aligner.tracks.type import TrackType


class SubtitleData(TrackData):
    def __init__(self, timebase, segments):
        super().__init__(timebase, TrackType.SUBTITLE)
        self.cached_data: List[Tuple[float, float, str]] = (
            segments  # list of (start, end, text)
        )
        self.sample_rate: float = 1.0

    def extract_duration(self) -> float:
        if not self.cached_data:
            return 0.0
        return max(e for (_, e, _) in self.cached_data)

    def get_sample_rate(self) -> float:
        return self.sample_rate

    def render_at_time(self, time_sec: float) -> str:
        for s, e, text in self.cached_data:
            if s <= time_sec <= e:
                return text
        return ""

    def sample_at_time(self, time_sec: float) -> str:
        for s, e, text in self.cached_data:
            if s <= time_sec <= e:
                return text
        return ""

    def intensity_at_time(self, time_sec: float) -> float:
        return 1.0 if self.sample_at_time(time_sec) else 0.0

    def precompute_intensity_curve(
        self, progress_callback=None, start_time=None, end_time=None
    ):
        duration = self.timebase.duration
        fps = 30  # or timeline fps
        total_n = int(duration * fps)
        if total_n <= 0:
            self.intensity_curve = np.zeros(1, dtype=np.float32)
            return self.intensity_curve

        curve = self.ensure_intensity_capacity(total_n)

        # optional partial range
        s_time = start_time if start_time is not None else 0.0
        e_time = end_time if end_time is not None else duration

        for s, e, _ in self.cached_data:
            if e < s_time or s > e_time:
                continue
            i1 = int(max(s, s_time) * fps)
            i2 = int(min(e, e_time) * fps)
            i1 = max(0, min(i1, total_n))
            i2 = max(i1, min(i2, total_n))
            curve[i1:i2] = 1.0

        self.normalize_intensity()
        return curve
