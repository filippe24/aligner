# ui/app.py
import os
import time
from enum import Enum, auto
from pathlib import Path
from typing import Callable, Dict, Optional

import cv2
import numpy as np
import pyqtgraph as pg
import pyqtgraph.opengl as gl

# used to save application specifics.
import yaml
from faster_whisper import WhisperModel

# audio extraction
from moviepy import VideoFileClip
from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QColor, QIcon, QImage, QPixmap
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QSpinBox,
    QSplitter,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

# commands.
from aligner.commands.history import Command
from aligner.simple_timeline.simple_timeline_widget import SimpleTimelineWidget

# new track system
from aligner.simple_timeline.timeline import Timeline
from aligner.tracks.audio_data import AudioData
from aligner.tracks.data import ProgressCallback
from aligner.tracks.mocap_data import MocapData
from aligner.tracks.subtitle_data import SubtitleData

# from ui.timeline.timeline_utils import _factor_color_brightness
# subtitle utils and generation.
from aligner.tracks.subtitles_utils import load_srt, save_srt

# tracks
from aligner.tracks.timebase import TrackTimeBase
from aligner.tracks.type import TrackType
from aligner.tracks.video_data import VideoData
from aligner.ui.common.overlay import Overlay
from aligner.ui.filesystem.entry import Entry
from aligner.ui.style.theme import Theme, factor_color_brightness

# ui
from aligner.ui.viewer.viewer_panel import ViewerPanel

# BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = Path(__file__).parent
# BASE_DIR = Path.parent()
# class Panel(Protocol):
#     """
#     a structural typing protocol describing the interface of a viewer panel.
#     it describes what is the composition of each visualization panel,
#     if we want to add a visualization modality we should add it here

#     content of each panel:
#       - layout: QStackedLayout switching between video/audio/mocap views
#       - video_label: QLabel used to display video frames
#       - waveform: PlotWidget used to display audio waveforms
#       - mocap_view: GLViewWidget used to display mocap 3D data

#     This is NOT a QWidget subclass. It is only used for type checking so that
#     render_track() can accept any object that provides these attributes.
#     """
#     layout: QStackedLayout
#     video_label: QLabel
#     waveform: pg.PlotWidget
#     mocap_view: gl.GLViewWidget


CONFIG_DIRECTORY = os.path.join(os.getcwd(), "src", "configurations")
CONFIG_PATH = os.path.join(CONFIG_DIRECTORY, "settings.yaml")
DEFAULT_DIRECTORY = os.path.join(os.getcwd(), "data")


class FileFilterMode(Enum):
    """define the visualization filters for the file panel."""

    ALL = auto()
    SUPPORTED_WITH_FOLDERS = auto()
    SUPPORTED_ONLY = auto()


class PlayMode(Enum):
    """it guide the play mode to make the video and audio play smoothly."""

    TIMELINE = auto()  # timeline drives everything, no smooth audio
    SMOOTH_FORWARD = auto()  # forward play with native audio players


