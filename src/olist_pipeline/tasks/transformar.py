import json

import pandas as pd

from olist_pipeline import config
from olist_pipeline.config import RAW_DIR, STAGE_DIR
from olist_pipeline.excecoes import TransformacaoError
from olist_pipeline.task import Task
from olist_pipeline.utils.logger import get_logger

logger = get_logger()

# cada linha da stage é um item vendido, com os dados do pedido, cliente, vendedor,
# pagamento e avaliação. As colunas do pedido se repetem quando ele tem mais de um item
COLUNAS_STAGE = [
    "pedido_id",
    "item",
    "produto_id",
    "categoria",
    "categoria_en",
    "preco",
    "frete",
    "cliente_id",
    "uf_cliente",
    "estado_cliente",
    "regiao_cliente",
    "vendedor_id",
    "uf_vendedor",
    "venda_interestadual",
    "data_compra",
    "ano_mes",
    "data_entrega",
    "data_estimada",
    "dias_entrega",
    "dias_atraso",
    "entregue_no_prazo",
    "valor_pago",
    "forma_pagamento",
    "parcelas",
    "nota_avaliacao",
]


class Transformar(Task):
    nome = "Transformar"

    def executar(self):
        try:
            vendas = self.montar_vendas()
        except pd.errors.MergeError as erro:
            # o validate="many_to_one" dos merges cai aqui se alguma chave vier duplicada
            raise TransformacaoError(f"chave duplicada ao juntar as tabelas: {erro}") from erro

        vendas = vendas[COLUNAS_STAGE]
        self.validar(vendas)

        STAGE_DIR.mkdir(parents=True, exist_ok=True)
        vendas.to_parquet(STAGE_DIR / config.ARQ_STAGE, index=False)
        logger.info(f"Transformar: {len(vendas)} linhas salvas em data/stage/{config.ARQ_STAGE}")

    def montar_vendas(self):
        itens = self.tratar_itens()
        pedidos = self.tratar_pedidos()
        clientes = self.tratar_clientes()
        vendedores = self.tratar_vendedores()
        pagamentos = self.resumir_pagamentos()
        avaliacoes = self.resumir_avaliacoes()

        # inner com pedidos: só ficam os itens de pedidos entregues
        vendas = itens.merge(pedidos, on="pedido_id", how="inner", validate="many_to_one")
        vendas = vendas.merge(clientes, on="customer_id", how="left", validate="many_to_one")
        vendas = vendas.merge(vendedores, on="vendedor_id", how="left", validate="many_to_one")
        vendas = vendas.merge(pagamentos, on="pedido_id", how="left", validate="many_to_one")
        vendas = vendas.merge(avaliacoes, on="pedido_id", how="left", validate="many_to_one")

        vendas["venda_interestadual"] = vendas["uf_cliente"] != vendas["uf_vendedor"]
        return vendas

    def ler_csv(self, arquivo, **kwargs):
        try:
            return pd.read_csv(RAW_DIR / arquivo, **kwargs)
        except FileNotFoundError as erro:
            raise TransformacaoError(
                f"{arquivo} não encontrado em data/raw, a extração foi executada?"
            ) from erro

    def tratar_pedidos(self):
        colunas_data = [
            "order_purchase_timestamp",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ]
        pedidos = self.ler_csv(
            config.ARQ_PEDIDOS,
            usecols=["order_id", "customer_id", "order_status", *colunas_data],
            parse_dates=colunas_data,
        )

        total = len(pedidos)
        pedidos = pedidos[pedidos["order_status"] == "delivered"]
        pedidos = pedidos.dropna(subset=["order_delivered_customer_date"])
        logger.info(
            f"Transformar: {total - len(pedidos)} de {total} pedidos descartados "
            "(não entregues ou sem data de entrega)"
        )

        pedidos = pedidos.rename(
            columns={
                "order_id": "pedido_id",
                "order_purchase_timestamp": "data_compra",
                "order_delivered_customer_date": "data_entrega",
                "order_estimated_delivery_date": "data_estimada",
            }
        )

        pedidos["dias_entrega"] = (pedidos["data_entrega"] - pedidos["data_compra"]).dt.days
        # a data estimada vem sem horário, então comparo só a data da entrega.
        # valor negativo = chegou antes do previsto
        pedidos["dias_atraso"] = (pedidos["data_entrega"].dt.normalize() - pedidos["data_estimada"]).dt.days
        pedidos["entregue_no_prazo"] = pedidos["dias_atraso"] <= 0
        pedidos["ano_mes"] = pedidos["data_compra"].dt.strftime("%Y-%m")

        return pedidos.drop(columns="order_status")

    def tratar_itens(self):
        itens = self.ler_csv(
            config.ARQ_ITENS,
            usecols=["order_id", "order_item_id", "product_id", "seller_id", "price", "freight_value"],
        )
        produtos = self.ler_csv(config.ARQ_PRODUTOS, usecols=["product_id", "product_category_name"])
        traducao = self.ler_csv(config.ARQ_TRADUCAO)

        produtos = produtos.merge(traducao, on="product_category_name", how="left", validate="many_to_one")
        produtos["product_category_name"] = produtos["product_category_name"].fillna("sem_categoria")
        # pc_gamer e portateis_cozinha... não estão na tabela de tradução, fica o nome original
        produtos["product_category_name_english"] = produtos["product_category_name_english"].fillna(
            produtos["product_category_name"]
        )

        itens = itens.merge(produtos, on="product_id", how="left", validate="many_to_one")
        return itens.rename(
            columns={
                "order_id": "pedido_id",
                "order_item_id": "item",
                "product_id": "produto_id",
                "seller_id": "vendedor_id",
                "price": "preco",
                "freight_value": "frete",
                "product_category_name": "categoria",
                "product_category_name_english": "categoria_en",
            }
        )

    def tratar_clientes(self):
        clientes = self.ler_csv(
            config.ARQ_CLIENTES, usecols=["customer_id", "customer_unique_id", "customer_state"]
        )
        estados = self.ler_estados()

        clientes = clientes.merge(
            estados, left_on="customer_state", right_on="uf", how="left", validate="many_to_one"
        )
        sem_regiao = clientes.loc[clientes["regiao"].isna(), "customer_state"].unique()
        if len(sem_regiao) > 0:
            raise TransformacaoError(f"UFs sem correspondência na base do IBGE: {list(sem_regiao)}")

        # customer_id muda a cada pedido; o customer_unique_id é que identifica a pessoa
        return clientes.rename(
            columns={
                "customer_unique_id": "cliente_id",
                "customer_state": "uf_cliente",
                "estado": "estado_cliente",
                "regiao": "regiao_cliente",
            }
        ).drop(columns="uf")

    def ler_estados(self):
        caminho = RAW_DIR / config.ARQ_ESTADOS
        try:
            with open(caminho, encoding="utf-8") as f:
                dados = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError) as erro:
            raise TransformacaoError(f"não foi possível ler {config.ARQ_ESTADOS}: {erro}") from erro

        estados = pd.json_normalize(dados)[["sigla", "nome", "regiao.nome"]]
        estados.columns = ["uf", "estado", "regiao"]
        return estados

    def tratar_vendedores(self):
        vendedores = self.ler_csv(config.ARQ_VENDEDORES, usecols=["seller_id", "seller_state"])
        return vendedores.rename(columns={"seller_id": "vendedor_id", "seller_state": "uf_vendedor"})

    def resumir_pagamentos(self):
        pagamentos = self.ler_csv(config.ARQ_PAGAMENTOS)

        resumo = pagamentos.groupby("order_id").agg(
            valor_pago=("payment_value", "sum"),
            parcelas=("payment_installments", "max"),
        )
        # alguns pedidos usam mais de uma forma (ex.: cartão + voucher); fica a de maior valor
        principal = pagamentos.sort_values("payment_value", ascending=False).drop_duplicates("order_id")
        resumo["forma_pagamento"] = principal.set_index("order_id")["payment_type"]

        return resumo.reset_index().rename(columns={"order_id": "pedido_id"})

    def resumir_avaliacoes(self):
        avaliacoes = self.ler_csv(config.ARQ_AVALIACOES, usecols=["order_id", "review_score"])
        # alguns pedidos têm mais de uma avaliação, uso a média
        resumo = avaliacoes.groupby("order_id", as_index=False)["review_score"].mean()
        return resumo.rename(columns={"order_id": "pedido_id", "review_score": "nota_avaliacao"})

    def validar(self, vendas):
        if vendas.empty:
            raise TransformacaoError("a base transformada ficou vazia")

        if vendas.duplicated(subset=["pedido_id", "item"]).any():
            raise TransformacaoError("itens duplicados na base transformada")

        if (vendas["preco"] <= 0).any():
            raise TransformacaoError("existem itens com preço zerado ou negativo")

        # não impede a carga, mas fica registrado
        for coluna in ["valor_pago", "nota_avaliacao"]:
            nulos = vendas[coluna].isna().sum()
            if nulos:
                logger.warning(f"Transformar: {nulos} linhas sem {coluna}")
