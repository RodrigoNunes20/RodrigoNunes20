# Turno | Operações de TI

**Nova versão:** [Turno Central — API REST + SQLite](central/README.md). Inclui banco persistente, fluxo de atribuição e resolução, movimentação de equipamentos, exportação CSV e testes de integração HTTP. Abaixo está a documentação da demonstração original em HTML autônomo.

Qual chamado atender primeiro quando o Wi-Fi da recepção cai e um computador de vendas apresenta falha no ERP? Esta simulação reúne a fila de suporte, o inventário e a análise de prazo. Os três incidentes iniciais são fictícios.

**[Baixar a interface em HTML](https://github.com/RodrigoNunes20/RodrigoNunes20/raw/refs/heads/main/operacoes/index.html)** · [Análise SQL](indicadores.py) · [Diagnóstico local](diagnostico.py)

Abra o HTML salvo em um navegador moderno com armazenamento local habilitado. Para usar todos os módulos, baixe o repositório e execute na pasta operacoes com Python 3.10 ou superior.

## Demonstração em três etapas

1. Filtre por **Vencidos**. O ponto de acesso AP-02 está há três horas sem serviço. O prazo P1 é de duas horas. Assuma o chamado e consulte o histórico.
2. Simule a confirmação da recuperação com a recepção. Registre no encerramento o alcance da falha, o teste de reconexão e o resultado. O chamado sai da fila pendente, mas o atraso continua no relatório.
3. Em **Inventário**, registre NB-04 no RH e transfira para Compras. Abra um chamado para esse equipamento. Exporte o JSON e salve na pasta do projeto.

~~~sh
python indicadores.py turno.json > indicadores.csv
~~~

O relatório usa SQLite em memória. A consulta agrupa por prioridade, calcula o tempo médio de resolução e divide os resolvidos no prazo pelos resolvidos. No exemplo, P1 fica em 0%. Sem resolução, a taxa fica vazia. Os prazos P1/P2/P3 são de 2/8/24 horas corridas. A fila ordena pelo vencimento mais próximo.

## Caderno de suporte N1

| Sintoma | Como investigar | Quando encaminhar |
|---|---|---|
| Wi-Fi conectado sem acesso | Verifique se outro aparelho da mesma área falha. Confira IP e gateway com ipconfig no Windows ou ip route e ip addr no Linux. Compare acesso por nome e resolução DNS com nslookup. | Se vários aparelhos falharem, registre horário, setor e testes para a equipe de redes. |
| ERP fecha ao emitir pedido | Anote mensagem e versão. Confira se a operação foi gravada antes de repetir e compare com outro usuário autorizado em ambiente de teste. | Se reproduzível, envie passos e evidências sem dados do cliente para a equipe do sistema. |
| Computador lento | Execute o diagnóstico abaixo na unidade afetada e compare com o uso de memória e CPU no Gerenciador de Tarefas ou top. | Se o problema persistir com espaço disponível, encaminhe os horários e as medições. |

~~~sh
python diagnostico.py . --limite 15
~~~

O utilitário consulta o volume da pasta e a versão do sistema. Não remove arquivos. Código de saída 0 indica espaço suficiente, 1 indica alerta e 2 indica erro. Pouco espaço é uma hipótese a investigar.

## Verificação

~~~sh
python -m unittest test_metricas
node test.cjs > exemplo.json
python indicadores.py exemplo.json
~~~

Use Node 20+ para simular os eventos da interface. Para o teste adicional em navegador, execute em ambiente virtual:

~~~sh
python -m pip install playwright
python -m playwright install chromium
python test_ui.py
~~~

## Limites

Protótipo individual com apoio de IA. Use dados fictícios e uma aba por vez. Os registros ficam no navegador e podem desaparecer ao limpar os dados ou mudar de origem. O JSON serve para análise e inclui as transferências. Não há importação, autenticação ou sincronização entre técnicos. Para uso em equipe seriam necessários armazenamento central, controle de acesso e tratamento de edições concorrentes.
