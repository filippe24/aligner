import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from aligner.tracks.type import TrackType


@dataclass
class Entry:
    id: str
    path: Path
    is_folder: bool
    track_type: Optional[TrackType]  # None = unsupported or folder.
    visible: bool = True

    @property
    def supported(self) -> bool:
        return self.track_type is not None

    @property
    def key(self) -> str:
        return self.id

    @classmethod
    def from_path(cls, p: str) -> "Entry":
        path = Path(p).resolve()
        is_folder = path.is_dir()
        t = None if is_folder else TrackType.from_path(str(path))
        # stable ID derived from absolute path.
        entry_id = hashlib.sha1(str(path).encode()).hexdigest()[:12]
        return cls(id=entry_id, path=path, is_folder=is_folder, track_type=t)
