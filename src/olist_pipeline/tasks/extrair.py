import json
import shutil
from pathlib import Path

import kagglehub
import pandas as pd
import requests

from olist_pipeline.config import KAGGLE_DATASET, RAW_DIR, URL_IBGE_ESTADOS
from olist_pipeline.excecoes import ExtracaoError
from olist_pipeline.task import Task
from olist_pipeline.utils.decorators import retry
from olist_pipeline.utils.logger import get_logger

logger = get_logger()

# arquivos da Olist usados na pipeline e as colunas que não podem faltar em cada um.
# o de geolocalização ficou de fora: tem 1 milhão de linhas e não entra nas análises
ARQUIVOS_OLIST = {
    "olist_orders_dataset.csv": [
        "order_id",
        "customer_id",
        "order_status",
        "order_purchase_timestamp",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ],
    "olist_order_items_dataset.csv": ["order_id", "product_id", "seller_id", "price", "freight_value"],
    "olist_customers_dataset.csv": ["customer_id", "customer_unique_id", "customer_state"],
    "olist_products_dataset.csv": ["product_id", "product_category_name"],
    "olist_order_payments_dataset.csv": ["order_id", "payment_type", "payment_value"],
    "olist_order_reviews_dataset.csv": ["order_id", "review_score"],
    "olist_sellers_dataset.csv": ["seller_id", "seller_state"],
    "product_category_name_translation.csv": ["product_category_name", "product_category_name_english"],
}

ARQUIVO_ESTADOS = "estados_ibge.json"
MINIMO_LINHAS = 10_000


@retry(tentativas=3, espera=2, excecoes=(requests.RequestException,))
def buscar_estados():
    resposta = requests.get(URL_IBGE_ESTADOS, timeout=10)
    resposta.raise_for_status()
    return resposta.json()


class Extrair(Task):
    nome = "Extrair"

    def executar(self):
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        self.extrair_olist()
        self.extrair_estados()
        self.validar()

    def extrair_olist(self):
        faltando = [arquivo for arquivo in ARQUIVOS_OLIST if not (RAW_DIR / arquivo).exists()]
        if not faltando:
            logger.info("Extrair: arquivos da Olist já estão em data/raw, download ignorado")
            return

        try:
            pasta_download = Path(kagglehub.dataset_download(KAGGLE_DATASET))
        except Exception as erro:
            raise ExtracaoError(f"falha ao baixar o dataset do Kaggle: {erro}") from erro

        for arquivo in faltando:
            origem = pasta_download / arquivo
            if not origem.exists():
                raise ExtracaoError(f"{arquivo} não veio no download do Kaggle")
            shutil.copy(origem, RAW_DIR / arquivo)

        logger.info(f"Extrair: {len(faltando)} arquivo(s) copiados do Kaggle para data/raw")

    def extrair_estados(self):
        destino = RAW_DIR / ARQUIVO_ESTADOS

        try:
            estados = buscar_estados()
        except requests.RequestException as erro:
            tipo_erro = type(erro).__name__
            # se a API cair, dá pra seguir com o arquivo da última execução
            if destino.exists():
                logger.warning(f"Extrair: API do IBGE indisponível ({tipo_erro}), usando cópia local")
                return
            raise ExtracaoError(f"API do IBGE indisponível ({tipo_erro}) e não há cópia local") from erro

        if len(estados) != 27:
            raise ExtracaoError(f"API do IBGE retornou {len(estados)} estados, esperado 27")

        with open(destino, "w", encoding="utf-8") as f:
            json.dump(estados, f, ensure_ascii=False, indent=2)

    def validar(self):
        total = 0
        for arquivo, colunas in ARQUIVOS_OLIST.items():
            try:
                df = pd.read_csv(RAW_DIR / arquivo, usecols=colunas)
            except ValueError as erro:
                # o pandas levanta ValueError tanto para coluna ausente quanto para arquivo vazio/corrompido
                raise ExtracaoError(f"{arquivo} inválido: {erro}") from erro

            if df.empty:
                raise ExtracaoError(f"{arquivo} está vazio")

            logger.info(f"Extrair: {arquivo} - {len(df)} linhas")
            total += len(df)

        if total < MINIMO_LINHAS:
            raise ExtracaoError(f"apenas {total} linhas extraídas, mínimo exigido é {MINIMO_LINHAS}")

        logger.info(f"Extrair: total de {total} linhas nos arquivos da Olist")
