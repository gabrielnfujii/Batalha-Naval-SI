import socket
from dataclasses import dataclass, field
from typing import TextIO

from batalha_naval.config import ACCEPT_POLL_SECONDS, BOARD_SIZE, HOST, PLAYER_IDLE_TIMEOUT_SECONDS, PORT, SHIP_SIZES
from batalha_naval.game import (
    EMPTY,
    HIT,
    MISS,
    RESULT_HIT,
    RESULT_MISS,
    RESULT_SUNK,
    SHIP,
    Coord,
    build_ship_cells,
    create_board,
    normalize_direction,
    parse_coordinate,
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
    require_arg_count,
)


@dataclass
class PlayerState:
    conn: socket.socket
    reader: TextIO
    writer: TextIO
    name: str
    board: list[list[str]] = field(default_factory=list)
    ships: list[set[Coord]] = field(default_factory=list)
    shots_received: set[Coord] = field(default_factory=set)


class PlayerConnectionError(ConnectionError):
    def __init__(self, player: PlayerState, message: str) -> None:
        super().__init__(message)
        self.player = player


def send_line(player: PlayerState, message: str) -> None:
    try:
        player.writer.write(message + "\n")
        player.writer.flush()
    except OSError as error:
        raise PlayerConnectionError(player, f"{player.name} desconectou: {error}") from error


def read_line(player: PlayerState) -> str:
    try:
        line = player.reader.readline()
    except (OSError, TimeoutError) as error:
        raise PlayerConnectionError(player, f"{player.name} ficou inativo ou desconectou.") from error

    if line == "":
        raise PlayerConnectionError(player, f"{player.name} desconectou.")
    return line.strip()


def place_ship(player: PlayerState, start_text: str, orientation: str, ship_size: int, direction: str | None = None) -> str:
    normalized_direction = normalize_direction(orientation, direction)
    cells = build_ship_cells(start_text, orientation, ship_size, BOARD_SIZE, direction=normalized_direction)

    for row, col in cells:
        if player.board[row][col] == SHIP:
            raise ValueError("Navio sobreposto.")

    for row, col in cells:
        player.board[row][col] = SHIP

    player.ships.append(set(cells))
    return normalized_direction


def all_ships_destroyed(player: PlayerState) -> bool:
    for ship in player.ships:
        for row, col in ship:
            if player.board[row][col] != HIT:
                return False
    return True


def register_attack(defender: PlayerState, coord_text: str) -> str:
    row, col = parse_coordinate(coord_text, BOARD_SIZE)
    coord = (row, col)

    if coord in defender.shots_received:
        raise ValueError("Coordenada ja atacada.")

    defender.shots_received.add(coord)

    if defender.board[row][col] == SHIP:
        defender.board[row][col] = HIT

        for ship in defender.ships:
            if coord in ship:
                if all(defender.board[ship_row][ship_col] == HIT for ship_row, ship_col in ship):
                    return RESULT_SUNK
                return RESULT_HIT

    if defender.board[row][col] == EMPTY:
        defender.board[row][col] = MISS

    return RESULT_MISS


def close_player(player: PlayerState) -> None:
    for resource in (player.reader, player.writer, player.conn):
        try:
            resource.close()
        except OSError:
            pass


def handle_placement(player: PlayerState) -> None:
    send_line(
        player,
        build_message(CMD_INFO, f"{player.name}, posicione seus navios no tabuleiro {BOARD_SIZE}x{BOARD_SIZE}."),
    )

    for ship_size in SHIP_SIZES:
        while True:
            send_line(player, build_message(CMD_PLACE, ship_size))
            line = read_line(player)

            try:
                message = parse_message(line)
                require_arg_count(message, {2, 3}, "PLACE A1 H D")
            except ValueError as error:
                send_line(player, build_message(CMD_ERROR, error))
                continue

            if message.command != CMD_PLACE:
                send_line(player, build_message(CMD_ERROR, "Use: PLACE A1 H D"))
                continue

            coord_text, orientation = message.args[:2]
            direction = message.args[2] if len(message.args) == 3 else None

            try:
                normalized_direction = place_ship(player, coord_text, orientation, ship_size, direction)
            except ValueError as error:
                send_line(player, build_message(CMD_ERROR, error))
                continue

            send_line(player, build_message(CMD_PLACED, coord_text.upper(), orientation.upper(), normalized_direction, ship_size))
            break

    send_line(player, build_message(CMD_INFO, "Posicionamento concluido."))


