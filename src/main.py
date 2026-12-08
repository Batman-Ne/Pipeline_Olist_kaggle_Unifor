import sys

from olist_pipeline.pipeline import Pipeline
from olist_pipeline.tasks import Carregar, Extrair, Transformar


def main():
    pipeline = Pipeline([Extrair(), Transformar(), Carregar()])
    sucesso = pipeline.executar()
    return 0 if sucesso else 1


if __name__ == "__main__":
    sys.exit(main())
