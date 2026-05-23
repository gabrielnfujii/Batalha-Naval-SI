from batalha_naval.cli import parse_network_args
from batalha_naval.client_app import run_client


if __name__ == "__main__":
    args = parse_network_args("cliente terminal")
    run_client(host=args.host, port=args.port)
