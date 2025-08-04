import os
import json
from PyQt5.QtCore import Qt, QUrl, QPoint, QMimeData, QDataStream, QIODevice
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QSlider, QLineEdit, QListWidget, QFileDialog, QSystemTrayIcon, QMenu, QAction, QToolButton, QFrame, QSplitter, QListWidgetItem
)
from PyQt5.QtGui import QIcon, QPixmap, QDrag # <-- QDrag se importa desde QtGui
from PyQt5.QtMultimedia import QMediaPlayer, QMediaPlaylist, QMediaContent
from datetime import timedelta
import mutagen
import vlc

# Define a custom QListWidget to handle drag operations and include UserRole data
class DraggableListWidget(QListWidget):
    def startDrag(self, supportedActions):
        drag = QDrag(self)
        mime_data = QMimeData()
        
        selected_items = self.selectedItems()
        if not selected_items:
            return

        original_indices_to_drag = []
        for item in selected_items:
            original_index = item.data(Qt.UserRole)
            if original_index is not None:
                original_indices_to_drag.append(original_index)

        # Serialize the list of original indices into custom MIME data as JSON
        mime_data.setData("application/x-cosmotunes-original-indices",
                          json.dumps(original_indices_to_drag).encode('utf-8'))
        
        # Opcional: Incluir un tipo MIME de texto estándar para compatibilidad general (no estrictamente necesario para nuestro caso)
        item_texts = [item.text() for item in selected_items]
        if item_texts:
            mime_data.setText("\n".join(item_texts))

        drag.setMimeData(mime_data)
        # Permitir explícitamente ambas acciones de Copiar y Mover
        drag.exec_(Qt.CopyAction | Qt.MoveAction)

class VideoWindow(QMainWindow):
    def __init__(self, path, position_ms=0):
        super().__init__()
        self.setWindowTitle("Video Player")
        self.setMinimumSize(640, 360)
        self.vlc_instance = vlc.Instance()
        self.vlc_player = self.vlc_instance.media_player_new()
        self.frame = QFrame(self)
        self.setCentralWidget(self.frame)
        self.last_geometry = None
        self._setup_player(path, position_ms)

    def _setup_player(self, path, position_ms=0):
        try:
            self.vlc_player.set_xwindow(int(self.frame.winId()))
            media = self.vlc_instance.media_new(path)
            self.vlc_player.set_media(media)
            self.vlc_player.audio_set_mute(True)  # Siempre mute
            self.vlc_player.play()
            if position_ms > 0:
                self.vlc_player.set_time(position_ms)
        except Exception as e:
            placeholder = QLabel("No se pudo reproducir el video\n" + str(e), self)
            placeholder.setAlignment(Qt.AlignCenter)
            placeholder.setStyleSheet("font-size: 18px; color: #ff5555;")
            self.setCentralWidget(placeholder)

    def change_video(self, path, position_ms=0):
        self.last_geometry = self.saveGeometry()
        self.vlc_player.stop()
        self._setup_player(path, position_ms)
        if self.last_geometry:
            self.restoreGeometry(self.last_geometry)

    def closeEvent(self, event):
        self.vlc_player.stop()
        event.accept()

class MiniPlayer(QMainWindow):
    def __init__(self, parent):
        super().__init__()
        self.parent = parent
        self.setWindowTitle("CosmoTunes Mini")
        self.setFixedSize(300, 80)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setStyleSheet("background-color: #1e1e2e; color: #cdd6f4;")
        self.offset = QPoint()

        central = QWidget()
        self.setCentralWidget(central)
        layout = QHBoxLayout(central)
        layout.setContentsMargins(5, 5, 5, 5)

        self.title_label = QLabel("Selecciona una canción")
        self.title_label.setStyleSheet("font-size: 12px;")
        layout.addWidget(self.title_label)

        self.prev_btn = QPushButton("⏮")
        self.play_btn = QPushButton("▶")
        self.next_btn = QPushButton("⏭")
        self.back_btn = QPushButton("Volver")
        for btn in [self.prev_btn, self.play_btn, self.next_btn, self.back_btn]:
            btn.setFixedSize(30, 30)
        self.prev_btn.clicked.connect(self.parent.previous)
        self.play_btn.clicked.connect(self.parent.play_pause)
        self.next_btn.clicked.connect(self.parent.next)
        self.back_btn.clicked.connect(self.parent.toggle_mini_mode)
        layout.addWidget(self.prev_btn)
        layout.addWidget(self.play_btn)
        layout.addWidget(self.next_btn)
        layout.addWidget(self.back_btn)

    def update_metadata(self, title):
        self.title_label.setText(title)

    def update_play_button(self, playing):
        self.play_btn.setText("⏸" if playing else "▶")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.offset = event.pos()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton:
            self.move(self.pos() + event.pos() - self.offset)

