from abc import ABC, abstractmethod

from olist_pipeline.utils.decorators import registrar_execucao


class Task(ABC):
    nome = "Task"

    @registrar_execucao
    def rodar(self):
        return self.executar()

    @abstractmethod
    def executar(self):
        """Cada tarefa implementa aqui o seu trabalho."""