def accept_players(server_socket: socket.socket) -> list[PlayerState]:
    players: list[PlayerState] = []

    while len(players) < 2:
        try:
            conn, address = server_socket.accept()
        except socket.timeout:
            continue

        conn.settimeout(PLAYER_IDLE_TIMEOUT_SECONDS)
        reader = conn.makefile("r", encoding="utf-8", newline="\n")
        writer = conn.makefile("w", encoding="utf-8", newline="\n")
        player_number = len(players) + 1
        player = PlayerState(
            conn=conn,
            reader=reader,
            writer=writer,
            name=f"Jogador {player_number}",
            board=create_board(BOARD_SIZE),
        )
        players.append(player)

        print(f"{player.name} conectado de {address[0]}:{address[1]}")
        send_line(player, build_message(CMD_WELCOME, player_number, BOARD_SIZE))

        if player_number == 1:
            send_line(player, build_message(CMD_INFO, "Aguardando o segundo jogador..."))

    return players


def safe_send_line(player: PlayerState, message: str) -> None:
    try:
        send_line(player, message)
    except PlayerConnectionError:
        pass


def notify_opponent_left(players: list[PlayerState], disconnected: PlayerState) -> None:
    for player in players:
        if player is disconnected:
            continue
        safe_send_line(player, build_message(CMD_GAME_OVER, GAME_OPPONENT_LEFT))


def run_game(players: list[PlayerState]) -> None:
    player_one, player_two = players

    send_line(player_one, build_message(CMD_INFO, "Voce posiciona primeiro."))
    send_line(player_two, build_message(CMD_INFO, "Aguarde enquanto o Jogador 1 posiciona os navios."))
    handle_placement(player_one)

    send_line(player_one, build_message(CMD_INFO, "Aguarde enquanto o Jogador 2 posiciona os navios."))
    send_line(player_two, build_message(CMD_INFO, "Agora e sua vez de posicionar."))
    handle_placement(player_two)

    send_line(player_one, build_message(CMD_START))
    send_line(player_two, build_message(CMD_START))

    current_index = 0

    while True:
        attacker = players[current_index]
        defender = players[1 - current_index]

        send_line(defender, build_message(CMD_WAIT))

        while True:
            send_line(attacker, build_message(CMD_YOUR_TURN))
            line = read_line(attacker)

            try:
                message = parse_message(line)
                require_arg_count(message, {1}, "ATTACK B3")
            except ValueError as error:
                send_line(attacker, build_message(CMD_ERROR, error))
                continue

            if message.command != CMD_ATTACK:
                send_line(attacker, build_message(CMD_ERROR, "Use: ATTACK B3"))
                continue

            coord_text = message.args[0]

            try:
                result = register_attack(defender, coord_text)
            except ValueError as error:
                send_line(attacker, build_message(CMD_ERROR, error))
                continue

            send_line(attacker, build_message(CMD_SHOT_RESULT, coord_text.upper(), result))
            send_line(defender, build_message(CMD_INCOMING, coord_text.upper(), result))
            break

        if all_ships_destroyed(defender):
            send_line(attacker, build_message(CMD_GAME_OVER, GAME_WIN))
            send_line(defender, build_message(CMD_GAME_OVER, GAME_LOSE))
            print(f"Fim de jogo. {attacker.name} venceu.")
            return

        current_index = 1 - current_index


def run_server(host: str = HOST, port: int = PORT) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server_socket:
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind((host, port))
        server_socket.listen(2)
        server_socket.settimeout(ACCEPT_POLL_SECONDS)

        print(f"Servidor ouvindo em {host}:{port}")
        print("Pressione Ctrl+C para encerrar.")

        try:
            match_number = 1
            while True:
                players: list[PlayerState] = []
                print(f"Aguardando 2 jogadores para a partida {match_number}...")

                try:
                    players = accept_players(server_socket)
                    send_line(players[0], build_message(CMD_INFO, "O segundo jogador conectou."))
                    send_line(players[1], build_message(CMD_INFO, "O jogo vai comecar."))
                    run_game(players)
                except PlayerConnectionError as error:
                    print(f"Erro: {error}")
                    notify_opponent_left(players, error.player)
                finally:
                    for player in players:
                        close_player(player)

                match_number += 1
                print("Servidor pronto para nova partida.")
        except KeyboardInterrupt:
            print("\nServidor encerrado.")
