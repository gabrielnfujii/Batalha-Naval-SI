import argparse

from batalha_naval.config import HOST, PORT


def parse_network_args(role: str) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=f"Batalha Naval - {role}")

    if role == "servidor":
        host_help = "Endereco para o servidor escutar. Use 0.0.0.0 para aceitar conexoes da rede local."
    else:
        host_help = "Endereco do servidor. Use 127.0.0.1 localmente ou o IP do servidor na rede."

    parser.add_argument("--host", default=HOST, help=host_help)
    parser.add_argument("--port", type=int, default=PORT, help="Porta TCP usada pela partida.")
    return parser.parse_args()


def main_server() -> None:
    from batalha_naval.server_app import run_server

    args = parse_network_args("servidor")
    run_server(host=args.host, port=args.port)


def main_client_gui() -> None:
    from batalha_naval.client_gui_app import run_client_gui

    args = parse_network_args("cliente grafico")
    run_client_gui(host=args.host, port=args.port)


def main_client_terminal() -> None:
    from batalha_naval.client_app import run_client

    args = parse_network_args("cliente terminal")
    run_client(host=args.host, port=args.port)
