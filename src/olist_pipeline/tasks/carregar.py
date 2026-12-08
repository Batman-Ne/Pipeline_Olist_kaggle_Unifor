import sqlite3
from contextlib import closing

import pandas as pd

from olist_pipeline import config
from olist_pipeline.config import OUTPUT_DIR, STAGE_DIR
from olist_pipeline.excecoes import CargaError
from olist_pipeline.task import Task
from olist_pipeline.utils.logger import get_logger

logger = get_logger()


class Carregar(Task):
    nome = "Carregar"

    def executar(self):
        vendas = self.ler_stage()

        tabelas = {
            "vendas_mensais": self.vendas_mensais(vendas),
            "entregas_por_uf": self.entregas_por_uf(vendas),
            "ranking_categorias": self.ranking_categorias(vendas),
        }

        for nome, tabela in tabelas.items():
            if tabela.empty:
                raise CargaError(f"a tabela {nome} ficou vazia")

        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        self.salvar_csv(tabelas)
        self.salvar_sqlite(tabelas)

    def ler_stage(self):
        caminho = STAGE_DIR / config.ARQ_STAGE
        try:
            return pd.read_parquet(caminho)
        except FileNotFoundError as erro:
            raise CargaError(f"{config.ARQ_STAGE} não encontrado, a transformação foi executada?") from erro

    def vendas_mensais(self, vendas):
        vendas = vendas.assign(valor_item=vendas["preco"] + vendas["frete"])
        mensal = vendas.groupby("ano_mes").agg(
            pedidos=("pedido_id", "nunique"),
            itens=("item", "count"),
            faturamento=("valor_item", "sum"),
        )
        mensal["ticket_medio"] = mensal["faturamento"] / mensal["pedidos"]
        return mensal.round(2).reset_index()

    def entregas_por_uf(self, vendas):
        # dados de entrega são do pedido, então uma linha por pedido para não contar repetido
        pedidos = vendas.drop_duplicates("pedido_id")

        por_uf = pedidos.groupby(["regiao_cliente", "uf_cliente", "estado_cliente"]).agg(
            pedidos=("pedido_id", "count"),
            dias_entrega_medio=("dias_entrega", "mean"),
            pct_no_prazo=("entregue_no_prazo", "mean"),
            nota_media=("nota_avaliacao", "mean"),
        )
        por_uf["pct_no_prazo"] = por_uf["pct_no_prazo"] * 100
        return por_uf.round(2).reset_index().sort_values("dias_entrega_medio", ascending=False)

    def ranking_categorias(self, vendas):
        ranking = vendas.groupby(["categoria", "categoria_en"]).agg(
            itens_vendidos=("item", "count"),
            pedidos=("pedido_id", "nunique"),
            faturamento=("preco", "sum"),
            frete_total=("frete", "sum"),
            nota_media=("nota_avaliacao", "mean"),
        )
        # quanto o frete representa em relação ao preço dos produtos da categoria
        ranking["pct_frete"] = ranking["frete_total"] / ranking["faturamento"] * 100

        ranking = ranking.round(2).reset_index().sort_values("faturamento", ascending=False)
        ranking.insert(0, "posicao", range(1, len(ranking) + 1))
        return ranking

    def salvar_csv(self, tabelas):
        for nome, tabela in tabelas.items():
            caminho = OUTPUT_DIR / f"{nome}.csv"
            try:
                tabela.to_csv(caminho, index=False, encoding="utf-8")
            except OSError as erro:
                # ex.: arquivo aberto no Excel durante a execução
                raise CargaError(f"não foi possível gravar {caminho.name}: {erro}") from erro
            logger.info(f"Carregar: {nome}.csv - {len(tabela)} linhas")

    def salvar_sqlite(self, tabelas):
        caminho = OUTPUT_DIR / config.ARQ_BANCO
        try:
            with closing(sqlite3.connect(caminho)) as conexao:
                for nome, tabela in tabelas.items():
                    tabela.to_sql(nome, conexao, if_exists="replace", index=False)
        except sqlite3.Error as erro:
            raise CargaError(f"erro ao gravar no banco {caminho.name}: {erro}") from erro

        logger.info(f"Carregar: {len(tabelas)} tabelas gravadas em {caminho.name}")
