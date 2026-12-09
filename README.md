# Pipeline Olist

Projeto da disciplina de Linguagem de Programação para Engenharia de Dados (pós-graduação em Engenharia de Dados, UNIFOR).

Pipeline de dados em Python (extração -> transformação -> carga) usando o dataset público de e-commerce da Olist
e a API de localidades do IBGE.

## Sobre o projeto

Esse pipeline tem o objetivo de extrair, transformar e carregar os dados do dataset Brazilian E-Commerce da Olist,
enriquecidos com dados do IBGE. O resultado final é gravado em arquivos CSV e em tabelas de um banco SQLite.

## Fontes de dados

| Fonte | Formato | Uso |
|---|---|---|
| [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (Kaggle) | CSV | pedidos, itens, clientes, produtos, vendedores, pagamentos, avaliações e tradução das categorias |
| [API de localidades do IBGE](https://servicodados.ibge.gov.br/api/docs/localidades) | JSON | nome do estado e região de cada UF |

Os 8 arquivos da Olist somam cerca de 550 mil linhas. O arquivo de geolocalização não é usado: tem 1 milhão de linhas
e não entra em nenhuma das análises.

Os dados não ficam no repositório, a própria pipeline baixa tudo na etapa de extração.

## Estrutura

```
Pipeline_Olist_kaggle_Unifor/
├── src/
│   ├── main.py                    # executável principal
│   └── olist_pipeline/            # pacote
│       ├── config.py              # caminhos, URLs e nomes de arquivos
│       ├── excecoes.py            # exceções da pipeline
│       ├── task.py                # classe base Task
│       ├── pipeline.py            # classe Pipeline
│       ├── tasks/
│       │   ├── extrair.py
│       │   ├── transformar.py
│       │   └── carregar.py
│       └── utils/
│           ├── logger.py          # log em arquivo
│           └── decorators.py      # registrar_execucao e retry
├── data/
│   ├── raw/                       # dados brutos (CSVs da Olist + JSON do IBGE)
│   ├── stage/                     # vendas.parquet
│   └── output/                    # tabelas analíticas em CSV + olist.db (SQLite)
├── logs/
│   └── execucao.log
├── pyproject.toml
├── requirements.txt
└── README.md
```

## Como executar

Requer Python 3.10 ou superior.

```bash
git clone https://github.com/Batman-Ne/Pipeline_Olist_kaggle_Unifor.git
cd Pipeline_Olist_kaggle_Unifor

python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux/Mac

pip install -r requirements.txt
pip install -e .

python src/main.py
```

O download do Kaggle é feito com o `kagglehub` e não precisa de login. Na primeira execução ele baixa cerca de 43 MB;
nas seguintes, se os arquivos já estiverem em `data/raw`, o download é ignorado.

Saída no terminal:

```
Executando tarefa: Extrair
Tarefa Extrair finalizada com sucesso.

Executando tarefa: Transformar
Tarefa Transformar finalizada com sucesso.

Executando tarefa: Carregar
Tarefa Carregar finalizada com sucesso.
```

### Desenvolvimento

O projeto usa [pre-commit](https://pre-commit.com/) com o [ruff](https://docs.astral.sh/ruff/) para lint e
formatação. Os hooks rodam a cada commit.

```bash
pip install -e .[dev]
pre-commit install
pre-commit run --all-files    # para rodar manualmente em todos os arquivos
```

## Etapas

### Extrair

- Baixa o dataset da Olist com `kagglehub` e copia os CSVs para `data/raw`.
- Busca os estados na API do IBGE e salva em `data/raw/estados_ibge.json`. A chamada tem `@retry` (3 tentativas);
  se a API estiver fora, a pipeline segue com o arquivo da última execução.
- Valida se cada arquivo tem as colunas obrigatórias, se não está vazio e se o total passa de 10 mil linhas.

### Transformar

Gera `data/stage/vendas.parquet`, com uma linha por item vendido.

- Mantém só pedidos com status `delivered` e com data de entrega.
- Calcula `dias_entrega`, `dias_atraso` (negativo = chegou antes do previsto), `entregue_no_prazo` e `ano_mes`.
- Traduz as categorias; produtos sem categoria viram `sem_categoria`.
- Pagamentos: soma por pedido, a forma principal é a de maior valor.
- Avaliações: média da nota quando o pedido tem mais de uma.
- Adiciona estado e região do cliente (IBGE) e se a venda foi interestadual.

### Carregar

Gera três tabelas em `data/output`, em CSV e no banco SQLite `olist.db`:

| Tabela | Conteúdo |
|---|---|
| `vendas_mensais` | pedidos, itens, faturamento e ticket médio por mês |
| `entregas_por_uf` | prazo médio, % de pedidos no prazo e nota média por estado |
| `ranking_categorias` | faturamento, itens vendidos, peso do frete e nota média por categoria |

## Tópicos da disciplina

- **Orientação a objetos e modularização**: `Task` é uma classe abstrata; `Extrair`, `Transformar` e `Carregar`
  herdam dela e implementam `executar()`. A `Pipeline` recebe a lista de tarefas e roda em ordem.
- **Decorators**: `@registrar_execucao` mede o tempo e grava o status de cada tarefa no log; `@retry` repete a
  chamada à API do IBGE em caso de falha de rede.
- **Padrões de projeto**: o método `rodar()` da `Task` segue o Template Method: a parte comum (log, tempo,
  tratamento de erro) fica na classe base e cada tarefa só implementa o seu `executar()`.
- **Tratamento de exceções**: `PipelineError` e as filhas `ExtracaoError`, `TransformacaoError` e `CargaError`.
  Erros de bibliotecas (rede, arquivo ausente, coluna faltando, chave duplicada no merge) são capturados e
  relançados com uma mensagem mais clara. A pipeline para na primeira tarefa que falha.
- **Pacote Python**: `pyproject.toml` com o pacote `olist_pipeline`, instalável com `pip install -e .`.
- **Logs**: `logs/execucao.log` registra o status e o tempo de cada tarefa, além de detalhes como linhas lidas e
  registros descartados.

Exemplo do log:

```
[2026-12-07 22:07:51] Extrair: OK - 1.130s
[2026-12-07 22:07:55] Transformar: 2971 de 99441 pedidos descartados (não entregues ou sem data de entrega)
[2026-12-07 22:07:55] Transformar: OK - 4.058s
[2026-12-07 22:07:55] Carregar: 3 tabelas gravadas em olist.db
[2026-12-07 22:07:55] Carregar: OK - 0.478s
```

Em caso de erro:

```
[2026-12-07 21:16:01] Extrair: ERRO - 0.000s - API do IBGE indisponível (ConnectionError) e não há cópia local
[2026-12-07 21:16:01] Pipeline interrompida na tarefa Extrair
```

## Resultados

Os números abaixo vêm das tabelas geradas na etapa de carga.

- **Atraso e satisfação**: pedidos entregues com atraso têm nota média de 2,27, contra 4,29 dos entregues no prazo.
  Foi o resultado mais claro da análise.
- **Pontualidade geral**: 93,2% dos pedidos chegaram no prazo, com mediana de 10 dias de entrega.
- **Diferenças regionais**:
  - SP é o estado com entrega mais rápida, 8,3 dias em média;
  - Roraima é o mais lento, com 29 dias;
  - Alagoas tem a pior pontualidade, com 78,6% dos pedidos no prazo;
  - o Sudeste concentra 68,6% dos pedidos.
- **Frete**: 63,8% das vendas são interestaduais, com frete médio de R$ 23,63, contra R$ 13,45 quando cliente e
  vendedor estão no mesmo estado.
- **Black Friday**: em novembro de 2017 os pedidos saltaram de 4.478 (outubro) para 7.288, alta de 63%.
- **Categorias**: beleza e saúde lidera em faturamento. Em cama, mesa e banho, o frete chega a quase 20% do preço.
- **Pagamento**: 75,5% dos pedidos foram pagos com cartão de crédito e 19,9% com boleto.

## Decisões e limitações

- **Só pedidos entregues**: como a análise é focada em entrega, pedidos cancelados ou ainda em trânsito ficaram de
  fora (2.971 pedidos, cerca de 3% do total).
- **Granularidade por item**: a stage tem uma linha por item vendido. Nas análises por pedido, as linhas repetidas
  do mesmo pedido são removidas antes de calcular as médias.
- **Período**: 2016 tem poucos pedidos, então as análises mensais fazem mais sentido a partir de 2017.
