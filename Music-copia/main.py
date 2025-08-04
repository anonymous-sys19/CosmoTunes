import sys
from PyQt5.QtWidgets import QApplication
from ui_main import CosmoTunes
from shortcuts import setup_shortcuts

if __name__ == "__main__":
    app = QApplication(sys.argv)
    player = CosmoTunes()
    player.showMaximized()
    setup_shortcuts(app, player)
    sys.exit(app.exec_())

