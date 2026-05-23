import socket
from dataclasses import dataclass, field
from typing import TextIO

from batalha_naval.config import BOARD_SIZE, HOST, PORT, SHIP_SIZES
from batalha_naval.game import Coord, build_ship_cells, create_board, normalize_direction, parse_coordinate


@dataclass
class PlayerState:
    conn: socket.socket
    reader: TextIO
    writer: TextIO
    name: str
    board: list[list[str]] = field(default_factory=list)
    ships: list[set[Coord]] = field(default_factory=list)
    shots_received: set[Coord] = field(default_factory=set)


def send_line(player: PlayerState, message: str) -> None:
    player.writer.write(message + "\n")
    player.writer.flush()


def read_line(player: PlayerState) -> str:
    line = player.reader.readline()
    if line == "":
        raise ConnectionError(f"{player.name} desconectou.")
    return line.strip()


def place_ship(player: PlayerState, start_text: str, orientation: str, ship_size: int, direction: str | None = None) -> str:
    normalized_direction = normalize_direction(orientation, direction)
    cells = build_ship_cells(start_text, orientation, ship_size, BOARD_SIZE, direction=normalized_direction)

    for row, col in cells:
        if player.board[row][col] == "S":
            raise ValueError("Navio sobreposto.")

    for row, col in cells:
        player.board[row][col] = "S"

    player.ships.append(set(cells))
    return normalized_direction


def all_ships_destroyed(player: PlayerState) -> bool:
    for ship in player.ships:
        for row, col in ship:
            if player.board[row][col] != "H":
                return False
    return True


def register_attack(defender: PlayerState, coord_text: str) -> str:
    row, col = parse_coordinate(coord_text, BOARD_SIZE)
    coord = (row, col)

    if coord in defender.shots_received:
        raise ValueError("Coordenada ja atacada.")

    defender.shots_received.add(coord)

    if defender.board[row][col] == "S":
        defender.board[row][col] = "H"

        for ship in defender.ships:
            if coord in ship:
                if all(defender.board[ship_row][ship_col] == "H" for ship_row, ship_col in ship):
                    return "SUNK"
                return "HIT"

    if defender.board[row][col] == ".":
        defender.board[row][col] = "M"

    return "MISS"


def close_player(player: PlayerState) -> None:
    for resource in (player.reader, player.writer, player.conn):
        try:
            resource.close()
        except OSError:
            pass


def handle_placement(player: PlayerState) -> None:
    send_line(
        player,
        f"INFO {player.name}, posicione seus navios no tabuleiro {BOARD_SIZE}x{BOARD_SIZE}.",
    )

    for ship_size in SHIP_SIZES:
        while True:
            send_line(player, f"PLACE {ship_size}")
            command = read_line(player)
            parts = command.upper().split()

            if len(parts) not in {3, 4} or parts[0] != "PLACE":
                send_line(player, "ERROR Use: PLACE A1 H D")
                continue

            _, coord_text, orientation = parts[:3]
            direction = parts[3] if len(parts) == 4 else None

            try:
                normalized_direction = place_ship(player, coord_text, orientation, ship_size, direction)
            except ValueError as error:
                send_line(player, f"ERROR {error}")
                continue

            send_line(player, f"PLACED {coord_text} {orientation.upper()} {normalized_direction} {ship_size}")
            break

    send_line(player, "INFO Posicionamento concluido.")


def accept_players(server_socket: socket.socket) -> list[PlayerState]:
    players: list[PlayerState] = []

    for player_number in range(1, 3):
        conn, address = server_socket.accept()
        reader = conn.makefile("r", encoding="utf-8", newline="\n")
        writer = conn.makefile("w", encoding="utf-8", newline="\n")
        player = PlayerState(
            conn=conn,
            reader=reader,
            writer=writer,
            name=f"Jogador {player_number}",
            board=create_board(BOARD_SIZE),
        )
        players.append(player)

        print(f"{player.name} conectado de {address[0]}:{address[1]}")
        send_line(player, f"WELCOME {player_number} {BOARD_SIZE}")

        if player_number == 1:
            send_line(player, "INFO Aguardando o segundo jogador...")

    return players


def run_game(players: list[PlayerState]) -> None:
    player_one, player_two = players

    send_line(player_one, "INFO Voce posiciona primeiro.")
    send_line(player_two, "INFO Aguarde enquanto o Jogador 1 posiciona os navios.")
    handle_placement(player_one)

    send_line(player_one, "INFO Aguarde enquanto o Jogador 2 posiciona os navios.")
    send_line(player_two, "INFO Agora e sua vez de posicionar.")
    handle_placement(player_two)

    send_line(player_one, "START")
    send_line(player_two, "START")

    current_index = 0

    while True:
        attacker = players[current_index]
        defender = players[1 - current_index]

        send_line(defender, "WAIT")

        while True:
            send_line(attacker, "YOUR_TURN")
            command = read_line(attacker)
            parts = command.upper().split()

            if len(parts) != 2 or parts[0] != "ATTACK":
                send_line(attacker, "ERROR Use: ATTACK B3")
                continue

            _, coord_text = parts

            try:
                result = register_attack(defender, coord_text)
            except ValueError as error:
                send_line(attacker, f"ERROR {error}")
                continue

            send_line(attacker, f"SHOT_RESULT {coord_text} {result}")
            send_line(defender, f"INCOMING {coord_text} {result}")
            break

        if all_ships_destroyed(defender):
            send_line(attacker, "GAME_OVER WIN")
            send_line(defender, "GAME_OVER LOSE")
            print(f"Fim de jogo. {attacker.name} venceu.")
            return

        current_index = 1 - current_index


def run_server(host: str = HOST, port: int = PORT) -> None:
    players: list[PlayerState] = []

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server_socket:
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind((host, port))
        server_socket.listen(2)

        print(f"Servidor ouvindo em {host}:{port}")
        print("Aguardando 2 jogadores...")

        try:
            players = accept_players(server_socket)
            send_line(players[0], "INFO O segundo jogador conectou.")
            send_line(players[1], "INFO O jogo vai comecar.")
            run_game(players)
        except (ConnectionError, OSError) as error:
            print(f"Erro: {error}")
        finally:
            for player in players:
                close_player(player)
