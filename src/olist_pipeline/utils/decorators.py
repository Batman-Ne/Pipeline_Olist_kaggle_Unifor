import time
from functools import wraps

from olist_pipeline.utils.logger import get_logger

logger = get_logger()


def registrar_execucao(func):
    """Mede o tempo da tarefa e grava o status (OK/ERRO) no log."""

    @wraps(func)
    def wrapper(tarefa, *args, **kwargs):
        print(f"Executando tarefa: {tarefa.nome}")
        inicio = time.perf_counter()

        try:
            resultado = func(tarefa, *args, **kwargs)
        except Exception as erro:
            duracao = time.perf_counter() - inicio
            logger.error(f"{tarefa.nome}: ERRO - {duracao:.3f}s - {erro}")
            print(f"Tarefa {tarefa.nome} falhou: {erro}\n")
            raise

        duracao = time.perf_counter() - inicio
        logger.info(f"{tarefa.nome}: OK - {duracao:.3f}s")
        print(f"Tarefa {tarefa.nome} finalizada com sucesso.\n")
        return resultado

    return wrapper


def retry(tentativas=3, espera=2, excecoes=(Exception,)):
    """Tenta de novo a chamada caso ela levante uma das exceções informadas."""

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for tentativa in range(1, tentativas + 1):
                try:
                    return func(*args, **kwargs)
                except excecoes as erro:
                    if tentativa == tentativas:
                        raise
                    logger.warning(
                        f"{func.__name__}: tentativa {tentativa}/{tentativas} falhou "
                        f"({type(erro).__name__})"
                    )
                    time.sleep(espera)

        return wrapper

    return decorator