class CosmoTunes(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("CosmoTunes v3")
        self.setMinimumSize(800, 700) # Increased minimum size for a larger feel

        self.media_files = []
        self.metadata_cache = []
        self.automix_files = []
        self.config_file = "config.json"
        self.is_shuffle = False
        self.is_repeat = False
        self.video_window = None
        self.mini_player = None
        self.playlist_visible = True # State for playlist visibility

        self.player = QMediaPlayer()
        self.playlist = QMediaPlaylist()
        self.automix_playlist = QMediaPlaylist()
        self.player.setPlaylist(self.playlist)
        self.player.durationChanged.connect(self.update_duration)
        self.player.positionChanged.connect(self.update_position)
        self.player.stateChanged.connect(self.update_play_button)

        self.load_styles() # Load styles from theme.qss
        self.init_ui()
        self.load_config()
        self.setup_tray()

    def load_styles(self):
        if os.path.exists("styles/theme.qss"):
            with open("styles/theme.qss", "r") as f:
                self.setStyleSheet(f.read())
        else:
            print("Warning: styles/theme.qss not found. Using default styles.")

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(25, 25, 25, 25) # More padding
        main_layout.setSpacing(15) # Increased spacing

        # Main Vertical Splitter: Top section (Player + Automix) and Bottom section (Main Playlist)
        main_vertical_splitter = QSplitter(Qt.Vertical)
        main_layout.addWidget(main_vertical_splitter)

        # --- Fix para evitar colapsar la playlist o el player al redimensionar ---
        # Altura mínima para la playlist (puedes ajustar este valor)
        self.playlist_widget = QWidget()  # Se define antes para usarla aquí
        min_playlist_height = 120
        self.playlist_widget.setMinimumHeight(min_playlist_height)
        # Altura mínima para la parte superior (player+automix)
        min_top_height = 200
        # El splitter horizontal se crea aquí, así que lo configuramos después
        # Top Horizontal Splitter: Player and Automix side-by-side
        top_horizontal_splitter = QSplitter(Qt.Horizontal)
        top_horizontal_splitter.setMinimumHeight(min_top_height)
        
        # Left Section of Top Splitter: Player Controls and Info
        top_player_widget = QWidget()
        top_player_widget.setObjectName("topPlayerWidget") # Object name for QSS styling
        top_player_layout = QVBoxLayout(top_player_widget)
        top_player_layout.setContentsMargins(20, 20, 20, 20) # More padding
        top_player_layout.setSpacing(15) # Increased spacing

        # Top bar with Menu Button and Hide Playlist Button
        topbar = QHBoxLayout()
        topbar.addStretch() # Pushes buttons to the right
        # --- Mostrar cantidad de canciones en la playlist ---
        self.song_count_label = QLabel()
        self.song_count_label.setObjectName("songCountLabel")
        self.song_count_label.setStyleSheet("font-size: 13px; color: #a0a0a0; margin-right: 10px;")
        topbar.addWidget(self.song_count_label)
        self.hide_playlist_btn = QPushButton()
        # --- Icono del sistema para el botón de ocultar playlist ---
        self.hide_playlist_btn.setIcon(QIcon.fromTheme("view-list-symbolic"))
        self.hide_playlist_btn.setText("Ocultar Playlist")
        self.hide_playlist_btn.clicked.connect(self.toggle_playlist_visibility)
        topbar.addWidget(self.hide_playlist_btn)
        menu_btn = QToolButton()
        menu_btn.setIcon(QIcon.fromTheme("open-menu-symbolic"))
        menu_btn.setText("⋮")
        menu_btn.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu()
        menu.addAction(QIcon.fromTheme("folder-music"), "Seleccionar Carpeta", self.select_directory)
        menu.addAction(QIcon.fromTheme("media-playlist-shuffle"), "Aleatorio", self.toggle_shuffle)
        menu.addAction(QIcon.fromTheme("media-playlist-repeat"), "Repetir", self.toggle_repeat)
        menu.addSeparator()
        menu.addAction(QIcon.fromTheme("window-close"), "Ocultar Ventana", self.hide)
        menu.addAction(QIcon.fromTheme("application-exit"), "Salir", self.close)
        menu_btn.setMenu(menu)
        topbar.addWidget(menu_btn)
        top_player_layout.addLayout(topbar)

        # Album Art
        self.album_art = QLabel()
        self.album_art.setFixedSize(250, 250) # Larger fixed size for album art
        self.album_art.setAlignment(Qt.AlignCenter)
        self.album_art.setPixmap(QPixmap("https://via.placeholder.com/250").scaled(250, 250, Qt.KeepAspectRatio, Qt.SmoothTransformation)) # Smooth scaling
        top_player_layout.addWidget(self.album_art, alignment=Qt.AlignCenter)

        # Title and Artist Labels
        self.title_label = QLabel("Selecciona una canción")
        self.title_label.setObjectName("titleLabel") # Object name for QSS
        self.title_label.setAlignment(Qt.AlignCenter)
        # self.title_label.setTextElideMode(Qt.ElideRight) # Added for graceful truncation
        self.title_label.setWordWrap(False)
        self.title_label.setStyleSheet("QLabel { max-width: 300px; text-overflow: ellipsis; overflow: hidden; white-space: nowrap; }")
        self.artist_label = QLabel("Artista desconocido")
        self.artist_label.setObjectName("artistLabel") # Object name for QSS
        self.artist_label.setAlignment(Qt.AlignCenter)
        # self.artist_label.setTextElideMode(Qt.ElideRight) # Added for graceful truncation
        self.artist_label.setWordWrap(False)
        self.artist_label.setStyleSheet("QLabel { max-width: 300px; text-overflow: ellipsis; overflow: hidden; white-space: nowrap; }")
        top_player_layout.addWidget(self.title_label)
        top_player_layout.addWidget(self.artist_label)

        # Progress Slider
        self.progress = QSlider(Qt.Horizontal)
        self.progress.setObjectName("progressBar") # Object name for QSS
        self.progress.sliderMoved.connect(self.set_position)
        top_player_layout.addWidget(self.progress)

        # Time Labels
        time_row = QHBoxLayout()
        self.current_time = QLabel("0:00")
        self.current_time.setObjectName("currentTimeLabel") # Object name for QSS
        self.duration = QLabel("0:00")
        self.duration.setObjectName("durationLabel") # Object name for QSS
        time_row.addWidget(self.current_time)
        time_row.addStretch()
        time_row.addWidget(self.duration)
        top_player_layout.addLayout(time_row)

        # Control Buttons (Previous, Play/Pause, Next, Shuffle, Repeat, Video)
        controls = QHBoxLayout()
        controls.addStretch() # Centered buttons
        self.prev_btn = QPushButton("⏮")
        self.play_btn = QPushButton("▶")
        self.next_btn = QPushButton("⏭")
        self.shuffle_btn = QPushButton("🔀")
        self.repeat_btn = QPushButton("🔁")
        # --- Botón Ver Video integrado ---
        self.video_btn = QToolButton() # Changed to QToolButton
        self.video_btn.setIcon(QIcon.fromTheme("video-x-generic")) # Use a video icon
        self.video_btn.clicked.connect(self.play_video)
        self.video_btn.setVisible(False)

        # Set consistent sizes for control buttons
        btn_size = 55 # Adjusted size for larger buttons
        play_btn_size = 70 # Slightly larger for play/pause
        self.prev_btn.setFixedSize(btn_size, btn_size)
        self.play_btn.setFixedSize(play_btn_size, play_btn_size)
        self.next_btn.setFixedSize(btn_size, btn_size)
        self.shuffle_btn.setFixedSize(btn_size, btn_size)
        self.repeat_btn.setFixedSize(btn_size, btn_size)
        self.video_btn.setFixedSize(btn_size, btn_size) # Consistent size for video button

        # Connect signals
        self.prev_btn.clicked.connect(self.previous)
        self.play_btn.clicked.connect(self.play_pause)
        self.next_btn.clicked.connect(self.next)
        self.shuffle_btn.clicked.connect(self.toggle_shuffle)
        self.repeat_btn.clicked.connect(self.toggle_repeat)

        controls.addWidget(self.prev_btn)
        controls.addWidget(self.play_btn)
        controls.addWidget(self.next_btn)
        controls.addWidget(self.shuffle_btn)
        controls.addWidget(self.repeat_btn)
        controls.addWidget(self.video_btn) # Add video button to controls
        controls.addStretch() # Centered buttons
        top_player_layout.addLayout(controls)

        # Volume Slider
        volume_layout = QVBoxLayout()
        volume_label = QLabel("Volumen")
        volume_label.setObjectName("volumeLabel") # Object name for QSS
        volume_layout.addWidget(volume_label)
        self.volume = QSlider(Qt.Horizontal)
        self.volume.setObjectName("volumeSlider") # Object name for QSS
        self.volume.setRange(0, 100)
        self.volume.setValue(80)
        self.volume.valueChanged.connect(self.player.setVolume)
        volume_layout.addWidget(self.volume)
        top_player_layout.addLayout(volume_layout)

        # Add player widget to the left of the top horizontal splitter
        top_horizontal_splitter.addWidget(top_player_widget)

        # Right Section of Top Splitter: Automix / Queue
        self.automix_widget = QWidget()
        self.automix_widget.setObjectName("automixWidget") # Object name for QSS
        automix_layout = QVBoxLayout(self.automix_widget)
        automix_layout.setContentsMargins(20, 20, 20, 20) # Match player padding
        automix_label = QLabel("Automix / Cola")
        automix_label.setObjectName("automixLabel") # Object name for QSS
        automix_layout.addWidget(automix_label)
        # --- Botón para limpiar Automix ---
        automix_topbar = QHBoxLayout()
        self.clear_automix_btn = QPushButton("Limpiar Automix")
        self.clear_automix_btn.clicked.connect(self.clear_automix)
        automix_topbar.addWidget(self.clear_automix_btn)
        automix_topbar.addStretch()
        automix_layout.addLayout(automix_topbar)

        self.automix_list = QListWidget() # Keep as QListWidget for automix
        self.automix_list.setObjectName("automixListWidget") # Object name for QSS
        self.automix_list.setAcceptDrops(True)
        self.automix_list.setDragEnabled(True) # Allow dragging items out of automix
        self.automix_list.setDefaultDropAction(Qt.MoveAction)
        self.automix_list.setDragDropMode(QListWidget.InternalMove)  # Permite reordenar
        self.automix_list.itemDoubleClicked.connect(self.play_automix_selected)
        self.automix_list.dragEnterEvent = self.automix_drag_enter
        self.automix_list.dropEvent = self.automix_drop
        self.automix_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.automix_list.customContextMenuRequested.connect(self.show_automix_context_menu)
        self.automix_list.keyPressEvent = self.automix_key_press_event # Custom key press handler

        self.automix_placeholder = QLabel("Arrastra canciones aquí para añadir al Automix")
        self.automix_placeholder.setObjectName("automixPlaceholder") # Object name for QSS
        self.automix_placeholder.setAlignment(Qt.AlignCenter)
        automix_layout.addWidget(self.automix_list)
        automix_layout.addWidget(self.automix_placeholder)
        
        # Add automix widget to the right of the top horizontal splitter
        top_horizontal_splitter.addWidget(self.automix_widget)

        # Set stretch factors for the top horizontal splitter (Player vs Automix)
        top_horizontal_splitter.setStretchFactor(0, 1) # Player section gets 1 part
        top_horizontal_splitter.setStretchFactor(1, 1) # Automix section gets 1 part (equal width)
        top_horizontal_splitter.setCollapsible(0, False) # Prevent collapsing
        top_horizontal_splitter.setCollapsible(1, False) # Prevent collapsing

        # Add the top horizontal splitter to the main vertical splitter
        main_vertical_splitter.addWidget(top_horizontal_splitter)

        # Bottom Section: Main Playlist
        # self.playlist_widget is already defined and its min height set above
        self.playlist_widget.setObjectName("playlistContainerWidget") # Object name for QSS
        playlist_layout = QVBoxLayout(self.playlist_widget)
        playlist_layout.setContentsMargins(20, 20, 20, 20) # Padding
        
        playlist_search_layout = QHBoxLayout()
        playlist_label = QLabel("Lista de Reproducción")
        playlist_label.setObjectName("playlistLabel") # Object name for QSS
        playlist_search_layout.addWidget(playlist_label)
        
        self.search = QLineEdit()
        self.search.setPlaceholderText("Buscar canción, artista o álbum...") # More descriptive placeholder
        self.search.setObjectName("searchLineEdit") # Object name for QSS
        self.search.textChanged.connect(self.filter_playlist)
        playlist_search_layout.addWidget(self.search)
        
        playlist_layout.addLayout(playlist_search_layout)

        # Use the custom DraggableListWidget for the main playlist
        self.list_widget = DraggableListWidget() # IMPORTANT: Use DraggableListWidget here
        self.list_widget.setObjectName("mainPlaylistWidget") # Object name for QSS
        self.list_widget.setAcceptDrops(False) # Main playlist won't accept drops from outside
        self.list_widget.setDragEnabled(True) # <-- Permitir arrastrar canciones al automix
        self.list_widget.itemDoubleClicked.connect(self.play_selected)
        playlist_layout.addWidget(self.list_widget)
        
        # Add the main playlist widget to the main vertical splitter
        main_vertical_splitter.addWidget(self.playlist_widget)
        
        # Set stretch factors for the main vertical splitter (Top section vs Main Playlist)
        main_vertical_splitter.setStretchFactor(0, 1) # Top section (Player+Automix) gets 1 part
        main_vertical_splitter.setStretchFactor(1, 2) # Main Playlist gets 2 parts (more space by default)
        # --- Evitar colapsar completamente cualquier panel ---
        main_vertical_splitter.setCollapsible(0, False)
        main_vertical_splitter.setCollapsible(1, False)

        # Initial visibility of the playlist
        self.playlist_widget.setVisible(self.playlist_visible)


    def toggle_playlist_visibility(self):
        self.playlist_visible = not self.playlist_visible
        self.playlist_widget.setVisible(self.playlist_visible)
        self.hide_playlist_btn.setText("Ocultar Playlist" if self.playlist_visible else "Mostrar Playlist")

    def remove_selected_automix_items(self):
        selected_items = self.automix_list.selectedItems()
        if not selected_items:
            return
        # Eliminar de automix_playlist, automix_files y automix_list
        for item in reversed(selected_items):
            row = self.automix_list.row(item)
            if row < self.automix_playlist.mediaCount():
                self.automix_playlist.removeMedia(row)
            if 0 <= row < len(self.automix_files):
                del self.automix_files[row]
            self.automix_list.takeItem(row)
        self.update_automix_visibility()

    def show_automix_context_menu(self, position):
        menu = QMenu()
        remove_action = menu.addAction("Remover de Automix")
        action = menu.exec_(self.automix_list.mapToGlobal(position))
        if action == remove_action:
            self.remove_selected_automix_items()

    def automix_key_press_event(self, event):
        if event.key() == Qt.Key_Delete:
            self.remove_selected_automix_items()
            event.accept() # Accept the event to prevent further processing
        else:
            QListWidget.keyPressEvent(self.automix_list, event)

    # --- Existing methods (rest of the class) ---
    def setup_tray(self):
        self.tray = QSystemTrayIcon(QIcon.fromTheme("audio-x-generic", QIcon("assets/icon.png")))
        menu = QMenu()
        show_action = QAction("Mostrar", self)
        show_action.triggered.connect(self.show)
        hide_action = QAction("Ocultar", self)
        hide_action.triggered.connect(self.hide)
        quit_action = QAction("Salir", self)
        quit_action.triggered.connect(self.close)
        menu.addAction(show_action)
        menu.addAction(hide_action)
        menu.addAction(quit_action)
        self.tray.setContextMenu(menu)
        self.tray.show()

    def toggle_mini_mode(self):
        if not self.mini_player:
            self.mini_player = MiniPlayer(self)
        if self.isVisible():
            self.hide()
            self.mini_player.show()
            self.mini_player.update_metadata(self.title_label.text())
            self.mini_player.update_play_button(self.player.state() == QMediaPlayer.PlayingState)
        else:
            self.show()
            self.mini_player.hide()

    def select_directory(self):
        folder = QFileDialog.getExistingDirectory(self, "Seleccionar carpeta")
        if folder and folder not in self.get_directories():
            self.save_directory(folder)
            self.scan_directories()

    def get_directories(self):
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    content = f.read().strip()
                    if not content:
                        return []
                    data = json.loads(content)
                    return data.get("directories", [])
            except json.JSONDecodeError:
                return []
        return []

    def save_directory(self, new_path):
        data = {"directories": self.get_directories() + [new_path]}
        with open(self.config_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False)

    def load_config(self):
        dirs = self.get_directories()
        if dirs:
            self.scan_directories()

    def scan_directories(self):
        self.media_files = []
        self.metadata_cache = []
        self.playlist.clear()
        self.list_widget.clear()

        formats = ('.mp3', '.wav', '.flac', '.ogg', '.mp4', '.avi', '.mkv')
        for folder in self.get_directories():
            for root, _, files in os.walk(folder):
                for file in files:
                    if file.lower().endswith(formats):
                        path = os.path.join(root, file)
                        self.media_files.append(path)
                        try:
                            meta = mutagen.File(path, easy=True)
                            title = meta.get("title", [os.path.basename(path)])[0]
                            artist = meta.get("artist", ["Desconocido"])[0]
                            cover = meta.get('APIC:', None)
                            cover_data = cover.data if cover else None
                            duration = mutagen.File(path).info.length
                            duration_str = str(timedelta(seconds=int(duration)))
                            if duration_str.startswith("0:"):
                                duration_str = duration_str[2:]
                            self.metadata_cache.append({
                                "path": path,
                                "title": title,
                                "artist": artist,
                                "cover": cover_data,
                                "duration": duration_str
                            })
                        except Exception as e:
                            print(f"Error reading metadata for {path}: {e}")
                            self.metadata_cache.append({
                                "path": path,
                                "title": os.path.basename(path),
                                "artist": "Desconocido",
                                "cover": None, # Set to None for consistency
                                "duration": "0:00"
                            })
                        self.playlist.addMedia(QMediaContent(QUrl.fromLocalFile(path)))
        self.update_playlist()
        self.update_automix_visibility()

    def update_playlist(self):
        self.list_widget.clear()
        video_exts = ('.mp4', '.avi', '.mkv')
        video_icon = QIcon.fromTheme("video-x-generic")
        music_icon = QIcon.fromTheme("audio-x-generic")
        for i, meta in enumerate(self.metadata_cache):
            item = QListWidgetItem(f"{meta['title']} - {meta['artist']} ({meta['duration']})")
            item.setData(Qt.UserRole, i)
            if meta["path"].lower().endswith(video_exts):
                item.setIcon(video_icon)
            else:
                item.setIcon(music_icon)
            self.list_widget.addItem(item)
        # --- Actualizar contador de canciones ---
        self.song_count_label.setText(f"{self.list_widget.count()} canciones")

    def update_automix_visibility(self):
        self.automix_placeholder.setVisible(self.automix_list.count() == 0)

    def automix_drag_enter(self, event):
        # print(f"automix_drag_enter: Mime data has 'application/x-cosmotunes-original-indices': {event.mimeData().hasFormat('application/x-cosmotunes-original-indices')}")
        # print(f"automix_drag_enter: Mime data hasUrls: {event.mimeData().hasUrls()}")
        # print(f"automix_drag_enter: All formats: {event.mimeData().formats()}")
        # Accept if our custom MIME type or standard file paths are dragged
        if event.mimeData().hasFormat("application/x-cosmotunes-original-indices") or event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def automix_drop(self, event):
        # print(f"automix_drop: Attempting to drop. Mime data formats: {event.mimeData().formats()}")
        # Check for our custom MIME type first (from our DraggableListWidget)
        if event.mimeData().hasFormat("application/x-cosmotunes-original-indices"):
            try:
                json_data = event.mimeData().data("application/x-cosmotunes-original-indices").data().decode('utf-8')
                dropped_indices = json.loads(json_data)
                for original_index in dropped_indices:
                    if 0 <= original_index < len(self.metadata_cache):
                        meta = self.metadata_cache[original_index]
                        # Evitar duplicados en automix_files
                        if meta["path"] not in self.automix_files:
                            self.automix_files.append(meta["path"])
                            self.automix_list.addItem(f"{meta['title']} - {meta['artist']} ({meta['duration']})")
                            self.automix_list.item(self.automix_list.count() - 1).setData(Qt.UserRole, original_index)
                            self.automix_playlist.addMedia(QMediaContent(QUrl.fromLocalFile(meta["path"])))
                self.update_automix_visibility()
                event.acceptProposedAction()
            except Exception as e:
                print(f"Error processing custom MIME data drop: {e}")
                event.ignore()
        elif event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.isLocalFile():
                    path = url.toLocalFile()
                    if any(path.lower().endswith(ext) for ext in ('.mp3', '.wav', '.flac', '.ogg', '.mp4', '.avi', '.mkv')):
                        try:
                            original_index = next((i for i, m in enumerate(self.metadata_cache) if m["path"] == path), None)
                            if original_index is None:
                                new_index = len(self.metadata_cache)
                                self.media_files.append(path)
                                meta_file = mutagen.File(path, easy=True)
                                title = meta_file.get("title", [os.path.basename(path)])[0]
                                artist = meta_file.get("artist", ["Desconocido"])[0]
                                duration = mutagen.File(path).info.length
                                duration_str = str(timedelta(seconds=int(duration)))
                                if duration_str.startswith("0:"):
                                    duration_str = duration_str[2:]
                                self.metadata_cache.append({
                                    "path": path,
                                    "title": title,
                                    "artist": artist,
                                    "cover": None,
                                    "duration": duration_str
                                })
                                self.playlist.addMedia(QMediaContent(QUrl.fromLocalFile(path)))
                                self.list_widget.addItem(f"{title} - {artist} ({duration_str})")
                                self.list_widget.item(self.list_widget.count() - 1).setData(Qt.UserRole, new_index)
                                original_index = new_index
                            if original_index is not None:
                                meta = self.metadata_cache[original_index]
                                if meta["path"] not in self.automix_files:
                                    self.automix_files.append(meta["path"])
                                    self.automix_list.addItem(f"{meta['title']} - {meta['artist']} ({meta['duration']})")
                                    self.automix_list.item(self.automix_list.count() - 1).setData(Qt.UserRole, original_index)
                                    self.automix_playlist.addMedia(QMediaContent(QUrl.fromLocalFile(meta["path"])))
                        except Exception as e:
                            print(f"Error processing dropped file {path}: {e}")
            self.update_automix_visibility()
            event.acceptProposedAction()
        else:
            event.ignore()

    def play_selected(self, item):
        self.player.setPlaylist(self.playlist)
        index = item.data(Qt.UserRole)
        self.playlist.setCurrentIndex(index)
        self.player.play()
        self.play_btn.setText("⏸")
        self.update_metadata(index)
        is_video = self.media_files[index].lower().endswith((".mp4", ".avi", ".mkv"))
        self.video_btn.setVisible(is_video)
        # Si hay video_window abierta y la pista es video, cambiar el video y sincronizar
        if is_video and self.video_window:
            position_ms = self.player.position() if hasattr(self.player, 'position') else 0
            self.video_window.change_video(self.media_files[index], position_ms)
            self.video_window.show()
        # Si hay video_window abierta y la pista es audio, NO cerrar la ventana, solo dejarla como está
        if not is_video and self.video_window:
            pass  # No cerrar la ventana, la carátula/preview queda visible
        if self.mini_player:
            self.mini_player.update_metadata(self.title_label.text())
            self.mini_player.update_play_button(True)

    def play_automix_selected(self, item):
        self.player.setPlaylist(self.automix_playlist)
        index_in_automix_list = self.automix_list.row(item)
        self.automix_playlist.setCurrentIndex(index_in_automix_list)
        self.player.play()
        self.play_btn.setText("⏸")
        original_index_from_user_role = item.data(Qt.UserRole)
        self.update_metadata(original_index_from_user_role)
        is_video = self.media_files[original_index_from_user_role].lower().endswith((".mp4", ".avi", ".mkv"))
        self.video_btn.setVisible(is_video)
        # Si hay video_window abierta y la pista es video, cambiar el video y sincronizar
        if is_video and self.video_window:
            position_ms = self.player.position() if hasattr(self.player, 'position') else 0
            self.video_window.change_video(self.media_files[original_index_from_user_role], position_ms)
            self.video_window.show()
        # Si hay video_window abierta y la pista es audio, NO cerrar la ventana
        if not is_video and self.video_window:
            pass
        if self.mini_player:
            self.mini_player.update_metadata(self.title_label.text())
            self.mini_player.update_play_button(True)
        self.highlight_automix_current()

    def next(self):
        current_playlist = self.player.playlist()
        if current_playlist == self.automix_playlist:
            current_playlist.next()
            if current_playlist.currentIndex() != -1: # Check if there's a valid next item
                original_index = self.automix_list.item(current_playlist.currentIndex()).data(Qt.UserRole)
                self.update_metadata(original_index)
                self.highlight_automix_current()
        else:
            current_playlist.next()
            if current_playlist.currentIndex() != -1: # Check if there's a valid next item
                self.update_metadata(current_playlist.currentIndex())
        self.player.play()
        self.play_btn.setText("⏸")
        if self.mini_player:
            self.mini_player.update_metadata(self.title_label.text())
            self.mini_player.update_play_button(True)

    def previous(self):
        current_playlist = self.player.playlist()
        if current_playlist == self.automix_playlist:
            current_playlist.previous()
            if current_playlist.currentIndex() != -1: # Check if there's a valid next item
                original_index = self.automix_list.item(current_playlist.currentIndex()).data(Qt.UserRole)
                self.update_metadata(original_index)
                self.highlight_automix_current()
        else:
            current_playlist.previous()
            if current_playlist.currentIndex() != -1: # Check if there's a valid next item
                self.update_metadata(current_playlist.currentIndex())
        self.player.play()
        self.play_btn.setText("⏸")
        if self.mini_player:
            self.mini_player.update_metadata(self.title_label.text())
            self.mini_player.update_play_button(True)

    def highlight_automix_current(self):
        # Resalta la canción actual en Automix
        for i in range(self.automix_list.count()):
            item = self.automix_list.item(i)
            if i == self.automix_playlist.currentIndex():
                item.setBackground(Qt.yellow)
            else:
                item.setBackground(Qt.transparent)

    def clear_automix(self):
        self.automix_list.clear()
        self.automix_files.clear()
        self.automix_playlist.clear()
        self.update_automix_visibility()

    def toggle_shuffle(self):
        self.is_shuffle = not self.is_shuffle
        current_playlist = self.player.playlist()
        if current_playlist == self.automix_playlist:
            self.automix_playlist.setPlaybackMode(QMediaPlaylist.Random if self.is_shuffle else QMediaPlaylist.Sequential)
        else:
            self.playlist.setPlaybackMode(QMediaPlaylist.Random if self.is_shuffle else QMediaPlaylist.Sequential)
        self.shuffle_btn.setProperty("active", self.is_shuffle)
        self.shuffle_btn.style().polish(self.shuffle_btn)

    def toggle_repeat(self):
        self.is_repeat = not self.is_repeat
        current_playlist = self.player.playlist()
        if self.is_repeat:
            current_playlist.setPlaybackMode(QMediaPlaylist.CurrentItemInLoop)
        else:
            current_playlist.setPlaybackMode(QMediaPlaylist.Random if self.is_shuffle else QMediaPlaylist.Sequential)
        self.repeat_btn.setProperty("active", self.is_repeat)
        self.repeat_btn.style().polish(self.repeat_btn)

    def update_duration(self, dur):
        self.progress.setRange(0, dur // 1000)
        self.duration.setText(str(timedelta(seconds=dur // 1000)))

    def update_position(self, pos):
        self.progress.setValue(pos // 1000)
        self.current_time.setText(str(timedelta(seconds=pos // 1000)))

    def set_position(self, value):
        self.player.setPosition(value * 1000)

    def update_play_button(self, state):
        self.play_btn.setText("⏸" if state == QMediaPlayer.PlayingState else "▶")
        if self.mini_player:
            self.mini_player.update_play_button(state == QMediaPlayer.PlayingState)

    def filter_playlist(self):
        text = self.search.text().lower()
        self.list_widget.clear()
        count = 0
        video_exts = ('.mp4', '.avi', '.mkv')
        video_icon = QIcon.fromTheme("video-x-generic")
        music_icon = QIcon.fromTheme("audio-x-generic")
        for i, meta in enumerate(self.metadata_cache):
            if text in meta["title"].lower() or text in meta["artist"].lower() or text in meta["duration"].lower():
                item = QListWidgetItem(f"{meta['title']} - {meta['artist']} ({meta['duration']})")
                item.setData(Qt.UserRole, i)
                if meta["path"].lower().endswith(video_exts):
                    item.setIcon(video_icon)
                else:
                    item.setIcon(music_icon)
                self.list_widget.addItem(item)
                count += 1
        # --- Actualizar contador de canciones filtradas ---
        self.song_count_label.setText(f"{count} canciones")

    def update_metadata(self, index):
        if 0 <= index < len(self.media_files): # Added bounds check
            meta = self.metadata_cache[index]
            self.title_label.setText(meta["title"])
            self.artist_label.setText(meta["artist"])
            if meta.get("cover"): # Use .get() for safety
                pixmap = QPixmap()
                pixmap.loadFromData(meta["cover"])
                self.album_art.setPixmap(pixmap.scaled(self.album_art.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
            else:
                self.album_art.setPixmap(QPixmap("https://via.placeholder.com/250").scaled(self.album_art.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
            self.video_btn.setVisible(self.media_files[index].lower().endswith(('.mp4', '.avi', '.mkv')))
            if self.mini_player:
                self.mini_player.update_metadata(meta["title"])
        else: # Reset metadata if no valid index
            self.title_label.setText("Selecciona una canción")
            self.artist_label.setText("Artista desconocido")
            self.album_art.setPixmap(QPixmap("https://via.placeholder.com/250").scaled(self.album_art.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
            self.video_btn.setVisible(False)
            if self.mini_player:
                self.mini_player.update_metadata("Selecciona una canción")


    def play_video(self):
        current_index_in_player_playlist = self.player.playlist().currentIndex()
        if self.player.playlist() == self.automix_playlist:
            # If playing from automix, get the original index from the automix_list item's UserRole
            if 0 <= current_index_in_player_playlist < self.automix_list.count():
                index = self.automix_list.item(current_index_in_player_playlist).data(Qt.UserRole)
            else:
                index = -1 # No valid item
        else:
            # If playing from main playlist, the playlist index is the original index
            index = current_index_in_player_playlist

        if 0 <= index < len(self.media_files):
            path = self.media_files[index]
            if path.lower().endswith((".mp4", ".avi", ".mkv")):
                # Obtener la posición actual del audio para sincronizar el video
                position_ms = self.player.position() if hasattr(self.player, 'position') else 0
                if self.video_window:
                    self.video_window.change_video(path, position_ms)
                    self.video_window.show()
                else:
                    self.video_window = VideoWindow(path, position_ms)
                    self.video_window.showMaximized()
            else:
                if self.video_window:
                    self.video_window.close()
                    self.video_window = None

    def play_pause(self):
        if self.player.state() == QMediaPlayer.PlayingState:
            self.player.pause()
            self.play_btn.setText("▶")
            if self.mini_player:
                self.mini_player.update_play_button(False)
            # --- Si hay video_window abierta, también pausar el video (preview) ---
            if self.video_window:
                self.video_window.vlc_player.pause()
        else:
            self.player.play()
            self.play_btn.setText("⏸")
            if self.mini_player:
                self.mini_player.update_play_button(True)
            # --- Si hay video_window abierta, también reanudar el video (preview) ---
            if self.video_window:
                self.video_window.vlc_player.play()