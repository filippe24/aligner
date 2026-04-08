from __future__ import annotations
from enum import Enum

class TrackType(Enum):
    VIDEO    = ("video", [".mp4", ".avi", ".mov"])
    AUDIO    = ("audio", [".wav", ".mp3", ".flac"])
    MOCAP    = ("mocap", [".c3d"])
    SUBTITLE = ("subtitle", [".srt", ".vtt", ".ass", ".sub"])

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
