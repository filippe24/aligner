# tracks/video_data.py
from typing import Any, Optional

import cv2
import numpy as np

from aligner.tracks.data import TrackData
from aligner.tracks.type import TrackType


class VideoData(TrackData):
    def __init__(self, timebase, path):
        self.path = path
        self.cap = cv2.VideoCapture(path)
        self.sample_rate = self.cap.get(cv2.CAP_PROP_FPS)
        self.cached_data: Optional[np.ndarray] = None

        super().__init__(timebase, TrackType.VIDEO)

    def extract_duration(self) -> float:
        cap = cv2.VideoCapture(self.path)
        fps = cap.get(cv2.CAP_PROP_FPS)
        frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
        cap.release()
        return frames / fps if fps > 0 else 0.0

    def get_sample_rate(self) -> float:
        return self.sample_rate

    # def render_at_time(self, time_sec: float) -> Any:
    #     frame_idx = int(time_sec * self.sample_rate)
    #     self.cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
    #     ret, frame = self.cap.read()
    #     if not ret:
    #         return
    #     h, w = frame.shape[:2]
    #     # half resolution to save some resources (hopefully).
    #     frame = cv2.resize(frame, (w // 2, h // 2), interpolation=cv2.INTER_AREA)
    #     return frame

    def render_at_time(self, time_sec: float) -> Any:
        target_idx = int(time_sec * self.sample_rate)

        if not hasattr(self, "current_frame_idx"):
            self.current_frame_idx = -1

        if target_idx == self.current_frame_idx + 1:
            # sequential
            ret, frame = self.cap.read()
            if ret:
                self.current_frame_idx += 1
                h, w = frame.shape[:2]
                frame = cv2.resize(
                    frame, (w // 2, h // 2), interpolation=cv2.INTER_AREA
                )
                return frame
        else:
            # seek
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, target_idx)
            ret, frame = self.cap.read()
            if ret:
                self.current_frame_idx = target_idx
                h, w = frame.shape[:2]
                frame = cv2.resize(
                    frame, (w // 2, h // 2), interpolation=cv2.INTER_AREA
                )
                return frame

    def sample_at_time(self, time_sec: float) -> Any:
        frame_idx = int(time_sec * self.sample_rate)
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
        ret, frame = self.cap.read()
        return frame if ret else None

    def precompute_intensity_curve(
        self, progress_callback=None, start_time=None, end_time=None
    ):
        # if audio track exists → use audio intensity
        for d in self.timebase.derived_tracks:
            if d.type == TrackType.AUDIO:
                return d.precompute_intensity_curve(
                    progress_callback, start_time, end_time
                )

        # else compute motion intensity
        cap = cv2.VideoCapture(self.path)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        if total_frames <= 1:
            self.intensity_curve = np.zeros(1, dtype=np.float32)
            cap.release()
            return self.intensity_curve

        # convert seconds → frame indices
        start_idx = int(start_time * self.sample_rate) if start_time is not None else 0
        end_idx = (
            int(end_time * self.sample_rate)
            if end_time is not None
            else total_frames - 1
        )

        # clamp safely
        start_idx = max(0, min(start_idx, total_frames - 2))
        end_idx = max(start_idx + 1, min(end_idx, total_frames - 1))

        # ensure full-length curve
        self.intensity_curve = self.ensure_intensity_capacity(total_frames)

        self.intensity_curve[:start_idx] = 0.5
        self.intensity_curve[end_idx + 1 :] = 0.5

        # read first frame
        cap.set(cv2.CAP_PROP_POS_FRAMES, start_idx)
        ret, prev = cap.read()
        if not ret:
            cap.release()
            return self.intensity_curve

        prev_gray = cv2.cvtColor(prev, cv2.COLOR_BGR2GRAY)

        # compute velocity.
        for i, frame_idx in enumerate(range(start_idx + 1, end_idx + 1)):
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            ret, frame = cap.read()
            if not ret:
                continue

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            diff = cv2.absdiff(gray, prev_gray)
            motion = float(diff.mean())

            self.intensity_curve[frame_idx] = motion
            prev_gray = gray

            if progress_callback:
                try:
                    progress_callback(i + 1, end_idx - start_idx)
                except StopIteration:
                    break

        cap.release()

        self.normalize_intensity()
        return self.intensity_curve

    def intensity_at_time(self, time_sec: float) -> float:
        frame = self.render_at_time(time_sec)
        if frame is None:
            print("intensity extraction at time {frame_idx} failed")
            return 0.0
        return float(frame.mean())

    def next_frame(self) -> Optional[np.ndarray]:
        """read next frame sequentially."""
        ret, frame = self.cap.read()
        if not ret:
            return None
        self.current_frame += 1
        return frame
