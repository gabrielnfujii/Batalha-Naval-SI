import socket

from batalha_naval.config import HOST, PORT
from batalha_naval.game import build_ship_cells, create_board, normalize_direction, parse_coordinate


def render_board(board: list[list[str]]) -> str:
    header = "  " + " ".join(str(index + 1) for index in range(len(board)))
    lines = [header]

    for row_index, row in enumerate(board):
        label = chr(ord("A") + row_index)
        lines.append(f"{label} " + " ".join(row))

    return "\n".join(lines)


def show_boards(own_board: list[list[str]], shots_board: list[list[str]]) -> None:
    print()
    print("Seu tabuleiro:")
    print(render_board(own_board))
    print()
    print("Seus ataques:")
    print(render_board(shots_board))
    print()


def mark_ship(board: list[list[str]], start_text: str, orientation: str, ship_size: int, direction: str | None = None) -> None:
    for row, col in build_ship_cells(start_text, orientation, ship_size, len(board), direction=direction):
        board[row][col] = "N"


def mark_shot(board: list[list[str]], coord_text: str, result: str) -> None:
    row, col = parse_coordinate(coord_text, len(board))
    board[row][col] = "*" if result == "MISS" else "X"


def mark_incoming(board: list[list[str]], coord_text: str, result: str) -> None:
    row, col = parse_coordinate(coord_text, len(board))
    board[row][col] = "*" if result == "MISS" else "X"


def prompt_placement(ship_size: int, board_size: int) -> str:
    while True:
        raw = input(f"Posicione o navio de tamanho {ship_size} (ex: A1 H R): ").strip().upper()
        parts = raw.split()

        if len(parts) not in {2, 3}:
            print("Entrada invalida. Use algo como A1 H R.")
            continue

        coord_text, orientation = parts[:2]
        direction = parts[2] if len(parts) == 3 else None

        try:
            parse_coordinate(coord_text, board_size)
            normalized_direction = normalize_direction(orientation, direction)
            build_ship_cells(coord_text, orientation, ship_size, board_size, direction=normalized_direction)
        except ValueError:
            print("Entrada invalida. Use algo como A1 H R.")
            continue

        return f"PLACE {coord_text} {orientation} {normalized_direction}"


def prompt_attack(board_size: int) -> str:
    while True:
        raw = input("Digite o ataque (ex: B3): ").strip().upper()

        try:
            parse_coordinate(raw, board_size)
        except ValueError:
            print("Coordenada invalida. Use algo como B3.")
            continue

        return f"ATTACK {raw}"


def translate_result(result: str) -> str:
    return {
        "MISS": "agua",
        "HIT": "acertou um navio",
        "SUNK": "afundou um navio",
    }.get(result, result)


def run_client(host: str = HOST, port: int = PORT) -> None:
    own_board: list[list[str]] = []
    shots_board: list[list[str]] = []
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

                        parts = line.split()
                        command = parts[0]

                        if command == "WELCOME":
                            board_size = int(parts[2])
                            own_board = create_board(board_size)
                            shots_board = create_board(board_size)
                            print(f"Conectado como Jogador {parts[1]}. Tabuleiro {board_size}x{board_size}.")
                        elif command == "INFO":
                            print(" ".join(parts[1:]))
                        elif command == "PLACE":
                            show_boards(own_board, shots_board)
                            ship_size = int(parts[1])
                            writer.write(prompt_placement(ship_size, board_size) + "\n")
                            writer.flush()
                        elif command == "PLACED":
                            coord_text = parts[1]
                            orientation = parts[2]
                            direction = parts[3] if len(parts) >= 5 else None
                            ship_size = int(parts[4] if len(parts) >= 5 else parts[3])
                            mark_ship(own_board, coord_text, orientation, ship_size, direction)
                            if direction is None:
                                print(f"Navio posicionado em {coord_text} {orientation}.")
                            else:
                                print(f"Navio posicionado em {coord_text} {orientation} {direction}.")
                        elif command == "START":
                            print("A partida comecou.")
                            show_boards(own_board, shots_board)
                        elif command == "WAIT":
                            print("Aguardando o turno do outro jogador...")
                        elif command == "YOUR_TURN":
                            show_boards(own_board, shots_board)
                            writer.write(prompt_attack(board_size) + "\n")
                            writer.flush()
                        elif command == "SHOT_RESULT":
                            coord_text = parts[1]
                            result = parts[2]
                            mark_shot(shots_board, coord_text, result)
                            print(f"Ataque em {coord_text}: {translate_result(result)}.")
                        elif command == "INCOMING":
                            coord_text = parts[1]
                            result = parts[2]
                            mark_incoming(own_board, coord_text, result)
                            print(f"Oponente atacou {coord_text}: {translate_result(result)}.")
                        elif command == "ERROR":
                            print("Erro:", " ".join(parts[1:]))
                        elif command == "GAME_OVER":
                            status = parts[1]
                            print("Voce venceu." if status == "WIN" else "Voce perdeu.")
                            show_boards(own_board, shots_board)
                            return
    except ConnectionRefusedError:
        print(f"Nao foi possivel conectar ao servidor em {host}:{port}.")
    except OSError as error:
        print(f"Erro de conexao: {error}")
