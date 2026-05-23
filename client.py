from batalha_naval.cli import parse_network_args
from batalha_naval.client_gui_app import run_client_gui


if __name__ == "__main__":
    args = parse_network_args("cliente grafico")
    run_client_gui(host=args.host, port=args.port)
