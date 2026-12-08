# Pipeline Olist

Projeto da disciplina de Linguagem de Programação para Engenharia de Dados (UNIFOR).

Pipeline de dados (extração -> transformação -> carga) usando o dataset público de e-commerce da Olist
e a API de localidades do IBGE.

## Como executar

```bash
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install -e .

python src/main.py
```

O log de cada execução fica em `logs/execucao.log`.

<!-- TODO: explicar as etapas, as fontes de dados e o que foi encontrado -->
