# timeline.py
from __future__ import annotations

from typing import Callable, List, Optional

from aligner.tracks.base import Track
from aligner.tracks.timebase import TrackTimeBase


class Timeline:
    """
    core timeline model: owns playhead position, fps, playback direction,
    list of timebase (source of tracks) and assigned timebases left and right.
    """

    def __init__(self, fps: float = 30.0) -> None:
        # preview player.
        self.visualization_fps: float = fps
        self.timebases: List[TrackTimeBase] = []
        # selected refers to the interface selection.
        self.selected_timebase: Optional[TrackTimeBase] = (
            None  # maybe is better to use int.
        )
        # assigned are the currently assigned left and right.
        self.left: Optional[TrackTimeBase] = None
        self.right: Optional[TrackTimeBase] = None

        # play-head (the current point in the timeline).
        self.playhead: float = 0.0
        self.playing: bool = False
        self.direction_forward: bool = True

        # global time range
        self.min_time: float = 0.0
        self.max_time: float = 0.0

        # the start and ending bound for all the tracks.
        self.start_frame: int = 0
        self.end_frame: int = 100

        # ui callbacks.
        self.on_playhead_changed: Optional[Callable[[int], None]] = None
        self.on_tracks_changed: Optional[Callable[[], None]] = None
        self.on_selected_track_changed: Optional[Callable[[Track], None]] = (
            None  # updated on timelineview.
        )
        self.on_bounds_changed: Optional[Callable[[], None]] = None

    # **************************************************
    # ****************** time-base list   **************
    # **************************************************
    def add_timebase(self, new_timebase: TrackTimeBase) -> None:
        if new_timebase not in self.timebases:
            self.timebases.append(new_timebase)
        self.max_time = max(self.max_time, new_timebase.duration)
        if self.on_tracks_changed:
            self.on_tracks_changed()

    def remove_timebase(self, new_timebase: TrackTimeBase) -> None:
        if new_timebase in self.timebases:
            self.timebases.remove(new_timebase)

        if self.left is new_timebase:
            self.left = None
        if self.right is new_timebase:
            self.right = None
        if self.selected_timebase is new_timebase:
            self.selected_timebase = None
        self.max_time = max((t.duration for t in self.timebases), default=0.0)
        if self.on_tracks_changed:
            self.on_tracks_changed()
        self._emit_playhead()

    def remove_all_timebases(self) -> None:
        self.timebases.clear()
        self.selected_timebase = None
        self.playhead = 0.0
        self.max_time = 0.0
        self.left = None
        self.right = None
        if self.on_tracks_changed:
            self.on_tracks_changed()
        self._emit_playhead()

    # **************************************************
    # ************* time-base ui selection  ************
    # **************************************************
    def set_selected_timebase(self, timebase: TrackTimeBase | None):
        self.selected_timebase = timebase
        if self.on_selected_track_changed:
            self.on_selected_track_changed(timebase)

    def get_selected_timebase(self) -> Optional[TrackTimeBase]:
        return self.selected_timebase

    # **************************************************
    # *** time-base assignment  ************************
    # **************************************************
    def assign_left(self, timebase: TrackTimeBase | None):
        # remove if already assigned.
        if self.left is timebase:
            self.left = None
        else:
            # else create new time-based
            self.left = timebase
            if timebase and timebase not in self.timebases:
                self.add_timebase(timebase)
        if self.on_tracks_changed:
            self.on_tracks_changed()

    def assign_right(self, timebase: TrackTimeBase | None):
        # remove if already assigned.
        if self.right is timebase:
            self.right = None
        # else create new time-based
        else:
            self.right = timebase
            if timebase and timebase not in self.timebases:
                self.add_timebase(timebase)
        if self.on_tracks_changed:
            self.on_tracks_changed()

    def clear_assignment(self):
        self.left = None
        self.right = None
        if self.on_tracks_changed:
            self.on_tracks_changed()

    # **************************************************
    # ************************** player   **************
    # **************************************************
    def step(self, dt: float) -> None:
        if not self.direction_forward:
            dt = -dt
        self.playhead = max(self.min_time, min(self.playhead + dt, self.max_time))
        self._emit_playhead()

    def step_frame(self, frames: int) -> None:
        self.step(frames / self.visualization_fps)

    def jump_to(self, time_sec: float) -> None:
        self.playhead = max(self.min_time, min(time_sec, self.max_time))
        self._emit_playhead()

    def play_forward(self) -> None:
        self.direction_forward = True
        self.playing = True

    def play_backward(self) -> None:
        self.direction_forward = False
        self.playing = True

    def stop(self) -> None:
        self.playing = False

    def get_playhead_frame(self) -> int:
        return int(round(self.playhead * self.visualization_fps))

    def _emit_playhead(self) -> None:
        if self.on_playhead_changed:
            self.on_playhead_changed(self.get_playhead_frame())

    # **************************************************
    # ************ start and end frame  ****************
    # **************************************************
    def set_start_frame(self, frame):
        self.start_frame = frame
        if self.on_bounds_changed:
            self.on_bounds_changed()

    def set_end_frame(self, frame):
        self.end_frame = frame
        if self.on_bounds_changed:
            self.on_bounds_changed()

    # **************************************************
    # ********************* alignment  ****************
    # **************************************************
    def shift_timebase(self, tb: TrackTimeBase, dt: float) -> None:
        """shift a timebase by dt seconds."""
        tb.offset += dt
        if self.on_tracks_changed:
            self.on_tracks_changed()

    def shift_timebase_frames(self, tb: TrackTimeBase, frames: int) -> None:
        dt = frames / self.visualization_fps
        self.shift_timebase(tb, dt)
