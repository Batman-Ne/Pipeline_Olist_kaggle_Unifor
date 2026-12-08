import logging

from olist_pipeline.config import ARQUIVO_LOG, LOG_DIR


def get_logger(nome="pipeline"):
    logger = logging.getLogger(nome)

    # evita duplicar handler quando o módulo é importado mais de uma vez
    if logger.handlers:
        return logger

    LOG_DIR.mkdir(parents=True, exist_ok=True)

    handler = logging.FileHandler(ARQUIVO_LOG, encoding="utf-8")
    handler.setFormatter(
        logging.Formatter("[%(asctime)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
    )

    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger
