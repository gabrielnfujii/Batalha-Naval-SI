from batalha_naval.cli import parse_network_args
from batalha_naval.server_app import run_server


if __name__ == "__main__":
    args = parse_network_args("servidor")
    run_server(host=args.host, port=args.port)
