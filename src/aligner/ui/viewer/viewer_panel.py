# ui/viewer_panel.py
import pyqtgraph as pg
import pyqtgraph.opengl as gl
from PySide6.QtCore import Qt, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import QFrame, QLabel, QSizePolicy, QStackedLayout, QVBoxLayout


class ViewerPanel(QFrame):
    """
    it describes what is the composition of each visualization panel,
    if we want to add a visualization modality we should add it here
    a QWidget that contains three visualization modes:
    - video (QLabel)
    - audio waveform (PlotWidget)
    - mocap 3D view (GLViewWidget)

    The timeline renderer switches between these modes by changing
    the current index of the internal QStackedLayout.
    """

    selected = Signal()  # add a Qt signal

    def mousePressEvent(self, event):
        self.selected.emit()
        super().mousePressEvent(event)

    def __init__(self):
        super().__init__()

        self.layout = QStackedLayout(self)

        # video container.
        video_container = QFrame()
        video_container.setStyleSheet("background: black;")

        self.video_label = QLabel(video_container)
        self.video_label.setAlignment(Qt.AlignCenter)
        self.video_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.video_label.setScaledContents(True)

        self.subtitle_label = QLabel(video_container)
        self.subtitle_label.setWordWrap(True)
        # self.subtitle_label.setMaximumWidth(0)  # 0 let layout decide
        # self.subtitle_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        self.subtitle_label.setAlignment(Qt.AlignHCenter | Qt.AlignBottom)
        self.subtitle_label.setStyleSheet("""
            color: white;
            background-color: rgba(0,0,0,180);
            padding: 6px;
            border-radius: 4px;
        """)
        self.subtitle_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        self.subtitle_label.setMaximumHeight(120)
        self.subtitle_label.raise_()

        #       video container layout.
        video_container_layout = QVBoxLayout(video_container)
        video_container_layout.setContentsMargins(0, 0, 0, 0)
        video_container_layout.addWidget(self.video_label, 1)
        video_container_layout.addWidget(
            self.subtitle_label, 0, alignment=Qt.AlignHCenter | Qt.AlignBottom
        )

        # AUDIO PLAYER
        self.audio_player = QMediaPlayer()
        self.audio_output = QAudioOutput()
        self.audio_player.setAudioOutput(self.audio_output)

        # AUDIO WAVEFORM
        self.waveform = pg.PlotWidget()
        self.waveform.setMouseEnabled(x=False, y=False)
        self.waveform.setStyleSheet("background: transparent;")

        # MOCAP VIEW
        self.mocap_view = gl.GLViewWidget()
        self.mocap_view.opts["distance"] = 200

        # Add to stacked layout
        self.layout.addWidget(video_container)
        self.layout.addWidget(self.waveform)
        self.layout.addWidget(self.mocap_view)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        rect = self.rect()
        self.video_label.setGeometry(rect)
        # self.subtitle_label.setGeometry(rect)