class AlignerApp(QWidget):
    def __init__(self) -> None:
        # ¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦
        # ¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦  data ¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦
        # ¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦
        super().__init__()
        self.setWindowTitle("aligner.")
        self.resize(1400, 900)

        # timeline.
        self.timeline: Timeline = Timeline(fps=30.0)
        self.timer: QTimer = QTimer()
        self.timer.timeout.connect(self.timer_tick)
        self.timer.start(int(1000 / self.timeline.visualization_fps))
        self.last_tick_time = time.monotonic()

        # playback mode and audio players.
        self.play_mode: PlayMode = PlayMode.TIMELINE

        self.left_player: QMediaPlayer = QMediaPlayer(self)
        self.right_player: QMediaPlayer = QMediaPlayer(self)
        # audio outputs
        self.left_output = QAudioOutput(self)
        self.right_output = QAudioOutput(self)

        self.left_player.setAudioOutput(self.left_output)
        self.right_player.setAudioOutput(self.right_output)

        # initial mute state
        self.left_muted: bool = False
        self.right_muted: bool = False
        self.left_output.setMuted(self.left_muted)
        self.right_output.setMuted(self.right_muted)

        # main entries and timeline elements.
        self.entries: Dict[str, Entry] = {}  # entry.id → Entry.
        self.timebases: Dict[str, TrackTimeBase] = {}  # entry.id -> TrackTimeBase.
        self.selected_entry_id: Optional[str] = None

        # filter files.
        self.filter_mode = FileFilterMode.ALL

        # loading overlay window.
        self.overlay = Overlay(self)
        self.overlay.raise_()
        self.cancel_intensity_computation = False

        # commands and history.
        self.history = []
        self.history_index = -1

        # style.
        self.theme = Theme()

        # logo
        icon_path = os.path.join(BASE_DIR, "images", "icon.png")
        long_icon_path = os.path.join(BASE_DIR, "images", "long-icon.png")
        mini_icon_path = os.path.join(BASE_DIR, "images", "mini-icon.png")
        folder = r"C:\Users\jovan\Documents\project\python\aligner\src\ui\images"

        # ¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦
        # ¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦  qt window elements  ¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦
        # ¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦
        # main window.
        root_layout: QVBoxLayout = QVBoxLayout(self)
        self.setWindowIcon(QIcon(mini_icon_path))

        # ├── main toolbar.
        toolbar: QToolBar = QToolBar()
        # logo = QLabel()
        # if not os.path.exists(icon_path):
        #     print("Error: Icon file not found at", icon_path)
        # else:
        #     pix = QPixmap(icon_path)
        #     if not pix.isNull():
        #         logo.setPixmap(pix.scaledToHeight(32, Qt.SmoothTransformation))
        # toolbar.addWidget(logo)
        toolbar.addAction(
            QAction("toggle file list.", self, triggered=self.toggle_file_list)
        )
        root_layout.addWidget(toolbar)

        # header = QLabel()
        # header.setPixmap(QPixmap(long_icon_path).scaledToHeight(10, Qt.SmoothTransformation))
        # header.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        # root_layout.insertWidget(0, header)

        # └── main vertical splitter.
        root_splitter = QSplitter(Qt.Vertical)
        root_splitter.setStretchFactor(0, 1)  # top area
        root_splitter.setStretchFactor(1, 1)  # bottom area
        root_layout.addWidget(root_splitter)

        #        ├── splitter -> to split the window horizontally for file management (left) and visualization (right).
        top_splitter: QSplitter = QSplitter(Qt.Horizontal)
        top_splitter.setStretchFactor(0, 0)
        top_splitter.setStretchFactor(1, 1)
        root_splitter.addWidget(top_splitter)

        #        │      ├── file panel (can be hidden or toggled) with buttons
        self.file_panel: QFrame = QFrame()
        file_layout: QVBoxLayout = QVBoxLayout(self.file_panel)
        file_layout.setContentsMargins(4, 4, 4, 4)
        file_layout.setSpacing(6)

        # file toolbar with option to add or remove files.
        file_toolbar: QToolBar = QToolBar()
        # * supported formats.
        self.filter_button = QAction("🔍 all", self)
        self.filter_button.triggered.connect(self.cycle_filter_mode)
        file_toolbar.addAction(self.filter_button)
        self.filter_button.triggered.connect(self.cycle_filter_mode)
        # + add.
        file_adder_menu: QMenu = QMenu("adder.", self)
        file_adder_menu.addAction("+ add file.", self.add_file_dialog)
        file_adder_menu.addAction("+ add folder.", self.add_folder_dialog)
        add_action: QAction = QAction("+", self)
        add_action.setMenu(file_adder_menu)
        file_toolbar.addAction(add_action)
        adder_btn: QWidget = file_toolbar.widgetForAction(add_action)
        if isinstance(adder_btn, QToolButton):
            adder_btn.setPopupMode(QToolButton.InstantPopup)
        # - remove
        file_remover_menu: QMenu = QMenu("remover.", self)
        file_remover_menu.addAction("- remove selected file.", self.clear_loaded_tracks)
        file_remover_menu.addAction("- clean all.", self.clear_loaded_tracks)
        remove_action: QAction = QAction("-", self)
        remove_action.setMenu(file_remover_menu)
        file_toolbar.addAction(remove_action)
        remover_btn: QWidget = file_toolbar.widgetForAction(remove_action)
        if isinstance(remover_btn, QToolButton):
            remover_btn.setPopupMode(QToolButton.InstantPopup)

        # add to layout.
        file_layout.addWidget(file_toolbar)

        # file list.
        self.file_list: QListWidget = QListWidget()
        self.show_unsupported: bool = True
        self.current_folder: str = DEFAULT_DIRECTORY
        self.file_list.itemSelectionChanged.connect(self.on_selection_changed)
        file_layout.addWidget(self.file_list)

        # assign buttons.
        btns: QHBoxLayout = QHBoxLayout()
        btn_add_left: QPushButton = QPushButton("< assign")
        btn_add_right: QPushButton = QPushButton(" assign >")
        btns.addWidget(btn_add_left)
        btns.addWidget(btn_add_right)
        file_layout.addLayout(btns)
        btn_add_left.clicked.connect(lambda: self.assign_side("left"))
        btn_add_right.clicked.connect(lambda: self.assign_side("right"))
        top_splitter.addWidget(self.file_panel)
        self.btn_add_left = btn_add_left
        self.btn_add_right = btn_add_right

        #       │      └── visualization panels (left/right identical).
        vis_splitter = QSplitter(Qt.Horizontal)
        vis_splitter.setStretchFactor(0, 1)
        vis_splitter.setStretchFactor(1, 1)
        self.left_panel: ViewerPanel = ViewerPanel()
        self.right_panel: ViewerPanel = ViewerPanel()
        vis_splitter.addWidget(self.left_panel)
        vis_splitter.addWidget(self.right_panel)
        top_splitter.addWidget(vis_splitter)
        top_splitter.setSizes([300, 1100])

        #        ├── bottom-splitter -> to split the window horizontally for aligner window (left) and timeline (right).
        bottom_splitter = QSplitter(Qt.Horizontal)
        bottom_splitter.setStretchFactor(0, 0)
        bottom_splitter.setStretchFactor(1, 1)

        #        │      ├── (left) aligner panel (can be hidden) with buttons.
        self.aligner_panel = QWidget()
        aligner_layout = QVBoxLayout(self.aligner_panel)
        aligner_layout.setSpacing(8)

        # selected track label
        self.selected_info_label = QLabel("(no track selected)")
        self.selected_info_label.setStyleSheet("font-weight: bold; font-size: 14px;")
        aligner_layout.addWidget(self.selected_info_label)

        aligner_layout.addWidget(QLabel("aligner controls"))

        #                ============================================================
        #                 intensity panel (3 rows)
        #                ============================================================
        self.panel_intensity = QWidget()
        p_int_main = QVBoxLayout(self.panel_intensity)
        p_int_main.setSpacing(4)

        # row A — around playhead
        rowA = QHBoxLayout()
        label_pm = QLabel("±s")
        self.radius_spin = QSpinBox()
        self.radius_spin.setRange(1, 3600)
        self.radius_spin.setValue(10)
        btn_around = QPushButton("🎚 compute")
        btn_around.clicked.connect(self.compute_intensity_around_playhead)

        rowA.addWidget(label_pm)
        rowA.addWidget(self.radius_spin)
        rowA.addWidget(btn_around)

        # row B — explicit range
        rowB = QHBoxLayout()
        label_start = QLabel("start")
        label_end = QLabel("end")

        self.intensity_start_spin = QSpinBox()
        self.intensity_start_spin.setRange(0, 36000)

        self.intensity_end_spin = QSpinBox()
        self.intensity_end_spin.setRange(0, 36000)
        self.intensity_end_spin.setValue(30)

        btn_range = QPushButton("🎚 compute")
        btn_range.clicked.connect(self.compute_intensity_for_selected)

        rowB.addWidget(label_start)
        rowB.addWidget(self.intensity_start_spin)
        rowB.addWidget(label_end)
        rowB.addWidget(self.intensity_end_spin)
        rowB.addWidget(btn_range)

        # row C — flat
        rowC = QHBoxLayout()
        btn_flat = QPushButton("🧹 flat")
        btn_flat.clicked.connect(self.clear_intensity_for_selected)
        rowC.addWidget(btn_flat)

        # assemble
        p_int_main.addLayout(rowA)
        p_int_main.addLayout(rowB)
        p_int_main.addLayout(rowC)

        aligner_layout.addWidget(self.panel_intensity)

        #                ============================================================
        #                 video tools (1 row)
        #                ============================================================
        self.panel_video = QWidget()
        p_vid = QHBoxLayout(self.panel_video)

        self.btn_extract_audio = QPushButton("🎵 extract audio")
        self.btn_extract_audio.clicked.connect(self.extract_audio_for_selected)

        self.btn_generate_subtitles = QPushButton("💬 generate subs")
        self.btn_generate_subtitles.clicked.connect(
            self.generate_subtitles_for_selected
        )

        p_vid.addWidget(self.btn_extract_audio)
        p_vid.addWidget(self.btn_generate_subtitles)

        aligner_layout.addWidget(self.panel_video)

        #                ============================================================
        #                 alignment tools (2 rows)
        #                ============================================================
        self.panel_alignment = QWidget()
        p_align_main = QVBoxLayout(self.panel_alignment)
        p_align_main.setSpacing(4)

        # row A — shift
        rowA2 = QHBoxLayout()
        rowA2.addWidget(QLabel("shift"))

        self.shift_amount_spin = QSpinBox()
        self.shift_amount_spin.setRange(-10000, 10000)
        self.shift_amount_spin.setValue(30)

        btn_left = QPushButton("⬅️")
        btn_left.clicked.connect(
            lambda: self.shift_selected_track(-self.shift_amount_spin.value())
        )

        btn_right = QPushButton("➡️")
        btn_right.clicked.connect(
            lambda: self.shift_selected_track(+self.shift_amount_spin.value())
        )

        rowA2.addWidget(self.shift_amount_spin)
        rowA2.addWidget(btn_left)
        rowA2.addWidget(btn_right)

        # row B — set start/end
        rowB2 = QHBoxLayout()
        btn_set_start = QPushButton("⏱ set start")
        btn_set_start.clicked.connect(self.set_start_from_playhead)

        btn_set_end = QPushButton("⏱ set end")
        btn_set_end.clicked.connect(self.set_end_from_playhead)

        rowB2.addWidget(btn_set_start)
        rowB2.addWidget(btn_set_end)

        p_align_main.addLayout(rowA2)
        p_align_main.addLayout(rowB2)

        aligner_layout.addWidget(self.panel_alignment)

        #                 ============================================================
        #                  undo
        #                 ============================================================
        btn_undo = QPushButton("⏪ undo")
        btn_undo.clicked.connect(self.undo)
        aligner_layout.addWidget(btn_undo)

        aligner_layout.addStretch()

        for spin in [
            self.radius_spin,
            self.intensity_start_spin,
            self.intensity_end_spin,
            self.shift_amount_spin,
        ]:
            spin.setFixedWidth(60)
            spin.setButtonSymbols(QSpinBox.NoButtons)

        def compact_button(btn: QPushButton):
            btn.setFixedHeight(26)
            btn.setStyleSheet("padding: 2px 6px; font-size: 12px;")

        compact_button(btn_around)
        compact_button(btn_range)
        compact_button(btn_flat)
        compact_button(btn_left)
        compact_button(btn_right)
        compact_button(btn_set_start)
        compact_button(btn_set_end)
        compact_button(btn_undo)
        compact_button(self.btn_extract_audio)
        compact_button(self.btn_generate_subtitles)

        rowA.setSpacing(4)
        rowB.setSpacing(4)
        rowC.setSpacing(4)
        p_int_main.setSpacing(4)

        # hide everything by default
        self.panel_intensity.setVisible(False)
        self.panel_video.setVisible(False)
        self.panel_alignment.setVisible(False)

        #        │      ├── (right) timeline widget.
        self.timeline_widget = SimpleTimelineWidget(self.timeline, self.theme)
        self.timeline_widget.right_plot.setXLink(self.timeline_widget.left_plot)
        # callbacks.
        self.timeline_widget.on_intensity_changed = self.update_intensity_label
        bottom_splitter.addWidget(self.aligner_panel)
        bottom_splitter.addWidget(self.timeline_widget)

        #        └── controls
        ctrl = QHBoxLayout()
        ctrl.setContentsMargins(4, 4, 4, 4)
        ctrl.setSpacing(6)
        self.step_size_spin = QSpinBox()
        self.step_size_spin.setRange(1, 1000)
        self.step_size_spin.setValue(50)
        for label, func in [
            ("➖1️⃣", lambda: self.on_step_frame(-1)),
            ("◀️", self.on_play_backward),  # play backward
            ("⏸️", self.on_stop),  # pause
            ("▶️", self.on_play_forward),  # play
            ("➕1️⃣", lambda: self.on_step_frame(+1)),
            # ("⏪", lambda: self.timeline.step_frame(-self.step_size_spin.value())),
            # ("⏩", lambda: self.timeline.step_frame(self.step_size_spin.value())),
        ]:
            b = QPushButton(label)
            b.clicked.connect(func)
            ctrl.addWidget(b)

        ctrl.addStretch()
        ctrl.addWidget(QLabel("step size"))
        ctrl.addWidget(self.step_size_spin)
        _step_minus = QPushButton("⏪")
        _step_plus = QPushButton("⏩")
        _step_minus.clicked.connect(
            lambda: self.on_step_frame(-self.step_size_spin.value())
        )
        _step_plus.clicked.connect(
            lambda: self.on_step_frame(self.step_size_spin.value())
        )
        ctrl.addWidget(_step_minus)
        ctrl.addWidget(_step_plus)

        self.time_label: QLabel = QLabel("Time: 0.00s | Frame: 0")
        ctrl.addWidget(self.time_label)

        # mute buttons (visible only when side has audio/video)
        self.btn_mute_left = QPushButton("🔇 L")
        self.btn_mute_right = QPushButton("🔇 R")
        self.btn_mute_left.clicked.connect(self.toggle_mute_left)
        self.btn_mute_right.clicked.connect(self.toggle_mute_right)
        ctrl.addWidget(self.btn_mute_left)
        ctrl.addWidget(self.btn_mute_right)

        # start hidden; visibility updated when assignments change
        self.btn_mute_left.setVisible(False)
        self.btn_mute_right.setVisible(False)

        bottom_container = QWidget()
        bottom_layout = QVBoxLayout(bottom_container)
        bottom_layout.setContentsMargins(0, 0, 0, 0)
        bottom_layout.addWidget(bottom_splitter)
        bottom_splitter.setSizes([300, 1100])
        bottom_layout.addLayout(ctrl)
        root_splitter.addWidget(bottom_container)
        # root_splitter.setSizes([1, 1])
        root_splitter.setSizes([700, 300])

        # ¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦
        # ¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦    initialization  ¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦
        # ¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦¦
        last = self._load_last_folder()
        if last and os.path.isdir(last):
            self._load_data_folder(last)
        else:
            folder = QFileDialog.getExistingDirectory(self, "Select data folder")
            if folder:
                self._save_last_folder(folder)
                self._load_data_folder(folder)
            else:
                self._load_data_folder(DEFAULT_DIRECTORY)

        # callbacks.
        self.left_panel.selected.connect(
            lambda: self.timeline.set_selected_timebase(self.timeline.left)
        )
        self.left_panel.selected.connect(self.update_aligner_panels)
        self.left_panel.selected.connect(self.apply_highlight)

        self.right_panel.selected.connect(
            lambda: self.timeline.set_selected_timebase(self.timeline.right)
        )
        self.right_panel.selected.connect(self.update_aligner_panels)
        self.right_panel.selected.connect(self.apply_highlight)

    # ***********************************************************
    # ***********       panel creation     **********************
    # ***********************************************************
    # def _make_panel(self) -> Panel:
    #     panel: Panel = QFrame()
    #     layout = QStackedLayout(panel)

    #     video_label = QLabel()
    #     video_label.setAlignment(Qt.AlignCenter)
    #     video_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
    #     video_label.setMinimumSize(200, 150)

    #     waveform = pg.PlotWidget(title="Audio overlay")
    #     waveform.setStyleSheet("background: transparent;")
    #     waveform.setMouseEnabled(x=False, y=False)

    #     mocap_view = gl.GLViewWidget()
    #     mocap_view.opts["distance"] = 200

    #     # video at index 0, audio overlay at index 1, mocap 3D at index 2.
    #     # this is to make overlay of values. (still not working at the moment).
    #     layout.addWidget(video_label)
    #     layout.addWidget(waveform)
    #     layout.addWidget(mocap_view)

    #     panel.layout = layout
    #     panel.video_label = video_label
    #     panel.waveform = waveform
    #     panel.mocap_view = mocap_view
    #     return panel

    # ***********************************************************
    # ***********   file-entry management  **********************
    # ***********************************************************
    def toggle_file_list(self) -> None:
        self.file_panel.setVisible(not self.file_panel.isVisible())

    # def toggle_supported_formats(self) -> None:
    #     self.show_unsupported = not self.show_unsupported
    #     self.build_file_list(self.current_folder)

    def build_file_list(self, root_path: str) -> None:
        self.file_list.clear()
        self.entries.clear()
        self.current_folder = root_path

        def add_folder(path: str, indent: int = 0):

            if self.filter_mode == FileFilterMode.SUPPORTED_ONLY:
                # do NOT show folder entry, but still recurse to find supported files
                for name in sorted(os.listdir(path)):
                    full = os.path.join(path, name)
                    sub_entry = Entry.from_path(full)
                    if sub_entry.is_folder:
                        add_folder(full, indent + 4)
                    elif sub_entry.supported:
                        item = QListWidgetItem(
                            " " * (indent + 4)
                            + f"({sub_entry.path.suffix}) {sub_entry.path.name}"
                        )
                        item.setData(Qt.UserRole, sub_entry.id)
                        self.file_list.addItem(item)
                        self.entries[sub_entry.id] = sub_entry
                return

            entry = Entry.from_path(path)
            folder_item = QListWidgetItem(" " * indent + f"{entry.path.name}/")
            folder_item.setFlags(Qt.ItemIsEnabled)
            folder_item.setForeground(QColor("#888"))
            self.file_list.addItem(folder_item)
            self.entries[entry.id] = entry

            for name in sorted(os.listdir(path)):
                full = os.path.join(path, name)
                sub_entry = Entry.from_path(full)

                if sub_entry.is_folder:
                    add_folder(full, indent + 4)
                    continue

                # filter mode.
                if self.filter_mode == FileFilterMode.SUPPORTED_ONLY:
                    if not sub_entry.supported:
                        continue

                elif self.filter_mode == FileFilterMode.SUPPORTED_WITH_FOLDERS:
                    if not sub_entry.supported:
                        continue

                elif self.filter_mode == FileFilterMode.ALL:
                    pass

                extension = sub_entry.path.suffix.lower()
                label = f"({extension}) {name}"
                item = QListWidgetItem(" " * (indent + 4) + label)
                item.setData(Qt.UserRole, sub_entry.id)
                if not sub_entry.supported:
                    item.setForeground(QColor("#888"))
                self.file_list.addItem(item)
                self.entries[sub_entry.id] = sub_entry

        for name in sorted(os.listdir(root_path)):
            full = os.path.join(root_path, name)
            entry = Entry.from_path(full)

            if entry.is_folder:
                add_folder(full, 0)
            else:
                extension = entry.path.suffix.lower()
                label = f"({extension}) {name}"
                item = QListWidgetItem(label)
                item.setData(Qt.UserRole, entry.id)
                if not entry.supported:
                    item.setForeground(QColor("#888"))
                self.file_list.addItem(item)
                self.entries[entry.id] = entry

    def _load_data_folder(
        self,
        data_dir: Optional[str] = None,
        clear_existing: bool = True,
    ) -> None:
        if data_dir is None:
            data_dir = DEFAULT_DIRECTORY

        self._save_last_folder(data_dir)
        if clear_existing:
            self.clear_loaded_tracks()

        self.current_folder = data_dir
        self.build_file_list(data_dir)

    def _load_last_folder(self) -> Optional[str]:
        if os.path.exists(CONFIG_PATH):
            try:
                with open(CONFIG_PATH, "r") as f:
                    data = yaml.safe_load(f)
                    return data.get("last_folder")
            except Exception:
                pass
        return None

    def _save_last_folder(self, folder: str) -> None:
        os.makedirs(CONFIG_DIRECTORY, exist_ok=True)
        with open(CONFIG_PATH, "w") as f:
            yaml.safe_dump({"last_folder": folder}, f)

    def add_file_dialog(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(self, "select file to add")
        if not file_path:
            return
        entry = Entry.from_path(file_path)
        self.entries[entry.id] = entry
        self.build_file_list(self.current_folder)

    def add_folder_dialog(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "select data folder to add")
        if folder:
            self._save_last_folder(folder)
            self._load_data_folder(folder, clear_existing=False)

    def cycle_filter_mode(self):
        if self.filter_mode == FileFilterMode.ALL:
            self.filter_mode = FileFilterMode.SUPPORTED_WITH_FOLDERS
            self.filter_button.setText("🔍 supported+folders")

        elif self.filter_mode == FileFilterMode.SUPPORTED_WITH_FOLDERS:
            self.filter_mode = FileFilterMode.SUPPORTED_ONLY
            self.filter_button.setText("🔍 supported")

        else:
            self.filter_mode = FileFilterMode.ALL
            self.filter_button.setText("🔍 all")

        # remember selection
        current = self.file_list.currentItem()
        current_id = current.data(Qt.UserRole) if current else None

        # rebuild
        self.build_file_list(self.current_folder)

        # restore selection
        if current_id and current_id in self.entries:
            for i in range(self.file_list.count()):
                item = self.file_list.item(i)
                if item.data(Qt.UserRole) == current_id:
                    self.file_list.setCurrentItem(item)
                    break

        self.apply_highlight()
        self.update_audio_controls_visibility()

    # ***********************************************************
    # ***********   time-base managements  **********************
    # ***********************************************************
    def register_timebase(self, entry: Entry) -> TrackTimeBase:
        if entry.id in self.timebases:
            return self.timebases[entry.id]

        timebase = TrackTimeBase(
            entry_id=entry.id,
            source_path=str(entry.path),
            track_type=entry.track_type,
            duration=0.0,
        )

        # lazy creation.
        # video.
        if entry.track_type == TrackType.VIDEO:
            video = VideoData(timebase, str(entry.path))
            timebase.add_derived(video)

            # auto-load audio
            audio_path = str(entry.path).rsplit(".", 1)[0] + "_audio.wav"
            if os.path.exists(audio_path):
                timebase.add_derived(AudioData(timebase, audio_path))

            # auto-load subtitles
            subtitle_path = str(entry.path).rsplit(".", 1)[0] + ".srt"
            if os.path.exists(subtitle_path):
                segments = load_srt(subtitle_path)
                timebase.add_derived(SubtitleData(timebase, segments))

        elif entry.track_type == TrackType.AUDIO:
            audio = AudioData(timebase, str(entry.path))
            timebase.add_derived(audio)

            stem = entry.path.stem
            for other in self.entries.values():
                if other.track_type == TrackType.VIDEO and other.path.stem == stem:
                    tb_video = self.timebases.get(other.id)
                    if tb_video is None:
                        tb_video = self.register_timebase(other)
                    tb_video.add_derived(audio)
                    break

        elif entry.track_type == TrackType.MOCAP:
            mocap = MocapData(timebase, str(entry.path))
            timebase.add_derived(mocap)

        self.timebases[entry.id] = timebase
        return timebase
        # self.timebases[entry.id] = timebase
        # return timebase

    # ***********************************************************
    # ********  live interaction with timebases   ***************
    # ***********************************************************
    def clear_loaded_tracks(self) -> None:
        self.file_list.clear()
        self.entries.clear()
        self.timebases.clear()
        self.timeline.remove_all_timebases()

    def on_selection_changed(self) -> None:
        item = self.file_list.currentItem()
        if not item:
            self.selected_entry_id = None
            self.timeline.set_selected_timebase(None)
            self.apply_highlight()
            self.update_audio_controls_visibility()
            return

        entry_id = item.data(Qt.UserRole)
        if not entry_id:
            self.selected_entry_id = None
            self.timeline.set_selected_timebase(None)
            self.apply_highlight()
            self.update_audio_controls_visibility()
            return

        entry: Entry = self.entries.get(entry_id)
        if not entry or entry.is_folder or not entry.supported:
            self.selected_entry_id = None
            self.timeline.set_selected_timebase(None)
            self.apply_highlight()
            self.update_audio_controls_visibility()
            return

        self.btn_add_left.setEnabled(entry.supported)
        self.btn_add_right.setEnabled(entry.supported)

        self.selected_entry_id = entry.id

        timebase = self.timebases.get(entry.id)
        if timebase is None:
            timebase = self.register_timebase(entry)

        self.timeline.set_selected_timebase(timebase)

        self.update_aligner_panels()
        self.apply_highlight()
        self.update_audio_controls_visibility()

    def select_file_list_item_for_timebase(self, timebase: TrackTimeBase) -> None:
        for i in range(self.file_list.count()):
            item = self.file_list.item(i)
            entry_id = item.data(Qt.UserRole)
            if not entry_id:
                continue
            if entry_id == timebase.entry_id:
                self.file_list.setCurrentItem(item)
                self.selected_entry_id = entry_id
                self.apply_highlight()
                self.update_audio_controls_visibility()
                return

    def shift_selected_track(self, frames: int) -> None:
        timebase = self.timeline.get_selected_timebase()
        if not timebase:
            return

        dt = frames / self.timeline.visualization_fps
        old_offset = timebase.offset
        new_offset = old_offset + dt

        def do():
            self.timeline.shift_timebase(timebase, dt)

        def undo():
            timebase.offset = old_offset
            if self.timeline.on_tracks_changed:
                self.timeline.on_tracks_changed()

        cmd = Command(do, undo, "Shift track")
        self.push_command(cmd)

    # ***********************************************************
    # ********  intensity computation ***************************
    # ***********************************************************
    def compute_intensity_for_selected(self):
        timebase = self.timeline.get_selected_timebase()
        if not timebase:
            return
        track = timebase.get_current_derived_track()
        if not track:
            return

        start = self.intensity_start_spin.value()
        end = self.intensity_end_spin.value()

        self.run_loading_task_with_progress(
            "Computing intensity…",
            lambda cb: track.precompute_intensity_curve(
                cb, start_time=start, end_time=end
            ),
        )
        self.timeline.on_tracks_changed and self.timeline.on_tracks_changed()

    def compute_intensity_around_playhead(self):
        timebase = self.timeline.get_selected_timebase()
        if not timebase:
            return
        track = timebase.get_current_derived_track()
        if not track:
            return

        center = self.timeline.playhead
        radius = self.radius_spin.value()
        start = max(0.0, center - radius)
        end = center + radius

        self.run_loading_task_with_progress(
            "Computing intensity…",
            lambda cb: track.precompute_intensity_curve(
                cb, start_time=start, end_time=end
            ),
        )
        self.timeline.on_tracks_changed and self.timeline.on_tracks_changed()

    def clear_intensity_for_selected(self):
        timebase = self.timeline.get_selected_timebase()
        if not timebase:
            return
        track = timebase.get_current_derived_track()
        if not track:
            return
        track.intensity_curve = None
        self.timeline.on_tracks_changed and self.timeline.on_tracks_changed()

    def update_intensity_label(self, left_val, right_val):
        # Example: update a label or debug print
        # print("L:", left_val, "R:", right_val)
        return

    # ***********************************************************
    # ********  live interaction with timeline start/end ********
    # ***********************************************************
    def set_start_from_playhead(self) -> None:
        timebase = self.timeline.get_selected_timebase()
        if not timebase:
            return

        # current global time
        t_global = self.timeline.playhead

        # we want this time to become 0 for this track
        # so we shift by -t_global
        dt = -t_global
        frames = int(round(dt * self.timeline.visualization_fps))

        self.shift_selected_track(frames)

    def set_end_from_playhead(self):
        frame = self.timeline.get_playhead_frame()
        self.timeline.set_end_frame(frame)

    # ***********************************************************
    # ****************  commands and history    *****************
    # ***********************************************************
    def push_command(self, cmd):
        if self.history_index < len(self.history) - 1:
            self.history = self.history[: self.history_index + 1]

        self.history.append(cmd)
        self.history_index += 1
        cmd.do()
        self.timeline.on_tracks_changed and self.timeline.on_tracks_changed()

    def undo(self):
        if self.history_index < 0:
            return
        cmd = self.history[self.history_index]
        cmd.undo()
        self.history_index -= 1
        self.timeline.on_tracks_changed and self.timeline.on_tracks_changed()

    # ***********************************************************
    # ****************** ui and highlight modifications   *******
    # ***********************************************************
    def apply_highlight(self) -> None:
        default_background_color: QColor = self.file_list.palette().color(
            self.file_list.backgroundRole()
        )
        default_selection_color = self.theme.selection_bg
        left_color = self.theme.clip_fill_left
        right_color = self.theme.clip_fill_right
        unselected_left_color: QColor = QColor(
            factor_color_brightness(left_color, factor=0.40)
        )
        unselected_right_color: QColor = QColor(
            factor_color_brightness(right_color, factor=0.40)
        )

        selected_timebase = self.timeline.get_selected_timebase()
        left_timebase = self.timeline.left
        right_timebase = self.timeline.right

        for i in range(self.file_list.count()):
            item = self.file_list.item(i)
            entry_id = item.data(Qt.UserRole)
            entry = self.entries.get(entry_id)
            if not entry or entry.is_folder:
                item.setBackground(default_background_color)
                continue

            timebase = self.timebases.get(entry_id)

            is_left = timebase is not None and timebase is left_timebase
            is_right = timebase is not None and timebase is right_timebase
            is_selected = timebase is not None and timebase is selected_timebase

            if not entry.supported:
                continue

            border_size: str = "2"
            new_background_color = default_background_color

            if is_left:
                new_background_color = unselected_left_color
            elif is_right:
                new_background_color = unselected_right_color

            if is_selected:
                assigned_color = default_selection_color
                if is_left or is_right:
                    assigned_color = left_color if is_left else right_color
                    border_size = "2"
                new_background_color = assigned_color

            item.setBackground(new_background_color)

            if is_left:
                self.left_panel.setStyleSheet(
                    f"border: {border_size}px solid {new_background_color.name()};"
                )
            elif is_right:
                self.right_panel.setStyleSheet(
                    f"border: {border_size}px solid {new_background_color.name()};"
                )

        if self.timeline.left is None:
            self.left_panel.setStyleSheet("border: 0;")
        if self.timeline.right is None:
            self.right_panel.setStyleSheet("border: 0;")

    def update_aligner_panels(self):
        timebase = self.timeline.get_selected_timebase()

        if timebase is None:
            self.selected_info_label.setText("(no track selected)")
            self.panel_video.setVisible(False)
            self.panel_intensity.setVisible(False)
            self.panel_alignment.setVisible(False)
            return

        # update header
        color = (
            self.theme.clip_fill_left.name()
            if timebase is self.timeline.left
            else self.theme.clip_fill_right.name()
            if timebase is self.timeline.right
            else "#888"
        )
        self.selected_info_label.setText(
            f"<span style='color:{color}'>Selected: {timebase.track_type.name}</span>"
        )

        is_assigned = timebase is self.timeline.left or timebase is self.timeline.right

        # intensity.
        self.panel_intensity.setVisible(is_assigned)

        # video tools conversion.
        self.panel_video.setVisible(timebase.track_type == TrackType.VIDEO)

        # alignment
        self.panel_alignment.setVisible(is_assigned)

    # ***********************************************************
    # ***********     assign left and right     *****************
    # ***********************************************************
    def assign_side(self, side: str) -> None:
        if not self.selected_entry_id:
            return

        entry = self.entries[self.selected_entry_id]
        timebase = self.register_timebase(entry)

        track = timebase.get_current_derived_track()

        track.intensity_curve = None

        if side == "left":
            self.timeline.assign_left(timebase)
            self._configure_audio_player_for_side("left", timebase)
        elif side == "right":
            self.timeline.assign_right(timebase)
            self._configure_audio_player_for_side("right", timebase)
        self.timeline.playhead = 0.0
        self.cancel_intensity = False

        timebase = self.timeline.left if side == "left" else self.timeline.right
        self._set_media_source_for_side(side, timebase)
        self.update_audio_controls_visibility()

        # to update the interface.
        self.update_aligner_panels()
        self.apply_highlight()
        self.update_audio_controls_visibility()

    def clear_assignments(self) -> None:
        self.timeline.clear_assignment()
        self.timeline.playhead = 0.0
        self.update_aligner_panels()
        self.apply_highlight()
        self.update_audio_controls_visibility()

    # ***********************************************************
    # ***********     loading overlay    ************************
    # ***********************************************************
    def resizeEvent(self, event):
        """allowing the loading overlay to be on top"""
        super().resizeEvent(event)
        self.overlay.setGeometry(self.rect())

    def run_loading_task(self, message, task_fn):
        self.overlay.show_message(message)
        QApplication.processEvents()

        try:
            task_fn()
        finally:
            self.overlay.finish()

    def run_loading_task_with_progress(
        self,
        message: str,
        worker: Callable[[ProgressCallback], None],
    ) -> None:
        self.cancel_intensity = False
        self.overlay.show_progress(message)
        QApplication.processEvents()

        def progress_callback(current, total):
            if self.cancel_intensity:
                raise StopIteration  # catch by each class internally!
            self.overlay.update_progress(current, total)
            QApplication.processEvents()

        try:
            worker(progress_callback)
        except StopIteration:
            pass
        finally:
            self.overlay.finish()

    # ***********************************************************
    # *******************    playback  calls    *****************
    # ***********************************************************
    def play_fwd(self) -> None:
        self.timeline.play_forward()

    def play_bck(self) -> None:
        self.timeline.play_backward()

    def stop(self) -> None:
        self.timeline.stop()

    def step_plus(self) -> None:
        self.timeline.step_frame(1)

    def step_minus(self) -> None:
        self.timeline.step_frame(-1)

    def on_play_forward(self):
        if self._side_has_audio(self.timeline.left) or self._side_has_audio(
            self.timeline.right
        ):
            self.play_mode = PlayMode.SMOOTH_FORWARD
            self._start_audio_from_playhead()
        else:
            self.play_mode = PlayMode.TIMELINE

        self.timeline.play_forward()

    def on_play_backward(self):
        self.play_mode = PlayMode.TIMELINE
        self._stop_audio_players()
        self.timeline.play_backward()

    def on_stop(self):
        self.timeline.stop()
        self._stop_audio_players()

    def on_step_frame(self, frames: int):
        """
        Step while keeping playback state.
        If we were in smooth mode, drop back to timeline mode but do NOT stop playback.
        """
        if self.play_mode == PlayMode.SMOOTH_FORWARD:
            # leave smooth mode
            self.play_mode = PlayMode.TIMELINE
            self._stop_audio_players()

        self.timeline.step_frame(frames)

        # resume smooth mode automatically
        if self.timeline.playing:
            if self._side_has_audio(self.timeline.left) or self._side_has_audio(
                self.timeline.right
            ):
                self.play_mode = PlayMode.SMOOTH_FORWARD
                self._start_audio_from_playhead()

    # ***********************************************************
    # ******************     main loop      *********************
    # ***********************************************************

    def timer_tick(self):
        now = time.monotonic()
        dt = now - self.last_tick_time
        self.last_tick_time = now

        # advance timeline
        if self.timeline.playing:
            self.timeline.step(dt)

        # choose rendering path
        if self.timeline.playing and self.timeline.direction_forward:
            # smooth forward path (video only)
            self.render_video_forward_smooth(self.left_panel, self.timeline.left)
            self.render_video_forward_smooth(self.right_panel, self.timeline.right)

            # mocap + subtitles still need strict time rendering
            self.render_timebase_at_playhead(self.left_panel, self.timeline.left)
            self.render_timebase_at_playhead(self.right_panel, self.timeline.right)

        else:
            # strict rendering for everything
            self.render_timebase_at_playhead(self.left_panel, self.timeline.left)
            self.render_timebase_at_playhead(self.right_panel, self.timeline.right)

        # update UI label
        frame = self.timeline.get_playhead_frame()
        self.time_label.setText(f"Time: {self.timeline.playhead:.2f}s | Frame: {frame}")

    # def timer_tick(self):
    #     now = time.monotonic()
    #     dt = now - self.last_tick_time
    #     self.last_tick_time = now

    #     # advance timeline
    #     if self.timeline.playing:
    #         self.timeline.step(dt)

    #     # choose rendering mode
    #     if (
    #         self.timeline.playing
    #         and self.timeline.direction_forward
    #         and self.play_mode == PlayMode.SMOOTH_FORWARD
    #     ):
    #         # smooth fast path for video only
    #         self.render_video_forward_smooth(self.left_panel, self.timeline.left)
    #         self.render_video_forward_smooth(self.right_panel, self.timeline.right)
    #     else:
    #         # strict path for everything (video/audio/mocap/subtitles)
    #         if self.timeline.left:
    #             self.render_track(self.timeline.left, self.left_panel)
    #         else:
    #             self.clear_panel(self.left_panel)

    #         if self.timeline.right:
    #             self.render_track(self.timeline.right, self.right_panel)
    #         else:
    #             self.clear_panel(self.right_panel)

    #     # update time label
    #     frame = self.timeline.get_playhead_frame()
    #     self.time_label.setText(f"Time: {self.timeline.playhead:.2f}s | Frame: {frame}")

    # def timer_tick(self) -> None:
    #     # # drive playhead
    #     # if self.timeline.playing:
    #     #     # prefer left audio if playing
    #     #     player = None
    #     #     if (
    #     #         self.left_panel.audio_player.playbackState()
    #     #         == QMediaPlayer.PlayingState
    #     #     ):
    #     #         player = self.left_panel.audio_player
    #     #     elif (
    #     #         self.right_panel.audio_player.playbackState()
    #     #         == QMediaPlayer.PlayingState
    #     #     ):
    #     #         player = self.right_panel.audio_player

    #     #     if player:
    #     #         t = player.position() / 1000.0  # ms → s
    #     #         self.timeline.jump_to(t)
    #     #     else:
    #     #         # fallback: purely timeline‑driven
    #     #         self.timeline.step(1.0 / self.timeline.visualization_fps)
    #     if self.timeline.playing:
    #         self.timeline.step(1.0 / self.timeline.visualization_fps)

    #     # render views
    #     if self.timeline.left:
    #         self.render_track(self.timeline.left, self.left_panel)
    #     else:
    #         self.clear_panel(self.left_panel)

    #     if self.timeline.right:
    #         self.render_track(self.timeline.right, self.right_panel)
    #     else:
    #         self.clear_panel(self.right_panel)

    #     frame = self.timeline.get_playhead_frame()
    #     self.time_label.setText(f"Time: {self.timeline.playhead:.2f}s | Frame: {frame}")

    # ***********************************************************
    # ******************    rendering helpers   *****************
    # ***********************************************************
    def render_timebase_at_playhead(
        self, panel: ViewerPanel, timebase: TrackTimeBase | None
    ):
        """Render the given timebase strictly at the current timeline time."""
        if timebase is None:
            # clear panel if you want
            return

        t_global = self.timeline.playhead
        t_local = t_global - timebase.offset
        if t_local < 0 or t_local > timebase.duration:
            return

        track = timebase.get_current_derived_track()
        if not track:
            return

        # video
        if track.type == TrackType.VIDEO:
            frame = track.sample_at_time(t_local)  # strict seek
            if frame is not None:
                h, w = frame.shape[:2]
                frame = cv2.resize(
                    frame, (w // 2, h // 2), interpolation=cv2.INTER_AREA
                )
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                qimg = QImage(
                    rgb.data,
                    rgb.shape[1],
                    rgb.shape[0],
                    rgb.strides[0],
                    QImage.Format_RGB888,
                )
                panel.video_label.setPixmap(QPixmap.fromImage(qimg))

        # audio
        elif track.type == TrackType.AUDIO:
            # sync QMediaPlayer position to t_global
            if panel.audio_player:
                panel.audio_player.setPosition(int(t_local * 1000))

        elif track.type == TrackType.MOCAP:
            panel.layout.setCurrentIndex(2)
            self._render_mocap(track, panel.mocap_view, t_local)

    def render_video_forward_smooth(
        self, panel: ViewerPanel, timebase: TrackTimeBase | None
    ):
        """Use sequential fast path for forward playback."""
        if timebase is None:
            return
        track = timebase.get_current_derived_track()
        if not track or track.type != TrackType.VIDEO:
            return

        # ignore exact time, just ask for the next frame
        frame = track.render_at_time(self.timeline.playhead - timebase.offset)
        if frame is None:
            return

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        q_img = QImage(
            rgb.data, rgb.shape[1], rgb.shape[0], rgb.strides[0], QImage.Format_RGB888
        )
        panel.video_label.setPixmap(QPixmap.fromImage(q_img))
        self._render_subtitles(panel, timebase)
        self._render_mocap_smooth(panel, timebase)

    def render_track(self, timebase: TrackTimeBase, panel: ViewerPanel) -> None:
        track_data = timebase.get_current_derived_track()
        if track_data is None:
            return

        t_global = self.timeline.playhead
        t_track = t_global - timebase.offset

        if track_data.type == TrackType.VIDEO:
            # video - video.
            panel.layout.setCurrentIndex(0)
            frame = track_data.render_at_time(t_track)
            if frame is not None:
                self._render_video_frame(frame, panel.video_label)
            audio_track = None
            subtitle_track = None
            for d in timebase.derived_tracks:
                if d.type == TrackType.AUDIO:
                    audio_track = d
                if d.type == TrackType.SUBTITLE:
                    subtitle_track = d
            # video - audio.
            if audio_track is not None:
                # Set source only once
                if panel.audio_player.source().isEmpty():
                    panel.audio_player.setSource(QUrl.fromLocalFile(audio_track.path))
                    panel.audio_player.play()

                # Sync playback to timeline
                target_ms = max(0, int(t_track * 1000))
                if abs(panel.audio_player.position() - target_ms) > 30:
                    panel.audio_player.setPosition(target_ms)
                if self.timeline.playing:
                    if panel.audio_player.playbackState() != QMediaPlayer.PlayingState:
                        panel.audio_player.play()
                else:
                    panel.audio_player.pause()
            # video - subtitle.
            if subtitle_track is not None:
                text = subtitle_track.render_at_time(t_track)
                if isinstance(text, str) and text.strip():
                    panel.subtitle_label.setText(text)
                    panel.subtitle_label.setVisible(True)
                    # print(text)
                else:
                    panel.subtitle_label.setVisible(False)

        elif track_data.type == TrackType.AUDIO:
            panel.layout.setCurrentIndex(1)
            self._render_audio_curve(track_data, panel.waveform, t_track)

        elif track_data.type == TrackType.MOCAP:
            panel.layout.setCurrentIndex(2)
            self._render_mocap(track_data, panel.mocap_view, t_track)

    def _render_video_frame(self, frame: np.ndarray, label: QLabel) -> None:
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        qimg = QImage(rgb.data, w, h, ch * w, QImage.Format_RGB888)
        pixmap = QPixmap.fromImage(qimg).scaled(
            label.width(),
            label.height(),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation,
        )
        label.setPixmap(pixmap)

    def _render_audio_curve(
        self, audio_track: AudioData, plot: pg.PlotWidget, t: float
    ) -> None:
        plot.clear()
        if audio_track.samples is None or len(audio_track.samples) == 0:
            return
        plot.plot(audio_track.samples, pen="c")
        playhead_sample = int(t * audio_track.sample_rate)
        plot.addItem(pg.InfiniteLine(angle=90, pos=playhead_sample, pen="y"))

    def _render_mocap(
        self, mocap_track: MocapData, glview: gl.GLViewWidget, t: float
    ) -> None:
        for item in list(getattr(glview, "items", [])):
            glview.removeItem(item)

        frame_data = mocap_track.render_at_time(t)
        xs = [frame_data[k] for k in frame_data if k.startswith("X")]
        ys = [frame_data[k] for k in frame_data if k.startswith("Y")]
        zs = [frame_data[k] for k in frame_data if k.startswith("Z")]
        if not (xs and ys and zs):
            print(f"missing mocap data at time {t}")
            return

        pts = np.vstack([xs, ys, zs]).T.astype(np.float32)
        pts /= 1000.0

        max_extent = np.max(np.abs(pts))
        glview.opts["distance"] = max_extent * 3

        scatter = gl.GLScatterPlotItem(pos=pts, color=(0, 1, 0, 1), size=5)
        glview.addItem(scatter)

        grid = gl.GLGridItem()
        grid.scale(1, 1, 1)
        glview.addItem(grid)

    def _render_mocap_smooth(self, panel: ViewerPanel, timebase: TrackTimeBase):
        if timebase is None:
            return
        for d in timebase.derived_tracks:
            if d.type == TrackType.MOCAP:
                t_local = self.timeline.playhead - timebase.offset
                panel.layout.setCurrentIndex(2)
                self._render_mocap(d, panel.mocap_view, t_local)

    def clear_panel(self, panel: ViewerPanel) -> None:
        panel.video_label.clear()
        panel.waveform.clear()
        try:
            for item in list(getattr(panel.mocap_view, "items", [])):
                panel.mocap_view.removeItem(item)
        except Exception:
            pass

    def _render_subtitles(self, panel: ViewerPanel, timebase: TrackTimeBase):
        if timebase is None:
            return
        for d in timebase.derived_tracks:
            if d.type == TrackType.SUBTITLE:
                text = d.render_at_time(self.timeline.playhead - timebase.offset)
                if isinstance(text, str) and text.strip():
                    panel.subtitle_label.setText(text)
                    panel.subtitle_label.setVisible(True)
                else:
                    panel.subtitle_label.setVisible(False)

    # def update_time_label(self) -> None:
    #     frame_idx = int(self.timeline.playhead * self.timeline.visualization_fps)
    #     self.time_label.setText(f"Time: {self.timeline.playhead:.2f}s | Frame: {frame_idx}")

    # ***********************************************************
    # ******* audio ********************************   **********
    # ***********************************************************
    def _start_audio_from_playhead(self):
        """
        Sync audio players to current timeline playhead and start them.
        Only used in SMOOTH_FORWARD mode.
        """
        t = self.timeline.playhead  # seconds
        left_timebase = self.timeline.left
        right_timebase = self.timeline.right

        if self._side_has_audio(left_timebase):
            self.left_player.setPosition(
                int((t - (left_timebase.offset if left_timebase else 0.0)) * 1000)
            )
            self.left_output.setMuted(self.left_muted)
            self.left_player.play()
        else:
            self.left_player.stop()

        if self._side_has_audio(right_timebase):
            self.right_player.setPosition(
                int((t - (right_timebase.offset if right_timebase else 0.0)) * 1000)
            )
            self.right_output.setMuted(self.right_muted)
            self.right_player.play()
        else:
            self.right_player.stop()

    def _stop_audio_players(self):
        self.left_player.stop()
        self.right_player.stop()

    def toggle_mute_left(self) -> None:
        self.left_muted = not self.left_muted
        self.left_output.setMuted(self.left_muted)
        self.btn_mute_left.setText("🔈 L" if self.left_muted else "🔇 L")

    def toggle_mute_right(self) -> None:
        self.right_muted = not self.right_muted
        self.right_output.setMuted(self.right_muted)
        self.btn_mute_right.setText("🔈 R" if self.right_muted else "🔇 R")

    def _configure_audio_player_for_side(
        self, side: str, timebase: TrackTimeBase | None
    ):
        player = self.left_player if side == "left" else self.right_player

        if timebase is None:
            player.setSource(QUrl())  # clear
            return

        # prefer explicit audio track if present
        audio_path: Optional[str] = None
        for d in timebase.derived_tracks:
            if d.type == TrackType.AUDIO:
                audio_path = d.path if hasattr(d, "path") else None
                break

        # if no explicit audio, but this is a video, try "<video>_audio.wav"
        if audio_path is None and timebase.track_type == TrackType.VIDEO:
            base = timebase.source_path.rsplit(".", 1)[0]
            candidate = base + "_audio.wav"
            if os.path.exists(candidate):
                audio_path = candidate

        if audio_path:
            player.setSource(QUrl.fromLocalFile(audio_path))
        else:
            player.setSource(QUrl())  # no audio for this side

    def _side_has_audio(self, timebase: TrackTimeBase | None) -> bool:
        if timebase is None:
            return False
        if timebase.track_type in (TrackType.AUDIO, TrackType.VIDEO):
            return True
        for d in timebase.derived_tracks:
            if d.type == TrackType.AUDIO:
                return True
        return False

    def update_audio_controls_visibility(self):
        left_timebase = self.timeline.left
        right_timebase = self.timeline.right

        self.btn_mute_left.setVisible(self._side_has_audio(left_timebase))
        self.btn_mute_right.setVisible(self._side_has_audio(right_timebase))

    def _set_media_source_for_side(self, side: str, timebase: TrackTimeBase | None):
        if timebase is None:
            player = self.left_player if side == "left" else self.right_player
            player.stop()
            player.setSource(QUrl())  # clear
            return

        # decide which file to use: audio file if AudioData, or video file if VideoData
        path = Path(timebase.source_path)
        url = QUrl.fromLocalFile(str(path))

        if side == "left":
            self.left_player.setSource(url)
        else:
            self.right_player.setSource(url)

    # ***********************************************************
    # ******************  track conversion functions   **********
    # ***********************************************************
    def extract_audio_for_selected(self):
        timebase = self.timeline.get_selected_timebase()
        if not timebase or timebase.track_type != TrackType.VIDEO:
            return

        video_path = timebase.source_path
        audio_path = video_path.rsplit(".", 1)[0] + "_audio.wav"

        if os.path.exists(audio_path):
            print("Audio already exists:", audio_path)
        else:

            def worker():
                clip = VideoFileClip(video_path)
                clip.audio.write_audiofile(
                    audio_path, fps=44100, nbytes=2, codec="pcm_s16le"
                )
                clip.close()

            self.run_loading_task("Extracting audio…", worker)

        audio_track = AudioData(timebase, audio_path)
        timebase.add_derived(audio_track)
        self.build_file_list(self.current_folder)

    def generate_subtitles_for_selected(self):
        timebase = self.timeline.get_selected_timebase()
        if not timebase or timebase.track_type != TrackType.VIDEO:
            return

        video_path = timebase.source_path
        subtitle_path = video_path.rsplit(".", 1)[0] + ".srt"

        if os.path.exists(subtitle_path):
            print("Subtitles already exist:", subtitle_path)
            segments = load_srt(subtitle_path)
        else:
            # heavy operation → use overlay
            def worker():
                segments = self.run_whisper(video_path)
                save_srt(subtitle_path, segments)

            self.run_loading_task("Generating subtitles…", worker)
            segments = load_srt(subtitle_path)

        subtitle_track = SubtitleData(timebase, segments)
        timebase.add_derived(subtitle_track)

        print("Subtitles generated and attached:", subtitle_path)
        self.build_file_list(self.current_folder)

    def run_whisper(self, video_path):
        model = WhisperModel("small", device="cpu", compute_type="int8")
        segments, _ = model.transcribe(video_path)

        out = []
        for seg in segments:
            out.append((seg.start, seg.end, seg.text))
        return out
