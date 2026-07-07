Coord = tuple[int, int]

EMPTY = "."
SHIP = "S"
HIT = "H"
MISS = "M"

CLIENT_SHIP = "N"
CLIENT_HIT = "X"
CLIENT_MISS = "*"
CLIENT_SUNK = "F"

RESULT_MISS = "MISS"
RESULT_HIT = "HIT"
RESULT_SUNK = "SUNK"
ATTACK_RESULTS = {RESULT_MISS, RESULT_HIT, RESULT_SUNK}

DEFAULT_DIRECTIONS = {
    "H": "D",
    "V": "B",
}

DIRECTION_ALIASES = {
    "D": "D",
    "DIREITA": "D",
    "DIR": "D",
    "RIGHT": "D",
    "R": "D",
    "E": "E",
    "ESQUERDA": "E",
    "ESQ": "E",
    "LEFT": "E",
    "L": "E",
    "C": "C",
    "CIMA": "C",
    "UP": "C",
    "U": "C",
    "B": "B",
    "BAIXO": "B",
    "DOWN": "B",
}


def create_board(size: int) -> list[list[str]]:
    return [[EMPTY for _ in range(size)] for _ in range(size)]


def normalize_orientation(text: str) -> str:
    orientation = text.strip().upper()
    if orientation not in {"H", "V"}:
        raise ValueError("Orientacao invalida. Use H ou V.")
    return orientation


def normalize_direction(orientation: str, direction: str | None = None) -> str:
    orientation = normalize_orientation(orientation)

    if direction is None:
        return DEFAULT_DIRECTIONS[orientation]

    normalized = DIRECTION_ALIASES.get(direction.strip().upper())
    if normalized is None:
        raise ValueError("Direcao invalida. Use E/D para horizontal ou C/B para vertical.")

    if orientation == "H" and normalized not in {"E", "D"}:
        raise ValueError("Direcao invalida para horizontal. Use E ou D.")

    if orientation == "V" and normalized not in {"C", "B"}:
        raise ValueError("Direcao invalida para vertical. Use C ou B.")

    return normalized


def parse_coordinate(text: str, size: int) -> Coord:
    text = text.strip().upper()
    if len(text) < 2:
        raise ValueError("Coordenada invalida. Use algo como A1.")

    row_char = text[0]
    column_text = text[1:]

    if not row_char.isalpha() or not column_text.isdigit():
        raise ValueError("Coordenada invalida. Use algo como A1.")

    row = ord(row_char) - ord("A")
    col = int(column_text) - 1

    if row < 0 or row >= size or col < 0 or col >= size:
        raise ValueError("Coordenada fora do tabuleiro.")

    return row, col


def build_ship_cells(
    start_text: str,
    orientation: str,
    ship_size: int,
    board_size: int,
    direction: str | None = None,
) -> list[Coord]:
    row, col = parse_coordinate(start_text, board_size)
    orientation = normalize_orientation(orientation)
    direction = normalize_direction(orientation, direction)

    cells: list[Coord] = []
    for offset in range(ship_size):
        next_row = row
        next_col = col

        if orientation == "H":
            next_col = col + offset if direction == "D" else col - offset
        else:
            next_row = row + offset if direction == "B" else row - offset

        if next_row < 0 or next_row >= board_size or next_col < 0 or next_col >= board_size:
            raise ValueError("Navio fora do tabuleiro.")

        cells.append((next_row, next_col))

    return cells


def coord_to_text(row: int, col: int) -> str:
    return f"{chr(ord('A') + row)}{col + 1}"


def result_to_client_mark(result: str) -> str:
    result = result.strip().upper()
    if result == RESULT_MISS:
        return CLIENT_MISS
    if result == RESULT_SUNK:
        return CLIENT_SUNK
    if result == RESULT_HIT:
        return CLIENT_HIT
    raise ValueError(f"Resultado de ataque invalido: {result}")


def translate_result(result: str) -> str:
    return {
        RESULT_MISS: "agua",
        RESULT_HIT: "acertou um navio",
        RESULT_SUNK: "afundou um navio",
    }.get(result.strip().upper(), result)
