# tracks/data.py
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, Callable, Optional

import numpy as np

if TYPE_CHECKING:
    from aligner.tracks.timebase import TrackTimeBase
    from aligner.tracks.type import TrackType

ProgressCallback = Optional[Callable[[int, int], None]]


class TrackData(ABC):
    """
    abstract data representation for a track.
    each subclass implements how to fetch/render data.
    """

    def __init__(self, timebase: TrackTimeBase, type: TrackType):
        self.timebase: TrackTimeBase = timebase
        self.type: TrackType = type
        self.intensity_curve: Optional[np.ndarray] = None

    def ensure_intensity_capacity(self, length: int) -> np.ndarray:
        """
        Ensure intensity_curve exists and has at least `length` samples.
        If it already exists, keep existing values and extend with zeros.
        """
        if self.intensity_curve is None:
            self.intensity_curve = np.zeros(length, dtype=np.float32)
        elif len(self.intensity_curve) < length:
            new_curve = np.zeros(length, dtype=np.float32)
            new_curve[: len(self.intensity_curve)] = self.intensity_curve
            self.intensity_curve = new_curve
        return self.intensity_curve

    def normalize_intensity(self) -> None:
        """
        Normalize intensity_curve to [0, 1] if it exists and has non‑zero max.
        """
        if self.intensity_curve is None:
            return
        max_val = float(self.intensity_curve.max())
        if max_val > 0:
            self.intensity_curve /= max_val

    @abstractmethod
    def extract_duration(self) -> float:
        """
        Return the duration (in seconds) of this media.
        Must be implemented by subclasses.
        """
        pass

    @abstractmethod
    def get_sample_rate(self) -> float:
        """
        Return the sample rate (frame rate).
        """
        pass

    @abstractmethod
    def render_at_time(self, time_sec: float) -> Any:
        """
        render or update visualization at the given aligned time.
        must be implemented by subclasses.
        """
        pass

    # data extraction
    @abstractmethod
    def sample_at_time(self, time_sec: float) -> Any:
        """
        get that data sample at specific time.
        """
        pass

    @abstractmethod
    def precompute_intensity_curve(
        self,
        progress_callback: ProgressCallback = None,
        start_time: float | None = None,
        end_time: float | None = None,
    ) -> np.ndarray:
        """
        populate the intensity_curve vector from before
        """
        pass

    # intensity at time.
    @abstractmethod
    def intensity_at_time(self, time_sec: float) -> float:
        """
        return an intensity value for time,
        this intensity is just useful to visualize
        signal-like wave.
        any internal computation (like velocity or acceleration)
        """
        pass
