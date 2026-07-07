import socket
from datetime import datetime

from batalha_naval.config import BOARD_SIZE, HOST, PORT, SHIP_SIZES
from batalha_naval.game import (
    CLIENT_HIT,
    CLIENT_MISS,
    CLIENT_SHIP,
    CLIENT_SUNK,
    EMPTY,
    RESULT_MISS,
    RESULT_HIT,
    RESULT_SUNK,
    build_ship_cells,
    coord_to_text,
    create_board,
    normalize_direction,
    parse_coordinate,
    result_to_client_mark,
    translate_result,
)
from batalha_naval.protocol import (
    CMD_ATTACK,
    CMD_ERROR,
    CMD_GAME_OVER,
    CMD_INCOMING,
    CMD_INFO,
    CMD_PLACE,
    CMD_PLACED,
    CMD_SHOT_RESULT,
    CMD_START,
    CMD_WAIT,
    CMD_WELCOME,
    CMD_YOUR_TURN,
    GAME_LOSE,
    GAME_OPPONENT_LEFT,
    GAME_WIN,
    build_message,
    parse_message,
)

try:
    from PySide6.QtCore import QThread, Qt, Signal
    from PySide6.QtWidgets import (
        QApplication,
        QButtonGroup,
        QFrame,
        QGridLayout,
        QHBoxLayout,
        QLabel,
        QLineEdit,
        QMessageBox,
        QPlainTextEdit,
        QPushButton,
        QSizePolicy,
        QToolButton,
        QVBoxLayout,
        QWidget,
    )
except ImportError as error:
    raise SystemExit("PySide6 nao encontrado. Rode: pip install -r requirements.txt") from error


APP_BG = "#081120"
APP_BG_ALT = "#14213d"
CARD_BG = "#f8fbff"
CARD_BG_SOFT = "#f2f7fc"
CARD_EDGE = "#d6e2ef"
TEXT_PRIMARY = "#0f172a"
TEXT_MUTED = "#526277"
ACCENT = "#0f766e"
ACCENT_DARK = "#115e59"
DANGER = "#dc2626"
DANGER_DARK = "#991b1b"
INPUT_BG = "#ffffff"
INPUT_EDGE = "#a8bbd1"
LOG_BG = "#0b1220"

BADGE_STYLES = {
    "neutral": ("#e2e8f0", "#334155"),
    "accent": ("#bfdbfe", "#1d4ed8"),
    "success": ("#bbf7d0", "#166534"),
    "warning": ("#fde68a", "#92400e"),
    "danger": ("#fecaca", "#991b1b"),
}

STATUS_STYLES = {
    "neutral": ("#e2e8f0", "#0f172a", "#475569"),
    "accent": ("#dbeafe", "#1d4ed8", "#1e3a8a"),
    "success": ("#dcfce7", "#166534", "#166534"),
    "warning": ("#fef3c7", "#92400e", "#92400e"),
    "danger": ("#fee2e2", "#991b1b", "#991b1b"),
}

BOARD_FOCUS_STYLES = {
    "neutral": (CARD_EDGE, TEXT_PRIMARY, TEXT_MUTED),
    "warning": ("#f59e0b", "#92400e", "#92400e"),
    "success": ("#22c55e", "#166534", "#166534"),
}

OWN_COLORS = {
    EMPTY: "#d9edf8",
    CLIENT_SHIP: "#5b6f86",
    CLIENT_HIT: "#dc2626",
    CLIENT_MISS: "#f7fbff",
    CLIENT_SUNK: "#7f1d1d",
}

TARGET_COLORS = {
    EMPTY: "#2b456f",
    CLIENT_HIT: "#dc2626",
    CLIENT_MISS: "#f7fbff",
    CLIENT_SUNK: "#7f1d1d",
}

PREVIEW_VALID_BG = "#a7f3d0"
PREVIEW_INVALID_BG = "#fecaca"
TARGET_HOVER_BG = "#93c5fd"
CELL_SIZE = 46

CHOICE_BUTTON_STYLE = f"""
QPushButton {{
    background-color: {CARD_BG_SOFT};
    color: {TEXT_PRIMARY};
    border: 1px solid {CARD_EDGE};
    border-radius: 12px;
    padding: 7px 12px;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton:hover {{
    border-color: #94a3b8;
    background-color: #eef4fb;
}}
QPushButton:checked {{
    background-color: #ccfbf1;
    border-color: {ACCENT};
    color: {ACCENT_DARK};
}}
QPushButton:disabled {{
    background-color: #f1f5f9;
    color: #94a3b8;
    border-color: #e2e8f0;
}}
"""


class ServerListener(QThread):
    line_received = Signal(str)
    disconnected = Signal(str)

    def __init__(self, reader) -> None:
        super().__init__()
        self._reader = reader

    def run(self) -> None:
        try:
            while not self.isInterruptionRequested():
                line = self._reader.readline()
                if line == "":
                    if not self.isInterruptionRequested():
                        self.disconnected.emit("Conexao encerrada pelo servidor.")
                    return

                line = line.strip()
                if line:
                    self.line_received.emit(line)
        except (OSError, ValueError) as error:
            if not self.isInterruptionRequested():
                self.disconnected.emit(f"Erro de conexao: {error}")


