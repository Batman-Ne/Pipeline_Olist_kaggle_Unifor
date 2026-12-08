from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]

DATA_DIR = RAIZ / "data"
RAW_DIR = DATA_DIR / "raw"
STAGE_DIR = DATA_DIR / "stage"
OUTPUT_DIR = DATA_DIR / "output"

LOG_DIR = RAIZ / "logs"
ARQUIVO_LOG = LOG_DIR / "execucao.log"

KAGGLE_DATASET = "olistbr/brazilian-ecommerce"
URL_IBGE_ESTADOS = "https://servicodados.ibge.gov.br/api/v1/localidades/estados"

ARQ_PEDIDOS = "olist_orders_dataset.csv"
ARQ_ITENS = "olist_order_items_dataset.csv"
ARQ_CLIENTES = "olist_customers_dataset.csv"
ARQ_PRODUTOS = "olist_products_dataset.csv"
ARQ_PAGAMENTOS = "olist_order_payments_dataset.csv"
ARQ_AVALIACOES = "olist_order_reviews_dataset.csv"
ARQ_VENDEDORES = "olist_sellers_dataset.csv"
ARQ_TRADUCAO = "product_category_name_translation.csv"
ARQ_ESTADOS = "estados_ibge.json"

ARQ_STAGE = "vendas.parquet"
ARQ_BANCO = "olist.db"
