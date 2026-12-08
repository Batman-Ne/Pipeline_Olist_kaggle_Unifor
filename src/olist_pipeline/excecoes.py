class PipelineError(Exception):
    """Erro base da pipeline. As demais exceções herdam dela."""


class ExtracaoError(PipelineError):
    pass


class TransformacaoError(PipelineError):
    pass


class CargaError(PipelineError):
    pass
