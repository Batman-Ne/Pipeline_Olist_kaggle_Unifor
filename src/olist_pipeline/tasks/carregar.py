from olist_pipeline.task import Task


class Carregar(Task):
    nome = "Carregar"

    def executar(self):
        # TODO: gerar tabelas analíticas em data/output (csv + sqlite)
        pass
