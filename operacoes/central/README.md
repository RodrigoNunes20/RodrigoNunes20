# Turno Central — Service Desk + inventário

Laboratório de atendimento N1, com interface web, API REST e banco SQLite persistente. Projeto de portfólio criado com auxílio de IA, usando exclusivamente dados demonstrativos.

## Cenário

Uma pequena empresa precisa organizar incidentes, controlar notebooks e pontos de acesso, registrar o que foi feito e acompanhar o cumprimento do SLA. A central permite abrir chamados, filtrar por prioridade e situação, atribuir um técnico, adicionar evidências e encerrar com solução documentada. O estoque de TI registra movimentação entre setores.

## Execute em dois passos

Requisitos: Python 3.10 ou posterior e um navegador. Sem instalação de pacotes nem serviços externos.

```sh
cd operacoes
python -m central.server --demo
```

Abra http://127.0.0.1:8080. Três incidentes fictícios aparecem na primeira execução. Para abrir o banco existente novamente, execute sem a opção `--demo`. Para começar com outro banco use `--db outra-base.sqlite3`.

**Demonstração de cinco minutos**

1. Filtre os chamados vencidos. O AP-02 está com prioridade P1 e ultrapassou as duas horas previstas.
2. Abra os detalhes e assuma o incidente com o técnico Ana. Adicione uma nota com uma evidência de diagnóstico.
3. Resolva usando o mesmo técnico e uma solução. A taxa de SLA contabiliza o encerramento como atrasado.
4. Cadastre NB-05 no inventário e transfira para outro setor. Confira a movimentação.
5. Exporte o CSV e abra no Excel. O relatório mantém o chamado, seu prazo e os registros de encerramento.
6. Reinicie o programa. O banco mantém chamados e movimentações.

## Arquitetura

```mermaid
flowchart TD
    UI["Interface web"]
    HTTP["API HTTP e validação"]
    DB["SQLite"]
    CSV["CSV de chamados"]
    UI --> HTTP
    HTTP --> DB
    HTTP --> CSV
```

```mermaid
erDiagram
    ASSETS ||--o{ TICKETS : vincula
    ASSETS ||--o{ MOVEMENTS : registra
    TICKETS ||--o{ EVENTS : possui
```

- Interface: HTML sem frameworks, CSS responsivo, JavaScript com Fetch API.
- Backend: Python, servidor HTTP local, JSON, status HTTP, validações de entrada.
- Persistência: chaves primárias e estrangeiras, consultas parametrizadas, índices e transações de escrita. A transação impede duas atribuições concorrentes ao mesmo chamado.
- Indicadores: contagem da fila, chamados vencidos, resolvidos e percentual resolvido no prazo. SLA de 2, 8 ou 24 horas corridas para P1, P2 ou P3. A taxa exclui os pendentes e fica vazia quando não há encerramentos.

## API

| Método | Rota | Função |
|---|---|---|
| GET | /api/tickets | Lista, busca por q, filtros state, priority e overdue=1 |
| POST | /api/tickets | Abre chamado |
| GET | /api/tickets/{id} | Consulta detalhes e histórico |
| POST | /api/tickets/{id}/events | Registra ação assume, note ou resolve |
| GET | /api/assets | Inventário com chamados pendentes |
| POST | /api/assets | Cadastra patrimônio |
| POST | /api/assets/{code}/move | Transfere patrimônio |
| GET | /api/movements | Histórico de transferências |
| GET | /api/metrics | Indicadores agregados |
| GET | /api/tickets.csv | Exportação CSV |

Exemplo de chamada após iniciar o servidor:

```sh
curl http://127.0.0.1:8080/api/metrics
```

O JSON de criação exige `title`, `description`, `asset`, `requester`, `priority` e `category`. O campo asset precisa existir. Ações exigem `actor`, `action` e `note`. Respostas usam 201 (criado), 400 (entrada inválida), 404 (recurso inexistente) e 409 (conflito de estado ou duplicidade). CSV usa UTF-8 com BOM e protege texto que pode ser interpretado como fórmula.

## Qualidade

Na pasta operacoes:

```sh
python -m unittest central.test_server -v
```

Os testes executam requisições HTTP reais em localhost com banco temporário. Cobrem resolução e persistência, SLA no limite, vencimento, transferência e duplicidade, busca, CSV, validação de origem e atribuição concorrente. Não exigem credenciais nem rede externa. Teste de sintaxe do cliente com `node --check central/app.js`.

## Limitações

Este é um laboratório local, não uma aplicação de produção. A identificação do técnico é informada por texto e não constitui autenticação. O servidor escuta em 127.0.0.1. Não exponha a porta à internet. Uma implantação corporativa exigiria autenticação, autorização por papel, proteção de dados, backups, servidor de produção, observabilidade e testes de navegador. O prazo usa horas corridas, sem calendário comercial. O CSV não inclui o texto integral do histórico, que permanece disponível na interface e API. Os testes HTTP passaram localmente. O workflow inclui um teste em Chromium de cadastro, encerramento, transferência e layout responsivo; confira o status em Actions antes de considerar a interface validada.

A versão anterior em HTML autônomo segue disponível em [index.html](../index.html) para demonstração sem servidor. Não compartilha o banco da Central.

Para executar o teste de navegador localmente, instale o Playwright em ambiente virtual e o Chromium com `python -m playwright install chromium`, então execute `python -m unittest central.test_browser -v` na pasta operacoes.
