import sys

from PySide6.QtWidgets import QApplication

from .ui.app import AlignerApp


def print_pyramid():
    PURPLE = "\033[35m"
    BLUE = "\033[36m"
    YELLOW = "\033[33m"
    RESET = "\033[0m"
    BOLD = "\033[1m"

    lines = [
        (YELLOW, "                    aligner     "),
        (PURPLE, "               ▓▓▓▓   ▓▓▓▓▓▓▓▓  "),
        (BLUE, "            ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓    "),
        (BLUE, "                                "),
    ]

    print()
    for color, text in lines:
        print(color + BOLD + text + RESET)
    print()


def main():
    print_pyramid()
    app = QApplication(sys.argv)
    win = AlignerApp()
    win.show()
    sys.exit(app.exec())
