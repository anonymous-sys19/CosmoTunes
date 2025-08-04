from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import QShortcut, QApplication

def setup_shortcuts(app, window):
    toggle = QShortcut(QKeySequence("Ctrl+Alt+M"), window)
    toggle.activated.connect(window.toggle_mini_mode)
    play_pause = QShortcut(QKeySequence("Space"), window)
    play_pause.activated.connect(window.play_pause)
    next_track = QShortcut(QKeySequence("Ctrl+Right"), window)
    next_track.activated.connect(window.next)
    prev_track = QShortcut(QKeySequence("Ctrl+Left"), window)
    prev_track.activated.connect(window.previous)
    shuffle = QShortcut(QKeySequence("Ctrl+S"), window)
    shuffle.activated.connect(window.toggle_shuffle)
    repeat = QShortcut(QKeySequence("Ctrl+R"), window)
    repeat.activated.connect(window.toggle_repeat)