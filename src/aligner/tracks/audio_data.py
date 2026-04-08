# tracks/audio_data.py
from typing import Any

import librosa
import numpy as np

from aligner.tracks.data import TrackData
from aligner.tracks.timebase import TrackTimeBase
from aligner.tracks.type import TrackType


class AudioData(TrackData):
    def __init__(self, timebase: TrackTimeBase, path: str):
        self.path = path
        self.cached_data, self.sample_rate = librosa.load(path, mono=True)
        super().__init__(timebase, TrackType.AUDIO)

    def extract_duration(self) -> float:
        if self.sample_rate <= 0:
            return 0.0
        return len(self.cached_data) / self.sample_rate

    def get_sample_rate(self) -> float:
        return self.sample_rate

    def render_at_time(self, time_sec: float) -> Any:
        # return a small window around t
        idx = int(time_sec * self.sample_rate)
        return self.cached_data[idx : idx + 2048]

    def sample_at_time(self, time_sec: float) -> float:
        idx = int(time_sec * self.sample_rate)
        return self.cached_data[idx] if idx < len(self.cached_data) else 0.0

    def intensity_at_time(self, time_sec: float) -> float:
        idx = int(time_sec * self.sample_rate)
        return abs(self.cached_data[idx]) if idx < len(self.cached_data) else 0.0

    def precompute_intensity_curve(
        self,
        progress_callback=None,
        start_time=None,
        end_time=None,
    ):
        if self.intensity_curve is None:
            self.intensity_curve = np.zeros(len(self.cached_data), dtype=np.float32)

        start_idx = int(start_time * self.sample_rate) if start_time else 0
        end_idx = (
            int(end_time * self.sample_rate) if end_time else len(self.cached_data)
        )

        for i in range(start_idx, end_idx):
            self.intensity_curve[i] = abs(self.cached_data[i])
            if progress_callback:
                progress_callback(i - start_idx + 1, end_idx - start_idx)

        # normalize 0–1
        m = self.intensity_curve.max()
        if m > 0:
            self.intensity_curve /= m

        self.intensity_curve[:start_idx] = 0.5
        self.intensity_curve[end_idx + 1 :] = 0.5

        return self.intensity_curve
        # # full length in *audio samples*
        # total_n: int = len(self.cached_data)
        # if total_n == 0:
        #     self.intensity_curve = np.zeros(1, dtype=np.float32)
        #     return self.intensity_curve

        # # time → sample indices
        # start_idx: int = int(start_time * self.sample_rate) if start_time is not None else 0
        # end_idx: int = int(end_time * self.sample_rate) if end_time is not None else total_n
        # start_idx = max(0, min(start_idx, total_n))
        # end_idx = max(start_idx, min(end_idx, total_n))

        # # keep existing curve, extend if needed
        # curve = self.ensure_intensity_capacity(total_n)

        # n_segment: int = end_idx - start_idx
        # if n_segment <= 0:
        #     self.normalize_intensity()
        #     return curve

        # for i in range(n_segment):
        #     src_idx = start_idx + i
        #     curve[src_idx] = abs(self.cached_data[src_idx])

        #     if progress_callback:
        #         progress_callback(i + 1, n_segment)
        #         QApplication.processEvents()

        # # normalize whole curve to [0, 1]
        # self.normalize_intensity()
        # return curve