class BoardCellButton(QToolButton):
    def __init__(self, row: int, col: int, click_handler, enter_handler, leave_handler) -> None:
        super().__init__()
        self.row = row
        self.col = col
        self._enter_handler = enter_handler
        self._leave_handler = leave_handler

        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setText("")
        self.setFixedSize(CELL_SIZE, CELL_SIZE)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.clicked.connect(lambda: click_handler(self.row, self.col))

    def enterEvent(self, event) -> None:
        if self.isEnabled():
            self._enter_handler(self.row, self.col)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._leave_handler()
        super().leaveEvent(event)


class BattleshipGUIClient(QWidget):
    def __init__(self, host: str = HOST, port: int = PORT) -> None:
        super().__init__()
        self.setObjectName("appRoot")
        self.setWindowTitle("Batalha Naval - Cliente Grafico")
        self.setMinimumSize(1060, 800)
        self.resize(1120, 820)
        self.setStyleSheet(
            f"QWidget#appRoot {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {APP_BG}, stop:1 {APP_BG_ALT}); font-family: 'Segoe UI'; }}"
        )

        self.host = host
        self.port = port

        self.board_size = BOARD_SIZE
        self.own_board = create_board(self.board_size)
        self.shots_board = create_board(self.board_size)
        self.own_ships: list[set[tuple[int, int]]] = []
        self.enemy_ships_remaining = len(SHIP_SIZES)
        self.own_buttons: list[list[BoardCellButton]] = []
        self.target_buttons: list[list[BoardCellButton]] = []

        self.sock: socket.socket | None = None
        self.reader = None
        self.writer = None
        self.listener: ServerListener | None = None

        self.connected = False
        self.game_over = False
        self.is_my_turn = False
        self.current_ship_size: int | None = None
        self.hover_own_cell: tuple[int, int] | None = None
        self.hover_target_cell: tuple[int, int] | None = None

        self.orientation = "H"
        self.direction = "D"

        self._build_layout()
        self._build_boards(self.board_size)
        self._set_connection_state("Desconectado", "neutral")
        self._set_phase("Offline", "neutral")
        self._set_status("Pronto", "Clique em Conectar.", "neutral", log=False)
        self._set_board_focus(self.own_panel, self.own_title_label, self.own_subtitle_label, "neutral")
        self._set_board_focus(self.target_panel, self.target_title_label, self.target_subtitle_label, "neutral")
        self._sync_direction_selection()
        self._sync_connection_controls()
        self._update_scoreboard()
        self._refresh_boards()

    def _build_layout(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(14)

        header_layout = QVBoxLayout()
        header_layout.setSpacing(4)

        title_label = QLabel("Batalha Naval")
        title_label.setStyleSheet("color: #f8fafc; font-size: 28px; font-weight: 700;")
        header_layout.addWidget(title_label)

        subtitle_label = QLabel("Cliente grafico em PySide6 com tabuleiro compacto.")
        subtitle_label.setStyleSheet("color: #cbd5e1; font-size: 13px;")
        header_layout.addWidget(subtitle_label)
        root.addLayout(header_layout)

        self.toolbar_card = QFrame()
        self._style_card(self.toolbar_card, background=CARD_BG_SOFT)
        toolbar_layout = QHBoxLayout(self.toolbar_card)
        toolbar_layout.setContentsMargins(16, 14, 16, 14)
        toolbar_layout.setSpacing(14)

        network_layout = QHBoxLayout()
        network_layout.setSpacing(8)

        network_layout.addWidget(self._mini_label("Host"))
        self.host_input = QLineEdit(self.host)
        self.host_input.setFixedWidth(140)
        self._style_input(self.host_input)
        network_layout.addWidget(self.host_input)

        network_layout.addWidget(self._mini_label("Porta"))
        self.port_input = QLineEdit(str(self.port))
        self.port_input.setFixedWidth(84)
        self._style_input(self.port_input)
        network_layout.addWidget(self.port_input)

        self.connection_button = QPushButton("Conectar")
        self.connection_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.connection_button.clicked.connect(self._handle_connection_button)
        toolbar_layout.addLayout(network_layout)
        toolbar_layout.addWidget(self.connection_button)

        self.new_match_button = QPushButton("Nova partida")
        self.new_match_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.new_match_button.clicked.connect(self._handle_new_match_button)
        toolbar_layout.addWidget(self.new_match_button)
        toolbar_layout.addStretch(1)

        session_layout = QHBoxLayout()
        session_layout.setSpacing(10)

        self.player_label = QLabel("Aguardando")
        self.player_label.setStyleSheet(
            f"color: {TEXT_PRIMARY}; background-color: #edf3f9; border: 1px solid {CARD_EDGE}; border-radius: 10px; padding: 4px 10px; font-size: 13px; font-weight: 700;"
        )
        session_layout.addWidget(self._mini_label("Jogador"))
        session_layout.addWidget(self.player_label)

        self.connection_badge = QLabel()
        self.connection_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        session_layout.addWidget(self.connection_badge)

        self.phase_badge = QLabel()
        self.phase_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        session_layout.addWidget(self.phase_badge)

        self.score_label = QLabel()
        self.score_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.score_label.setStyleSheet(
            f"color: {TEXT_PRIMARY}; background-color: #edf3f9; border: 1px solid {CARD_EDGE}; border-radius: 10px; padding: 4px 10px; font-size: 13px; font-weight: 700;"
        )
        session_layout.addWidget(self.score_label)

        toolbar_layout.addLayout(session_layout)
        root.addWidget(self.toolbar_card)

        self.status_card = QFrame()
        root.addWidget(self.status_card)
        status_layout = QVBoxLayout(self.status_card)
        status_layout.setContentsMargins(16, 12, 16, 12)
        status_layout.setSpacing(4)

        status_caption = QLabel("Status")
        status_caption.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px; font-weight: 700;")
        status_layout.addWidget(status_caption)

        self.status_title_label = QLabel()
        self.status_title_label.setWordWrap(True)
        self.status_title_label.setStyleSheet("font-size: 16px; font-weight: 700;")
        status_layout.addWidget(self.status_title_label)

        self.status_hint_label = QLabel()
        self.status_hint_label.setWordWrap(True)
        self.status_hint_label.setStyleSheet("font-size: 12px;")
        status_layout.addWidget(self.status_hint_label)

        self.positioning_card = QFrame()
        self._style_card(self.positioning_card, background=CARD_BG_SOFT)
        root.addWidget(self.positioning_card)
        positioning_layout = QHBoxLayout(self.positioning_card)
        positioning_layout.setContentsMargins(16, 12, 16, 12)
        positioning_layout.setSpacing(12)

        self.positioning_label = QLabel("Inativo no momento.")
        self.positioning_label.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px;")
        positioning_layout.addWidget(self.positioning_label)
        positioning_layout.addStretch(1)

        positioning_layout.addWidget(self._mini_label("Eixo"))
        self.orientation_buttons: dict[str, QPushButton] = {}
        self.orientation_group = QButtonGroup(self)
        self.orientation_group.setExclusive(True)
        for text, value in (("Horizontal", "H"), ("Vertical", "V")):
            button = self._choice_button(text)
            button.clicked.connect(lambda checked, value=value: self._set_orientation(value))
            self.orientation_group.addButton(button)
            self.orientation_buttons[value] = button
            positioning_layout.addWidget(button)

        positioning_layout.addSpacing(8)
        positioning_layout.addWidget(self._mini_label("Sentido"))

        self.direction_buttons: dict[str, QPushButton] = {}
        self.direction_group = QButtonGroup(self)
        self.direction_group.setExclusive(True)
        for text, value in (("Esquerda", "E"), ("Direita", "D"), ("Cima", "C"), ("Baixo", "B")):
            button = self._choice_button(text)
            button.clicked.connect(lambda checked, value=value: self._set_direction(value))
            self.direction_group.addButton(button)
            self.direction_buttons[value] = button
            positioning_layout.addWidget(button)

        boards_layout = QHBoxLayout()
        boards_layout.setSpacing(14)
        root.addLayout(boards_layout, 1)

        self.own_panel, self.own_title_label, self.own_subtitle_label, self.own_board_host = self._create_board_panel(
            "Seu Oceano",
            "Seu tabuleiro.",
        )
        boards_layout.addWidget(self.own_panel, 1)

        self.target_panel, self.target_title_label, self.target_subtitle_label, self.target_board_host = self._create_board_panel(
            "Radar de Ataque",
            "Tabuleiro inimigo.",
        )
        boards_layout.addWidget(self.target_panel, 1)

        toggle_layout = QHBoxLayout()
        toggle_layout.setContentsMargins(0, 0, 0, 0)
        toggle_layout.addStretch(1)

        self.events_toggle = QToolButton()
        self.events_toggle.setText("Mostrar eventos")
        self.events_toggle.setCheckable(True)
        self.events_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.events_toggle.setStyleSheet(
            f"QToolButton {{ color: #dbe7f5; background-color: rgba(255,255,255,0.06); border: 1px solid rgba(203,213,225,0.18); border-radius: 10px; padding: 6px 10px; font-size: 12px; }}"
            f"QToolButton:checked {{ background-color: rgba(255,255,255,0.12); border-color: rgba(203,213,225,0.28); }}"
        )
        self.events_toggle.toggled.connect(self._toggle_events)
        toggle_layout.addWidget(self.events_toggle)
        root.addLayout(toggle_layout)

        self.events_card = QFrame()
        self.events_card.setObjectName("events")
        self.events_card.setStyleSheet(
            f"QFrame#events {{ background-color: {LOG_BG}; border: 1px solid #1e293b; border-radius: 14px; }}"
        )
        events_layout = QVBoxLayout(self.events_card)
        events_layout.setContentsMargins(12, 12, 12, 12)

        self.events_log = QPlainTextEdit()
        self.events_log.setReadOnly(True)
        self.events_log.setFixedHeight(140)
        self.events_log.setStyleSheet(
            f"QPlainTextEdit {{ background-color: {LOG_BG}; color: #dbeafe; border: none; font-family: Consolas; font-size: 12px; }}"
        )
        events_layout.addWidget(self.events_log)
        self.events_card.setVisible(False)
        root.addWidget(self.events_card)

    def _create_board_panel(self, title: str, subtitle: str) -> tuple[QFrame, QLabel, QLabel, QVBoxLayout]:
        panel = QFrame()
        self._style_card(panel, background=CARD_BG)
        panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(6)

        title_label = QLabel(title)
        title_label.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 17px; font-weight: 700;")
        layout.addWidget(title_label)

        subtitle_label = QLabel(subtitle)
        subtitle_label.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px;")
        layout.addWidget(subtitle_label)

        board_host = QVBoxLayout()
        board_host.setContentsMargins(0, 10, 0, 0)
        layout.addLayout(board_host)
        layout.addStretch(1)
        return panel, title_label, subtitle_label, board_host

    def _style_card(self, frame: QFrame, border_color: str = CARD_EDGE, background: str = CARD_BG) -> None:
        frame.setObjectName("card")
        frame.setStyleSheet(
            f"QFrame#card {{ background-color: {background}; border: 1px solid {border_color}; border-radius: 18px; }}"
        )

    def _style_input(self, input_widget: QLineEdit) -> None:
        input_widget.setStyleSheet(
            f"QLineEdit {{ background-color: {INPUT_BG}; color: {TEXT_PRIMARY}; border: 1px solid {INPUT_EDGE}; border-radius: 11px; padding: 7px 10px; font-size: 13px; }}"
            f"QLineEdit:focus {{ border-color: {ACCENT}; }}"
        )

    def _mini_label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px; font-weight: 700;")
        return label

    def _choice_button(self, text: str) -> QPushButton:
        button = QPushButton(text)
        button.setCheckable(True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setStyleSheet(CHOICE_BUTTON_STYLE)
        return button

    def _toggle_events(self, checked: bool) -> None:
        self.events_card.setVisible(checked)
        self.events_toggle.setText("Ocultar eventos" if checked else "Mostrar eventos")

    def _append_log(self, message: str) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.events_log.appendPlainText(f"[{timestamp}] {message}")
        scrollbar = self.events_log.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def _set_badge_style(self, label: QLabel, tone: str) -> None:
        bg, fg = BADGE_STYLES[tone]
        label.setStyleSheet(
            f"QLabel {{ background-color: {bg}; color: {fg}; border: 1px solid rgba(15,23,42,0.06); border-radius: 11px; padding: 5px 10px; font-size: 12px; font-weight: 700; }}"
        )

    def _set_connection_state(self, text: str, tone: str) -> None:
        self.connection_badge.setText(text)
        self._set_badge_style(self.connection_badge, tone)

    def _set_phase(self, text: str, tone: str) -> None:
        self.phase_badge.setText(text)
        self._set_badge_style(self.phase_badge, tone)

    def _apply_status_style(self, tone: str) -> None:
        bg, title_fg, hint_fg = STATUS_STYLES[tone]
        self.status_card.setObjectName("status")
        self.status_card.setStyleSheet(
            f"QFrame#status {{ background-color: {bg}; border: 1px solid {CARD_EDGE}; border-radius: 18px; }}"
        )
        self.status_title_label.setStyleSheet(f"color: {title_fg}; font-size: 17px; font-weight: 700;")
        self.status_hint_label.setStyleSheet(f"color: {hint_fg}; font-size: 12px;")

    def _set_status(self, title: str, hint: str, tone: str, log: bool = True) -> None:
        self.status_title_label.setText(title)
        self.status_hint_label.setText(hint)
        self.status_hint_label.setVisible(bool(hint))
        self._apply_status_style(tone)
        if log:
            self._append_log(title if not hint else f"{title} {hint}")

    def _remaining_own_ships(self) -> int:
        return sum(
            any(self.own_board[row][col] not in {CLIENT_HIT, CLIENT_SUNK} for row, col in ship)
            for ship in self.own_ships
        )

    def _update_scoreboard(self) -> None:
        self.score_label.setText(f"Voce: {self._remaining_own_ships()} | Inimigo: {self.enemy_ships_remaining}")

    def _mark_own_sunk_ship(self, row: int, col: int) -> bool:
        coord = (row, col)
        for ship in self.own_ships:
            if coord in ship:
                for ship_row, ship_col in ship:
                    self.own_board[ship_row][ship_col] = CLIENT_SUNK
                return True
        return False

    def _set_board_focus(self, panel: QFrame, title_label: QLabel, subtitle_label: QLabel, tone: str) -> None:
        border, title_color, subtitle_color = BOARD_FOCUS_STYLES[tone]
        self._style_card(panel, border_color=border)
        title_label.setStyleSheet(f"color: {title_color}; font-size: 16px; font-weight: 700;")
        subtitle_label.setStyleSheet(f"color: {subtitle_color}; font-size: 12px;")

    def _sync_connection_controls(self) -> None:
        is_editable = not self.connected
        self.host_input.setEnabled(is_editable)
        self.port_input.setEnabled(is_editable)

        if self.connected:
            self.connection_button.setText("Desconectar")
            self.connection_button.setStyleSheet(
                f"QPushButton {{ background-color: {DANGER}; color: white; border: none; border-radius: 11px; padding: 8px 14px; font-size: 13px; font-weight: 700; }} QPushButton:hover {{ background-color: {DANGER_DARK}; }}"
            )
        else:
            self.connection_button.setText("Conectar")
            self.connection_button.setStyleSheet(
                f"QPushButton {{ background-color: {ACCENT}; color: white; border: none; border-radius: 11px; padding: 8px 14px; font-size: 13px; font-weight: 700; }} QPushButton:hover {{ background-color: {ACCENT_DARK}; }}"
            )

        self.new_match_button.setEnabled(not self.connected)
        self.new_match_button.setStyleSheet(
            f"QPushButton {{ background-color: {CARD_BG}; color: {TEXT_PRIMARY}; border: 1px solid {CARD_EDGE}; border-radius: 11px; padding: 8px 14px; font-size: 13px; font-weight: 700; }}"
            f"QPushButton:hover {{ background-color: #eef4fb; }}"
            f"QPushButton:disabled {{ background-color: #f1f5f9; color: #94a3b8; border-color: #e2e8f0; }}"
        )

    def _set_orientation(self, value: str) -> None:
        self.orientation = value
        self._sync_direction_selection()
        self._refresh_boards()

    def _set_direction(self, value: str) -> None:
        self.direction = value
        self._sync_direction_selection()
        self._refresh_boards()

    def _sync_direction_selection(self) -> None:
        if self.orientation == "H" and self.direction not in {"E", "D"}:
            self.direction = "D"
        elif self.orientation == "V" and self.direction not in {"C", "B"}:
            self.direction = "B"

        self.orientation_buttons[self.orientation].setChecked(True)
        if self.direction in self.direction_buttons:
            self.direction_buttons[self.direction].setChecked(True)

    def _clear_layout(self, layout: QVBoxLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            child_layout = item.layout()
            if widget is not None:
                widget.deleteLater()
            elif child_layout is not None:
                self._clear_layout(child_layout)

    def _build_boards(self, size: int) -> None:
        self.board_size = size
        self.own_buttons = []
        self.target_buttons = []

        self._clear_layout(self.own_board_host)
        self._clear_layout(self.target_board_host)

        own_widget = self._build_board_widget(
            self.own_buttons,
            self._handle_own_board_click,
            self._handle_own_hover_enter,
            self._handle_own_hover_leave,
        )
        target_widget = self._build_board_widget(
            self.target_buttons,
            self._handle_target_board_click,
            self._handle_target_hover_enter,
            self._handle_target_hover_leave,
        )

        self.own_board_host.addWidget(
            own_widget,
            0,
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter,
        )
        self.target_board_host.addWidget(
            target_widget,
            0,
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter,
        )

        panel_min_width = own_widget.width() + 44
        panel_min_height = own_widget.height() + 90
        self.own_panel.setMinimumSize(panel_min_width, panel_min_height)
        self.target_panel.setMinimumSize(panel_min_width, panel_min_height)

    def _build_board_widget(self, button_store, click_handler, enter_handler, leave_handler) -> QWidget:
        widget = QWidget()
        widget.setStyleSheet("background-color: transparent;")
        widget.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        layout = QGridLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setHorizontalSpacing(8)
        layout.setVerticalSpacing(8)

        empty = QLabel("")
        empty.setFixedWidth(18)
        layout.addWidget(empty, 0, 0)

        for col in range(self.board_size):
            label = QLabel(str(col + 1))
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px; font-weight: 700;")
            layout.addWidget(label, 0, col + 1)

        for row in range(self.board_size):
            row_label = QLabel(chr(ord("A") + row))
            row_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            row_label.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px; font-weight: 700;")
            layout.addWidget(row_label, row + 1, 0)

            row_buttons: list[BoardCellButton] = []
            for col in range(self.board_size):
                button = BoardCellButton(row, col, click_handler, enter_handler, leave_handler)
                layout.addWidget(button, row + 1, col + 1)
                row_buttons.append(button)

            button_store.append(row_buttons)

        widget.setFixedSize(layout.sizeHint())
        return widget

    def _cell_style(self, background: str, foreground: str, border: str) -> str:
        return (
            f"QToolButton {{ background-color: {background}; color: {foreground}; border: 1px solid {border}; "
            "border-radius: 12px; font-size: 13px; font-weight: 700; }}"
            f" QToolButton:hover {{ border-color: #60a5fa; }}"
        )

    def _refresh_boards(self) -> None:
        self._sync_direction_selection()
        preview_cells, preview_valid = self._get_ship_preview()
        preview_set = set(preview_cells)

        for row in range(self.board_size):
            for col in range(self.board_size):
                self._render_own_cell(row, col, preview_set, preview_valid)
                self._render_target_cell(row, col)

        if self.connected and not self.game_over and self.is_my_turn and self.hover_target_cell is not None:
            row, col = self.hover_target_cell
            if self.shots_board[row][col] not in {CLIENT_HIT, CLIENT_MISS, CLIENT_SUNK}:
                button = self.target_buttons[row][col]
                button.setStyleSheet(self._cell_style(TARGET_HOVER_BG, TEXT_PRIMARY, "#22d3ee"))

        self._update_interaction_state()

    def _render_own_cell(self, row: int, col: int, preview_cells: set[tuple[int, int]], preview_valid: bool) -> None:
        cell = self.own_board[row][col]
        button = self.own_buttons[row][col]
        text = {CLIENT_SHIP: "N", CLIENT_HIT: "X", CLIENT_SUNK: "F", CLIENT_MISS: "", EMPTY: ""}.get(cell, "")
        fg = "white" if cell in {CLIENT_SHIP, CLIENT_HIT, CLIENT_SUNK} else TEXT_PRIMARY
        bg = OWN_COLORS.get(cell, OWN_COLORS[EMPTY])
        border = "#cbd5e1"

        if (row, col) in preview_cells:
            bg = PREVIEW_VALID_BG if preview_valid else PREVIEW_INVALID_BG
            border = "#16a34a" if preview_valid else "#dc2626"
            if not text:
                text = "+" if preview_valid else "!"
            fg = TEXT_PRIMARY if preview_valid else DANGER_DARK

        button.setText(text)
        button.setStyleSheet(self._cell_style(bg, fg, border))

    def _render_target_cell(self, row: int, col: int) -> None:
        cell = self.shots_board[row][col]
        button = self.target_buttons[row][col]
        text = {CLIENT_HIT: "X", CLIENT_SUNK: "F", CLIENT_MISS: "", EMPTY: ""}.get(cell, "")
        fg = "white" if cell in {CLIENT_HIT, CLIENT_SUNK, EMPTY} else TEXT_PRIMARY
        bg = TARGET_COLORS.get(cell, TARGET_COLORS[EMPTY])
        border = "#1e3a5f" if cell == EMPTY else "#cbd5e1"

        button.setText(text)
        button.setStyleSheet(self._cell_style(bg, fg, border))

    def _update_interaction_state(self) -> None:
        placing_ship = self.connected and not self.game_over and self.current_ship_size is not None
        can_attack = self.connected and not self.game_over and self.is_my_turn

        self.own_subtitle_label.setText("Clique para posicionar." if placing_ship else "Seu tabuleiro.")
        self.target_subtitle_label.setText("Clique para atacar." if can_attack else "Aguardando turno.")
        self.positioning_label.setText(
            f"Navio atual: {self.current_ship_size} casas." if placing_ship else "Inativo no momento."
        )

        self._set_board_focus(self.own_panel, self.own_title_label, self.own_subtitle_label, "warning" if placing_ship else "neutral")
        self._set_board_focus(
            self.target_panel,
            self.target_title_label,
            self.target_subtitle_label,
            "success" if can_attack else "neutral",
        )

        for value, button in self.orientation_buttons.items():
            button.setEnabled(placing_ship)
            button.setCursor(Qt.CursorShape.PointingHandCursor if placing_ship else Qt.CursorShape.ArrowCursor)
            button.setChecked(value == self.orientation)

        allowed_directions = {"E", "D"} if self.orientation == "H" else {"C", "B"}
        for value, button in self.direction_buttons.items():
            enabled = placing_ship and value in allowed_directions
            button.setEnabled(enabled)
            button.setCursor(Qt.CursorShape.PointingHandCursor if enabled else Qt.CursorShape.ArrowCursor)
            button.setChecked(value == self.direction)

        for row_buttons in self.own_buttons:
            for button in row_buttons:
                button.setEnabled(placing_ship)
                button.setCursor(Qt.CursorShape.PointingHandCursor if placing_ship else Qt.CursorShape.ArrowCursor)

        for row_index, row_buttons in enumerate(self.target_buttons):
            for col_index, button in enumerate(row_buttons):
                already_attacked = self.shots_board[row_index][col_index] in {CLIENT_HIT, CLIENT_MISS, CLIENT_SUNK}
                enabled = can_attack and not already_attacked
                button.setEnabled(enabled)
                button.setCursor(Qt.CursorShape.PointingHandCursor if enabled else Qt.CursorShape.ArrowCursor)

    def _get_ship_preview(self, origin: tuple[int, int] | None = None) -> tuple[list[tuple[int, int]], bool]:
        if self.current_ship_size is None:
            return [], False

        preview_origin = origin if origin is not None else self.hover_own_cell
        if preview_origin is None:
            return [], False

        row, col = preview_origin
        coordinate = coord_to_text(row, col)

        try:
            cells = build_ship_cells(
                coordinate,
                self.orientation,
                self.current_ship_size,
                self.board_size,
                direction=self.direction,
            )
        except ValueError:
            return [(row, col)], False

        valid = all(self.own_board[cell_row][cell_col] == EMPTY for cell_row, cell_col in cells)
        return cells, valid

    def _validate_network_settings(self) -> tuple[str, int] | None:
        host = self.host_input.text().strip()
        port_text = self.port_input.text().strip()

        if not host:
            message = "Informe um host valido antes de conectar."
            self._set_status("Configuracao invalida.", message, "danger")
            QMessageBox.warning(self, "Conexao", message)
            return None

        try:
            port = int(port_text)
        except ValueError:
            message = "A porta deve ser um numero inteiro."
            self._set_status("Configuracao invalida.", message, "danger")
            QMessageBox.warning(self, "Conexao", message)
            return None

        if port < 1 or port > 65535:
            message = "A porta deve estar entre 1 e 65535."
            self._set_status("Configuracao invalida.", message, "danger")
            QMessageBox.warning(self, "Conexao", message)
            return None

        return host, port

    def _handle_connection_button(self) -> None:
        if self.connected:
            self.disconnect_from_server()
        else:
            self.connect_to_server()

    def _handle_new_match_button(self) -> None:
        if self.connected:
            self.disconnect_from_server()
        self._reset_local_state()
        self.connect_to_server()

    def connect_to_server(self) -> None:
        if self.connected:
            return

        network_settings = self._validate_network_settings()
        if network_settings is None:
            return

        self.host, self.port = network_settings
        self._reset_local_state()
        self._set_status("Conectando...", f"{self.host}:{self.port}", "accent")

        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.connect((self.host, self.port))
            self.reader = self.sock.makefile("r", encoding="utf-8", newline="\n")
            self.writer = self.sock.makefile("w", encoding="utf-8", newline="\n")
        except OSError as error:
            self._close_connection()
            self._set_connection_state("Desconectado", "danger")
            self._set_phase("Offline", "neutral")
            self._set_status("Falha na conexao.", f"{self.host}:{self.port}", "danger")
            QMessageBox.critical(self, "Conexao", f"Nao foi possivel conectar ao servidor: {error}")
            return

        self.connected = True
        self.game_over = False
        self.is_my_turn = False
        self.current_ship_size = None
        self.hover_own_cell = None
        self.hover_target_cell = None

        self._set_connection_state("Conectado", "success")
        self._set_phase("Lobby", "accent")
        self._set_status("Conectado.", f"{self.host}:{self.port}", "accent")
        self._sync_connection_controls()
        self._refresh_boards()

        self.listener = ServerListener(self.reader)
        self.listener.line_received.connect(self._handle_server_message)
        self.listener.disconnected.connect(self._handle_disconnection)
        self.listener.start()

    def disconnect_from_server(self) -> None:
        if not self.connected and self.sock is None:
            return

        self.connected = False
        self._close_connection()
        self._stop_listener()
        self._reset_local_state()
        self._set_connection_state("Desconectado", "neutral")
        self._set_phase("Offline", "neutral")
        self._set_status("Desconectado.", "Host e porta liberados.", "neutral")
        self._sync_connection_controls()
        self._refresh_boards()

    def _stop_listener(self) -> None:
        if self.listener is None:
            return
        self.listener.requestInterruption()
        self.listener.wait(250)
        self.listener = None

    def _handle_server_message(self, line: str) -> None:
        if not line:
            return

        try:
            message = parse_message(line)
        except ValueError as error:
            self._set_status("Mensagem invalida.", str(error), "danger")
            return

        command = message.command
        args = message.args

        try:
            if command == CMD_WELCOME:
                player_number = args[0]
                board_size = int(args[1])
                self.player_label.setText(f"Jogador {player_number}")
                self.own_board = create_board(board_size)
                self.shots_board = create_board(board_size)
                self.own_ships = []
                self.enemy_ships_remaining = len(SHIP_SIZES)
                self.hover_own_cell = None
                self.hover_target_cell = None
                self._build_boards(board_size)
                self._set_phase("Lobby", "accent")
                self._set_status(f"Jogador {player_number}.", "Aguardando inicio.", "accent")
            elif command == CMD_INFO:
                self._set_status("Servidor", message.text, "neutral")
            elif command == CMD_PLACE:
                self.current_ship_size = int(args[0])
                self.hover_own_cell = None
                self._set_phase("Posicionando", "warning")
                self._set_status(f"Navio de {self.current_ship_size}.", "Escolha eixo e sentido.", "warning")
            elif command == CMD_PLACED:
                coord_text = args[0].upper()
                orientation = args[1].upper()
                direction = args[2].upper() if len(args) >= 4 else None
                ship_size = int(args[3] if len(args) >= 4 else args[2])
                self.current_ship_size = None
                self.hover_own_cell = None
                ship_cells = set(build_ship_cells(coord_text, orientation, ship_size, self.board_size, direction=direction))
                self.own_ships.append(ship_cells)
                for row, col in ship_cells:
                    self.own_board[row][col] = CLIENT_SHIP
                self._set_status(
                    f"Navio em {coord_text}.",
                    f"{orientation} para {self._format_direction_label(orientation, direction)}.",
                    "success",
                )
            elif command == CMD_START:
                self.game_over = False
                self.hover_own_cell = None
                self.hover_target_cell = None
                self._set_phase("Em partida", "accent")
                self._set_status("Partida iniciada.", "Aguarde o turno.", "accent")
            elif command == CMD_WAIT:
                self.is_my_turn = False
                self.hover_target_cell = None
                self._set_phase("Aguardando", "neutral")
                self._set_status("Turno do oponente.", "", "neutral")
            elif command == CMD_YOUR_TURN:
                self.is_my_turn = True
                self.hover_target_cell = None
                self._set_phase("Sua vez", "success")
                self._set_status("Sua vez.", "Clique no alvo.", "success")
            elif command == CMD_SHOT_RESULT:
                coord_text = args[0].upper()
                result = args[1].upper()
                row, col = parse_coordinate(coord_text, self.board_size)
                self.shots_board[row][col] = result_to_client_mark(result)
                if result == RESULT_SUNK:
                    self.enemy_ships_remaining = max(0, self.enemy_ships_remaining - 1)
                self.hover_target_cell = None
                self._set_status(f"{coord_text}: {translate_result(result)}.", "", self._tone_for_result(result))
            elif command == CMD_INCOMING:
                coord_text = args[0].upper()
                result = args[1].upper()
                row, col = parse_coordinate(coord_text, self.board_size)
                if result != RESULT_SUNK or not self._mark_own_sunk_ship(row, col):
                    self.own_board[row][col] = result_to_client_mark(result)
                self._set_status(
                    f"Inimigo em {coord_text}: {translate_result(result)}.",
                    "",
                    self._tone_for_result(result),
                )
            elif command == CMD_ERROR:
                error_message = message.text
                self._set_status("Acao invalida.", error_message, "danger")
                QMessageBox.warning(self, "Acao invalida", error_message)
            elif command == CMD_GAME_OVER:
                status = args[0].upper()
                self.is_my_turn = False
                self.current_ship_size = None
                self.hover_own_cell = None
                self.hover_target_cell = None
                self.game_over = True

                if status == GAME_WIN:
                    self._set_phase("Vitoria", "success")
                    self._set_status("Voce venceu.", "Use Nova partida para jogar novamente.", "success")
                    QMessageBox.information(self, "Fim de jogo", "Voce venceu.")
                elif status == GAME_LOSE:
                    self._set_phase("Derrota", "danger")
                    self._set_status("Voce perdeu.", "Use Nova partida para tentar de novo.", "danger")
                    QMessageBox.information(self, "Fim de jogo", "Voce perdeu.")
                elif status == GAME_OPPONENT_LEFT:
                    self._set_phase("Abandono", "warning")
                    self._set_status("Oponente desconectou.", "Voce venceu por abandono.", "warning")
                    QMessageBox.information(self, "Fim de jogo", "Oponente desconectou.")
                else:
                    self._set_phase("Encerrada", "neutral")
                    self._set_status("Partida encerrada.", status, "neutral")

                self.connected = False
                self._close_connection()
                self._stop_listener()
                self._set_connection_state("Desconectado", "neutral")
                self._sync_connection_controls()
        except (IndexError, ValueError) as error:
            self._set_status("Mensagem invalida.", f"{line} ({error})", "danger")

        self._update_scoreboard()
        self._refresh_boards()

    def _handle_own_board_click(self, row: int, col: int) -> None:
        if not self.connected or self.game_over or self.current_ship_size is None:
            return

        preview_cells, preview_valid = self._get_ship_preview((row, col))
        if not preview_cells or not preview_valid:
            self._set_status("Posicao invalida.", "Mude casa, eixo ou sentido.", "danger")
            return

        coordinate = coord_to_text(row, col)
        direction = normalize_direction(self.orientation, self.direction)
        self.current_ship_size = None
        self.hover_own_cell = None
        self._send_line(build_message(CMD_PLACE, coordinate, self.orientation, direction))
        self._set_status(
            f"Enviando navio em {coordinate}.",
            f"{self.orientation} para {self._format_direction_label(self.orientation, direction)}.",
            "accent",
        )
        self._refresh_boards()

    def _handle_target_board_click(self, row: int, col: int) -> None:
        if not self.connected or self.game_over or not self.is_my_turn:
            return

        if self.shots_board[row][col] in {CLIENT_HIT, CLIENT_MISS, CLIENT_SUNK}:
            self._set_status("Casa ja usada.", "", "warning")
            return

        coordinate = coord_to_text(row, col)
        self.is_my_turn = False
        self.hover_target_cell = None
        self._send_line(build_message(CMD_ATTACK, coordinate))
        self._set_status(f"Ataque em {coordinate}.", "Aguardando resposta.", "accent")
        self._refresh_boards()

    def _handle_own_hover_enter(self, row: int, col: int) -> None:
        if self.current_ship_size is None or not self.connected or self.game_over:
            return
        self.hover_own_cell = (row, col)
        self._refresh_boards()

    def _handle_own_hover_leave(self) -> None:
        if self.hover_own_cell is None:
            return
        self.hover_own_cell = None
        self._refresh_boards()

    def _handle_target_hover_enter(self, row: int, col: int) -> None:
        if not self.connected or self.game_over or not self.is_my_turn:
            return
        if self.shots_board[row][col] in {CLIENT_HIT, CLIENT_MISS, CLIENT_SUNK}:
            return
        self.hover_target_cell = (row, col)
        self._refresh_boards()

    def _handle_target_hover_leave(self) -> None:
        if self.hover_target_cell is None:
            return
        self.hover_target_cell = None
        self._refresh_boards()

    def _send_line(self, message: str) -> None:
        if self.writer is None:
            return

        try:
            self.writer.write(message + "\n")
            self.writer.flush()
        except OSError as error:
            self._handle_disconnection(f"Erro ao enviar dados: {error}")

    def _handle_disconnection(self, message: str) -> None:
        if not self.connected and self.sock is None:
            return

        if self.game_over:
            self.connected = False
            self._close_connection()
            self._stop_listener()
            self._set_connection_state("Desconectado", "neutral")
            self._sync_connection_controls()
            self._refresh_boards()
            return

        self.connected = False
        self._close_connection()
        self._stop_listener()
        self._reset_local_state()
        self._set_connection_state("Desconectado", "danger")
        self._set_phase("Offline", "neutral")
        self._set_status("Conexao encerrada.", message, "danger")
        self._sync_connection_controls()
        self._refresh_boards()
        QMessageBox.warning(self, "Conexao", message)

    def _reset_local_state(self) -> None:
        self.board_size = BOARD_SIZE
        self.own_board = create_board(self.board_size)
        self.shots_board = create_board(self.board_size)
        self.own_ships = []
        self.enemy_ships_remaining = len(SHIP_SIZES)
        self.game_over = False
        self.is_my_turn = False
        self.current_ship_size = None
        self.hover_own_cell = None
        self.hover_target_cell = None
        self.player_label.setText("Aguardando")
        self.orientation = "H"
        self.direction = "D"
        self._build_boards(self.board_size)
        self._update_scoreboard()

    def _close_connection(self) -> None:
        if self.sock is not None:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

        for resource in (self.reader, self.writer, self.sock):
            if resource is None:
                continue
            try:
                resource.close()
            except OSError:
                pass

        self.reader = None
        self.writer = None
        self.sock = None

    @staticmethod
    def _tone_for_result(result: str) -> str:
        return {
            RESULT_MISS: "neutral",
            RESULT_HIT: "warning",
            RESULT_SUNK: "danger",
        }.get(result, "neutral")

    @staticmethod
    def _format_direction_label(orientation: str, direction: str | None) -> str:
        normalized = normalize_direction(orientation, direction)
        return {
            "E": "esquerda",
            "D": "direita",
            "C": "cima",
            "B": "baixo",
        }[normalized]

    def closeEvent(self, event) -> None:
        self._close_connection()
        self._stop_listener()
        super().closeEvent(event)

    def run(self) -> None:
        self.show()


def run_client_gui(host: str = HOST, port: int = PORT) -> None:
    app = QApplication.instance()
    owns_app = app is None
    if app is None:
        app = QApplication([])

    client = BattleshipGUIClient(host=host, port=port)
    client.run()

    if owns_app:
        app.exec()
