from dataclasses import dataclass
from typing import Iterable


CMD_WELCOME = "WELCOME"
CMD_INFO = "INFO"
CMD_PLACE = "PLACE"
CMD_PLACED = "PLACED"
CMD_START = "START"
CMD_WAIT = "WAIT"
CMD_YOUR_TURN = "YOUR_TURN"
CMD_SHOT_RESULT = "SHOT_RESULT"
CMD_INCOMING = "INCOMING"
CMD_ERROR = "ERROR"
CMD_GAME_OVER = "GAME_OVER"
CMD_ATTACK = "ATTACK"

GAME_WIN = "WIN"
GAME_LOSE = "LOSE"
GAME_OPPONENT_LEFT = "OPPONENT_LEFT"


@dataclass(frozen=True)
class ProtocolMessage:
    command: str
    args: tuple[str, ...]
    raw: str

    @property
    def text(self) -> str:
        return " ".join(self.args)


def parse_message(line: str) -> ProtocolMessage:
    raw = line.strip()
    if not raw:
        raise ValueError("Mensagem vazia.")

    parts = raw.split()
    return ProtocolMessage(command=parts[0].upper(), args=tuple(parts[1:]), raw=raw)


def build_message(command: str, *args: object) -> str:
    tokens = [command.upper()]
    for arg in args:
        text = str(arg)
        if "\n" in text or "\r" in text:
            raise ValueError("Mensagem nao pode conter quebra de linha.")
        if text:
            tokens.append(text)
    return " ".join(tokens)


def require_arg_count(message: ProtocolMessage, allowed_counts: Iterable[int], usage: str) -> None:
    if len(message.args) not in set(allowed_counts):
        raise ValueError(f"Use: {usage}")
