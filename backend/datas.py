"""Data e hora do sistema."""

from datetime import UTC, datetime


def agora_utc() -> datetime:
    """Agora em UTC, SEM fuso (naive): o formato das colunas DateTime do banco.

    É o mesmo valor do antigo datetime.utcnow(), que está obsoleto. Não troque por
    datetime.now(UTC) direto nas colunas: elas são "timestamp without time zone" e uma data com
    fuso seria convertida pela sessão do Postgres (America/Sao_Paulo), ficando 3 h deslocada.
    Também não misture com datas com fuso: comparar as duas dá erro no Python.
    """
    return datetime.now(UTC).replace(tzinfo=None)
