from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QProgressBar, QPushButton
from PySide6.QtCore import Qt

class Overlay(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        self.setStyleSheet("background: rgba(0, 0, 0, 150);")
        self.hide()

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)

        self.label = QLabel("Working…")
        self.label.setStyleSheet("color: white; font-size: 18px;")
        layout.addWidget(self.label)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        self.progress.setFixedWidth(300)
        layout.addWidget(self.progress)

        self.stop_button = QPushButton("Stop")
        self.stop_button.clicked.connect(self._on_stop_clicked)
        layout.addWidget(self.stop_button)

    def show_message(self, text):
        self.label.setText(text)
        self.progress.setVisible(False)
        self.show()
        self.raise_()

    def show_progress(self, text):
        self.label.setText(text)
        self.progress.setValue(0)
        self.progress.setVisible(True)
        self.show()
        self.raise_()

    def update_progress(self, current, total):
        pct = int((current / total) * 100)
        self.progress.setValue(pct)

    def finish(self):
        self.hide()

    def _on_stop_clicked(self):
        if self.parent():
            self.parent().cancel_intensity_computation = True

