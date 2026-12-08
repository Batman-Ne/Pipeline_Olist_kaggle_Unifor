from olist_pipeline.task import Task


class Transformar(Task):
    nome = "Transformar"

    def executar(self):
        # TODO: juntar as tabelas, limpar e gerar data/stage/pedidos.parquet
        pass
