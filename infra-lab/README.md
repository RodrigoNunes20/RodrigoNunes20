# Checkup N1

Laboratório de diagnóstico de suporte técnico. Reúne evidências de armazenamento, resolução de nomes e conectividade TCP para registrar incidentes com uma próxima etapa de investigação.

## Uso

Python 3.10+, Windows ou Linux. A coleta não solicita privilégios administrativos, não altera a máquina e não envia relatório a serviços externos.

```sh
cd infra-lab
python checkup.py --threshold 15
python checkup.py --format json -o evidencias.json
```

Para testar conectividade, informe somente um destino e porta que tenha autorização para verificar. O exemplo abaixo usa um serviço local na porta 8080. Pode ser a Central Turno do mesmo portfólio.

```sh
python checkup.py --host 127.0.0.1 --port 8080 --format md -o chamado-001.md
```

Sem `--host` a ferramenta não faz consultas DNS ou conexões. O relatório evita coletar nome de usuário, endereço IP da estação, serial, arquivos pessoais e credenciais. O destino explicitamente informado aparece no relatório — revise antes de compartilhá-lo. Arquivos existentes não são sobrescritos.

## Casos de treinamento

| Resultado da coleta | Hipótese a investigar | Ação de suporte |
|---|---|---|
| Disco abaixo do limite | Volume pode estar próximo da capacidade | Medir consumo, consultar política de limpeza e solicitar autorização antes de remover arquivos |
| DNS falhou | Nome incorreto ou problema de resolução | Validar nome, comparar outro dispositivo, registrar erro de nslookup |
| DNS OK e TCP falhou | Serviço indisponível, rota ou firewall | Confirmar porta, alcance, horário e encaminhar evidências |
| DNS e TCP OK, aplicação falha | Erro em camada superior | Verificar mensagem, autenticação, logs autorizados e reprodução |

DNS não confirma conectividade. TCP não confirma HTTP, autenticação nem funcionamento completo do serviço. O timeout controla apenas a conexão TCP após a resolução; o resolvedor do sistema tem seu próprio limite.

Comandos de investigação complementares (execute em ambiente autorizado):

| Windows | Linux | Finalidade |
|---|---|---|
| ipconfig /all | ip addr; ip route | Conferir interfaces e rota |
| nslookup nome-do-servico | getent hosts nome-do-servico | Investigar resolução de nomes |
| Test-NetConnection nome-do-servico -Port 443 | ss -lnt | Teste de porta a partir do cliente / lista de portas locais |
| Get-Volume | df -h | Avaliar espaço em disco |

Os exemplos orientam o diagnóstico. Não representam trabalho executado em uma empresa.

## Testes

```sh
python -m unittest -v
```

Seis testes cobrem limites de disco, erro de leitura, falha DNS simulada, conexão TCP real a uma porta local, recusa simulada, validação de entrada e proteção contra sobrescrita. Não dependem de acesso à internet. Saída 0: sem alerta. 1: há alertas. 2: erro de entrada, leitura ou gravação. A execução foi verificada em Linux; o script usa biblioteca padrão multiplataforma, mas precisa de validação em Windows.

## Estrutura

- checkup.py — coleta, validação, relatórios Markdown/JSON e códigos de saída.
- test_checkup.py — testes unitários e de integração local.

Projeto pessoal demonstrativo com auxílio de IA.
