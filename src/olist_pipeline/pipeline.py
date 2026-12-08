from olist_pipeline.excecoes import PipelineError
from olist_pipeline.utils.logger import get_logger

logger = get_logger()


class Pipeline:
    def __init__(self, tarefas):
        self.tarefas = tarefas

    def executar(self):
        for tarefa in self.tarefas:
            try:
                tarefa.rodar()
            except PipelineError:
                logger.error(f"Pipeline interrompida na tarefa {tarefa.nome}")
                return False
            except Exception:
                # erro que não previmos: guarda o traceback completo no log
                logger.exception(f"Erro inesperado na tarefa {tarefa.nome}")
                return False
        return True
