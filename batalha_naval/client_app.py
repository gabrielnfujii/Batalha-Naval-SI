import socket

from batalha_naval.config import HOST, PORT, SHIP_SIZES
from batalha_naval.game import (
    CLIENT_HIT,
    CLIENT_MISS,
    CLIENT_SHIP,
    CLIENT_SUNK,
    EMPTY,
    RESULT_SUNK,
    Coord,
    build_ship_cells,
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


def render_board(board: list[list[str]]) -> str:
    header = "  " + " ".join(str(index + 1) for index in range(len(board)))
    lines = [header]

    for row_index, row in enumerate(board):
        label = chr(ord("A") + row_index)
        lines.append(f"{label} " + " ".join(row))

    return "\n".join(lines)


def remaining_ships(board: list[list[str]], ships: list[set[Coord]]) -> int:
    return sum(any(board[row][col] not in {CLIENT_HIT, CLIENT_SUNK} for row, col in ship) for ship in ships)


def show_boards(
    own_board: list[list[str]],
    shots_board: list[list[str]],
    own_ships: list[set[Coord]] | None = None,
    enemy_ships_remaining: int | None = None,
) -> None:
    print()
    if own_ships is not None and enemy_ships_remaining is not None:
        print(f"Navios restantes - voce: {remaining_ships(own_board, own_ships)} | inimigo: {enemy_ships_remaining}")
        print()
    print("Seu tabuleiro:")
    print(render_board(own_board))
    print()
    print("Seus ataques:")
    print(render_board(shots_board))
    print()


def mark_ship(
    board: list[list[str]],
    start_text: str,
    orientation: str,
    ship_size: int,
    direction: str | None = None,
) -> set[Coord]:
    cells = set(build_ship_cells(start_text, orientation, ship_size, len(board), direction=direction))
    for row, col in cells:
        board[row][col] = CLIENT_SHIP
    return cells


def mark_shot(board: list[list[str]], coord_text: str, result: str) -> None:
    row, col = parse_coordinate(coord_text, len(board))
    board[row][col] = result_to_client_mark(result)


def mark_incoming(board: list[list[str]], ships: list[set[Coord]], coord_text: str, result: str) -> None:
    row, col = parse_coordinate(coord_text, len(board))
    coord = (row, col)

    if result == RESULT_SUNK:
        for ship in ships:
            if coord in ship:
                for ship_row, ship_col in ship:
                    board[ship_row][ship_col] = CLIENT_SUNK
                return

    board[row][col] = result_to_client_mark(result)


def prompt_placement(ship_size: int, board_size: int, own_board: list[list[str]]) -> str:
    while True:
        raw = input(f"Posicione o navio de tamanho {ship_size} (ex: A1 H D): ").strip().upper()
        parts = raw.split()

        if len(parts) not in {2, 3}:
            print("Entrada invalida. Use algo como A1 H D.")
            continue

        coord_text, orientation = parts[:2]
        direction = parts[2] if len(parts) == 3 else None

        try:
            parse_coordinate(coord_text, board_size)
            normalized_direction = normalize_direction(orientation, direction)
            cells = build_ship_cells(coord_text, orientation, ship_size, board_size, direction=normalized_direction)
        except ValueError:
            print("Entrada invalida. Use algo como A1 H D.")
            continue

        if any(own_board[row][col] != EMPTY for row, col in cells):
            print("Entrada invalida. O navio sobrepoe outro navio.")
            continue

        return build_message(CMD_PLACE, coord_text, orientation, normalized_direction)


def prompt_attack(board_size: int) -> str:
    while True:
        raw = input("Digite o ataque (ex: B3): ").strip().upper()

        try:
            parse_coordinate(raw, board_size)
        except ValueError:
            print("Coordenada invalida. Use algo como B3.")
            continue

        return build_message(CMD_ATTACK, raw)


def run_client(host: str = HOST, port: int = PORT) -> None:
    own_board: list[list[str]] = []
    shots_board: list[list[str]] = []
    own_ships: list[set[Coord]] = []
    enemy_ships_remaining = len(SHIP_SIZES)
    board_size = 0

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.connect((host, port))

            with sock.makefile("r", encoding="utf-8", newline="\n") as reader:
                with sock.makefile("w", encoding="utf-8", newline="\n") as writer:
                    while True:
                        line = reader.readline()
                        if line == "":
                            print("Conexao encerrada pelo servidor.")
                            return

                        line = line.strip()
                        if not line:
                            continue

                        try:
                            message = parse_message(line)
                        except ValueError:
                            continue

                        command = message.command
                        args = message.args

                        if command == CMD_WELCOME:
                            board_size = int(args[1])
                            own_board = create_board(board_size)
                            shots_board = create_board(board_size)
                            own_ships = []
                            enemy_ships_remaining = len(SHIP_SIZES)
                            print(f"Conectado como Jogador {args[0]}. Tabuleiro {board_size}x{board_size}.")
                        elif command == CMD_INFO:
                            print(message.text)
                        elif command == CMD_PLACE:
                            show_boards(own_board, shots_board, own_ships, enemy_ships_remaining)
                            ship_size = int(args[0])
                            writer.write(prompt_placement(ship_size, board_size, own_board) + "\n")
                            writer.flush()
                        elif command == CMD_PLACED:
                            coord_text = args[0]
                            orientation = args[1]
                            direction = args[2] if len(args) >= 4 else None
                            ship_size = int(args[3] if len(args) >= 4 else args[2])
                            own_ships.append(mark_ship(own_board, coord_text, orientation, ship_size, direction))
                            if direction is None:
                                print(f"Navio posicionado em {coord_text} {orientation}.")
                            else:
                                print(f"Navio posicionado em {coord_text} {orientation} {direction}.")
                        elif command == CMD_START:
                            print("A partida comecou.")
                            show_boards(own_board, shots_board, own_ships, enemy_ships_remaining)
                        elif command == CMD_WAIT:
                            print("Aguardando o turno do outro jogador...")
                        elif command == CMD_YOUR_TURN:
                            show_boards(own_board, shots_board, own_ships, enemy_ships_remaining)
                            writer.write(prompt_attack(board_size) + "\n")
                            writer.flush()
                        elif command == CMD_SHOT_RESULT:
                            coord_text = args[0]
                            result = args[1]
                            mark_shot(shots_board, coord_text, result)
                            if result == RESULT_SUNK:
                                enemy_ships_remaining = max(0, enemy_ships_remaining - 1)
                            print(f"Ataque em {coord_text}: {translate_result(result)}.")
                        elif command == CMD_INCOMING:
                            coord_text = args[0]
                            result = args[1]
                            mark_incoming(own_board, own_ships, coord_text, result)
                            print(f"Oponente atacou {coord_text}: {translate_result(result)}.")
                        elif command == CMD_ERROR:
                            print("Erro:", message.text)
                        elif command == CMD_GAME_OVER:
                            status = args[0]
                            if status == GAME_WIN:
                                print("Voce venceu.")
                            elif status == GAME_LOSE:
                                print("Voce perdeu.")
                            elif status == GAME_OPPONENT_LEFT:
                                print("Oponente desconectou. Voce venceu por abandono.")
                            else:
                                print(f"Fim de jogo: {status}.")
                            show_boards(own_board, shots_board, own_ships, enemy_ships_remaining)
                            return
    except ConnectionRefusedError:
        print(f"Nao foi possivel conectar ao servidor em {host}:{port}.")
    except OSError as error:
        print(f"Erro de conexao: {error}")
