from olist_pipeline.task import Task


class Extrair(Task):
    nome = "Extrair"

    def executar(self):
        # TODO: baixar dataset da Olist (kagglehub) e estados da API do IBGE
        pass
