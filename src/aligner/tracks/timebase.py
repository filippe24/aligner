# tracks/timebase.py
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from aligner.tracks.data import TrackData
    from aligner.tracks.type import TrackType
    # from tracks.video_data import VideoData
    # from tracks.audio_data import AudioData
    # from tracks.mocap_data import MocapData


@dataclass
class TrackTimeBase:
    """
    represents the alignment state for one entry.
    this is the time base for each track.
    """

    entry_id: str
    source_path: str
    track_type: TrackType
    duration: float = 0.0
    offset: float = 0.0
    start: float = 0.0
    end: float = 0.0
    derived_tracks: list[TrackData] = field(default_factory=list)
    current_derived_track: int = 0

    def add_derived(self, data: TrackData):
        """the only way to add a trackData to the trackTimeBase,
        the first one is the default one"""
        self.derived_tracks.append(data)
        self.duration = data.extract_duration()
        self.end = data.extract_duration()

    def get_default_representation(self) -> TrackData:
        """
        return the primary representation, meaning the one related with the data format.
        """
        if not self.derived_tracks:
            raise RuntimeError("No derived tracks available")
        return self.derived_tracks[0]

    def get_current_derived_track(self) -> Optional[TrackData]:
        if self.current_derived_track < len(self.derived_tracks):
            return self.derived_tracks[self.current_derived_track]
        elif len(self.derived_tracks) > 0:
            return self.derived_tracks[0]
        else:
            return None

    # def _extract_duration(self):
    #     if self.track_type == TrackType.VIDEO:
    #         return VideoData.extract_duration(self.source_path)
    #     if self.track_type == TrackType.AUDIO:
    #         return AudioData.extract_duration(self.source_path)
    #     if self.track_type == TrackType.MOCAP:
    #         return MocapData.extract_duration(self.source_path)
    #     return 0.0
