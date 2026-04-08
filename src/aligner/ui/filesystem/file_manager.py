import os
from enum import Enum, auto
from pathlib import Path
from typing import Optional

import yaml
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QFileDialog, QListWidgetItem

from aligner.ui.app import (
    CONFIG_DIRECTORY,
    CONFIG_PATH,
    DEFAULT_DIRECTORY,
    FileFilterMode,
)
from aligner.ui.filesystem.entry import Entry

# Paths
DEFAULT_DIRECTORY = Path.cwd() / "data"
CONFIG_DIRECTORY = Path.cwd() / "src" / "configurations"
CONFIG_PATH = CONFIG_DIRECTORY / "settings.yaml"


class FileFilterMode(Enum):
    """define the visualization filters for the file panel."""

    ALL = auto()
    SUPPORTED_WITH_FOLDERS = auto()
    SUPPORTED_ONLY = auto()


class FileManager:
    def __init__(self, app):
        self.app = app  # reference to AlignerApp (keep it simple)

    def build_file_list(self, root_path: str) -> None:
        app = self.app
        app.file_list.clear()
        app.entries.clear()
        app.current_folder = root_path

        def add_folder(path: str, indent: int = 0):
            if app.filter_mode == FileFilterMode.SUPPORTED_ONLY:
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
                        app.file_list.addItem(item)
                        app.entries[sub_entry.id] = sub_entry
                return

            entry = Entry.from_path(path)
            folder_item = QListWidgetItem(" " * indent + f"{entry.path.name}/")
            folder_item.setFlags(Qt.ItemIsEnabled)
            folder_item.setForeground(QColor("#888"))
            app.file_list.addItem(folder_item)
            app.entries[entry.id] = entry

            for name in sorted(os.listdir(path)):
                full = os.path.join(path, name)
                sub_entry = Entry.from_path(full)

                if sub_entry.is_folder:
                    add_folder(full, indent + 4)
                    continue

                if app.filter_mode != FileFilterMode.ALL and not sub_entry.supported:
                    continue

                extension = sub_entry.path.suffix.lower()
                label = f"({extension}) {name}"

                item = QListWidgetItem(" " * (indent + 4) + label)
                item.setData(Qt.UserRole, sub_entry.id)

                if not sub_entry.supported:
                    item.setForeground(QColor("#888"))

                app.file_list.addItem(item)
                app.entries[sub_entry.id] = sub_entry

        for name in sorted(os.listdir(root_path)):
            full = os.path.join(root_path, name)
            entry = Entry.from_path(full)

            if entry.is_folder:
                add_folder(full, 0)
            else:
                item = QListWidgetItem(f"({entry.path.suffix}) {name}")
                item.setData(Qt.UserRole, entry.id)

                if not entry.supported:
                    item.setForeground(QColor("#888"))

                app.file_list.addItem(item)
                app.entries[entry.id] = entry

    # -------------------------
    # Config
    # -------------------------

    def load_last_folder(self) -> Optional[str]:
        if os.path.exists(CONFIG_PATH):
            try:
                with open(CONFIG_PATH, "r") as f:
                    data = yaml.safe_load(f)
                    return data.get("last_folder")
            except Exception:
                pass
        return None

    def save_last_folder(self, folder: str) -> None:
        os.makedirs(CONFIG_DIRECTORY, exist_ok=True)
        with open(CONFIG_PATH, "w") as f:
            yaml.safe_dump({"last_folder": folder}, f)

    # -------------------------
    # Dialogs
    # -------------------------

    def add_file_dialog(self):
        file_path, _ = QFileDialog.getOpenFileName(self.app, "select file to add")
        if not file_path:
            return

        entry = Entry.from_path(file_path)
        self.app.entries[entry.id] = entry
        self.build_file_list(self.app.current_folder)

    def add_folder_dialog(self):
        folder = QFileDialog.getExistingDirectory(self.app, "select data folder")
        if folder:
            self.save_last_folder(folder)
            self.app._load_data_folder(folder, clear_existing=False)

    # -------------------------
    # Filter
    # -------------------------

    def cycle_filter_mode(self):
        app = self.app

        if app.filter_mode == FileFilterMode.ALL:
            app.filter_mode = FileFilterMode.SUPPORTED_WITH_FOLDERS
            app.filter_button.setText("🔍 supported+folders")

        elif app.filter_mode == FileFilterMode.SUPPORTED_WITH_FOLDERS:
            app.filter_mode = FileFilterMode.SUPPORTED_ONLY
            app.filter_button.setText("🔍 supported")

        else:
            app.filter_mode = FileFilterMode.ALL
            app.filter_button.setText("🔍 all")

        current = app.file_list.currentItem()
        current_id = current.data(Qt.UserRole) if current else None

        self.build_file_list(app.current_folder)

        if current_id and current_id in app.entries:
            for i in range(app.file_list.count()):
                item = app.file_list.item(i)
                if item.data(Qt.UserRole) == current_id:
                    app.file_list.setCurrentItem(item)
                    break

        app.apply_highlight()
        app.update_audio_controls_visibility()
