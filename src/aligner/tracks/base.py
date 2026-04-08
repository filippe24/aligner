from __future__ import annotations
from typing import Any 
from enum import Enum
from abc import ABC, abstractmethod

class TrackType(Enum):
    VIDEO = ("video", [".mp4", ".avi", ".mov"])
    AUDIO = ("audio", [".wav", ".mp3", ".flac"])
    MOCAP = ("mocap", [".c3d"])

    def __init__(self, label: str, extensions: list[str]):
        self.label = label
        self.extensions = extensions

    @classmethod
    def from_path(cls, path: str):
        low = path.lower()
        for t in cls:
            if any(low.endswith(ext) for ext in t.extensions):
                return t
        return None



# class TrackData: # this has to be an abstract class, like it was track before! since each trakType, could have a different way to store data.
#     # would be useful also to have a data type? certain data, like video, are already managed as format with specific libraries,
#     # but they are technically time series of samples, with different frequency, how to manage properly and abstractly this?
#     '''
#     the data holder for a track, it has a parent trackTimeBase
#     '''
#     type: TrackType  # VIDEO, AUDIO, SUBTITLE, WAVEFORM, MOCAP
#     somethingforFrequency
#     cached_data: Any  # frames, samples, intensity array, etc.

#     def render_at_time(self, t): ...
#     def intensity_at_time(self, t): ...


# class TrackTimeBase:
#     entry_id: str # from hash
#     source_path: str # source path should be here, because this would technically be the direct link to the Entry class from UI (maybe we can use Entry reference directly here, or just refer to it through the entry id)
#     duration: float
#     offset: float
#     start: float
#     end: float
#     derived_tracks: list[TrackData]



# this might be removed or moved to the timeline_widget (eventually the timeline) 
class TrackSelection(Enum):
    NONE = "none"
    LEFT = "left"
    RIGHT = "right"

class Track(ABC):
    '''
    abstract track class. holding information, of the recorded sequence of sampled data.
    it holds the original data at the original sampling rate,
    and provide function to extract values (interpolation) at any time.
    '''
    def __init__(self, path: str, track_type: TrackType, duration: float, fps:float = 30) -> None:
        self.path: str = path
        self.type: TrackType = track_type
        self.duration: float = duration # this might be function instead of values.
        # self.duration_frames = int(duration * fps) # this might be a function instead of value.
        self.fps = fps
        self.selection: TrackSelection = TrackSelection.NONE
        # we need a way to store frames that would be unique to any type.
        # we might have an assisting function with unique timing (pandas?)
        # I would like to add also a error estimation for time (clock misalignment estimation), and be able to have an estimate of error per delta time (between frames)

        # move all those out.
        # self.height = 60  # this should be part of timeline_widget probably, since it is related to the visualization.
        # self.offset: float = 0.0 # will be managed by the timeline, holding a dictionary {track, offset}
        # self.bound_to: Optional[Track] = None # also this should be managed by the timeline, in a similar way
        # self.zoom_multiplier: float = 1.0


    # render at time -> it should be given a canvas where to draw
    # or return a frame in pixels.
    @abstractmethod
    def render_at_time(self, time_sec: float) -> None:
        """
        render or update visualization at the given aligned time.
        must be implemented by subclasses.
        """
        pass

    # data extraction
    @abstractmethod
    def sample_at_time(self, time_sec: float) -> Any:
        """
        render or update visualization at the given aligned time.
        must be implemented by subclasses.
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

