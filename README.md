# Batalha Naval Distribuido

Projeto da faculdade da materia Sistemas Distribuidos.

MVP em Python usando sockets TCP.

## Arquitetura

- 1 servidor central
- 2 clientes
- comunicacao TCP em texto
- interface via terminal ou grafica
- cliente grafico em PySide6
- servidor e cliente terminal com biblioteca padrao

## Estrutura

- `server.py`: ponto de entrada do servidor
- `client.py`: ponto de entrada do cliente grafico
- `client_terminal.py`: ponto de entrada opcional do cliente em terminal
- `requirements.txt`: dependencia do cliente grafico
- `pyproject.toml`: metadados e comandos instalaveis opcionais
- `batalha_naval/config.py`: configuracoes do projeto
- `batalha_naval/game.py`: regras e funcoes compartilhadas do tabuleiro
- `batalha_naval/protocol.py`: parser e construtor das mensagens TCP
- `batalha_naval/server_app.py`: fluxo principal do servidor
- `batalha_naval/client_app.py`: fluxo principal do cliente
- `batalha_naval/client_gui_app.py`: interface grafica compacta com PySide6
- `tests/`: testes automatizados com `unittest`
- `agents.md`: diretrizes do projeto

## Regras do MVP

- tabuleiro 5x5
- 2 jogadores
- navios de tamanhos 2 e 3
- o servidor controla conexao, posicionamento, turnos e vitoria

## Protocolo basico

O protocolo usa uma linha de texto por mensagem.

Mensagens do servidor:

- `WELCOME <jogador> <tamanho_tabuleiro>`
- `INFO <texto>`
- `PLACE <tamanho_navio>`
- `PLACED <coordenada> <H|V> <E|D|C|B> <tamanho_navio>`
- `START`
- `WAIT`
- `YOUR_TURN`
- `SHOT_RESULT <coordenada> <MISS|HIT|SUNK>`
- `INCOMING <coordenada> <MISS|HIT|SUNK>`
- `ERROR <texto>`
- `GAME_OVER <WIN|LOSE|OPPONENT_LEFT>`

Mensagens do cliente:

- `PLACE <coordenada> <H|V> <E|D|C|B>`
- `ATTACK <coordenada>`

Exemplos:

- `PLACE A1 H D`
- `PLACE C4 V C`
- `ATTACK B3`

Sentidos aceitos:

- horizontal: `E` para esquerda e `D` para direita
- vertical: `C` para cima e `B` para baixo

## Instalacao

Para usar o cliente grafico, instale a dependencia:

```powershell
py -m pip install -r requirements.txt
```

Opcionalmente, instale o projeto em modo editavel com suporte a GUI:

```powershell
py -m pip install -e .[gui]
```

Se quiser usar apenas o servidor e o cliente de terminal, a biblioteca padrao continua suficiente.

## Como executar

Abra 3 terminais na pasta do projeto.

### Teste local na mesma maquina

Terminal 1:

```powershell
py server.py
```

Terminal 2:

```powershell
py client.py
```

Terminal 3:

```powershell
py client.py
```

Tambem e permitido misturar os clientes na mesma partida:

Terminal 2:

```powershell
py client_terminal.py
```

Terminal 3:

```powershell
py client.py
```

### Teste em computadores diferentes na mesma rede

No computador que sera o servidor:

```powershell
py server.py --host 0.0.0.0 --port 5000
```

Nos computadores clientes, usando o IP do computador servidor na rede local:

```powershell
py client.py --host 192.168.0.10 --port 5000
```

Se quiser usar o cliente em terminal:

```powershell
py client_terminal.py --host 192.168.0.10 --port 5000
```

Observacoes:

- `127.0.0.1` funciona apenas na mesma maquina
- `0.0.0.0` deve ser usado no servidor para aceitar conexoes da rede local
- nos clientes, use o IP real do servidor na rede
- a porta padrao continua sendo `5000`

### Comandos instalaveis opcionais

Se o projeto foi instalado com `pip install -e .[gui]`, tambem e possivel executar:

```powershell
batalha-naval-server
batalha-naval-client
batalha-naval-terminal
```

## Como testar

Para rodar os testes automatizados:

```powershell
py -m unittest discover -s tests
```

Para uma checagem rapida de sintaxe:

```powershell
py -m py_compile server.py client.py client_terminal.py batalha_naval/*.py tests/*.py
```

Para testar uma partida manualmente:

1. Inicie o servidor.
2. Conecte o Cliente 1.
3. Conecte o Cliente 2.
4. No cliente grafico, clique para posicionar os navios e atacar.
5. Se usar o cliente de terminal, posicione com entradas como `A1 H D` ou `C4 V C` e ataque com coordenadas como `C4`.
6. O jogo termina quando todos os navios de um jogador forem destruidos.

## Como usar a interface grafica

1. Inicie o servidor com `py server.py`.
2. Abra um ou dois clientes graficos com `py client.py`.
3. Confira ou edite os campos `Host` e `Porta` em cada janela e clique em `Conectar`.
4. Depois de conectado, os campos de rede ficam bloqueados ate clicar em `Desconectar`.
5. Quando o servidor pedir posicionamento, escolha `Horizontal` ou `Vertical`, depois o sentido (`Esquerda`, `Direita`, `Cima` ou `Baixo`) e clique na celula desejada.
6. Quando for sua vez, clique em uma celula do tabuleiro inimigo para atacar.
7. O botao `Mostrar eventos` abre ou fecha o log da partida.
8. Ao final, use `Nova partida` para reconectar e jogar novamente.

Durante a partida, a interface mostra quantos navios ainda restam para voce e para o inimigo. Um navio afundado aparece com `F`.

## Partidas mistas

O servidor aceita qualquer combinacao entre os dois clientes atuais:

- `client.py` + `client.py`
- `client_terminal.py` + `client.py`

Quem conectar primeiro sera o `Jogador 1`. Quem conectar depois sera o `Jogador 2`.

Como o protocolo e o mesmo para os dois clientes, a partida funciona normalmente mesmo com interfaces diferentes.

## Robustez

- O servidor trata desconexao no meio da partida e avisa o outro jogador com `GAME_OVER OPPONENT_LEFT`.
- Depois que uma partida termina, o servidor fecha os clientes daquela partida e volta a aguardar dois novos jogadores.
- Cada cliente valida coordenadas e posicionamento antes de enviar as jogadas principais.
