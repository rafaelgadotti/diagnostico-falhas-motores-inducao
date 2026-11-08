"""agora_utc() substitui datetime.utcnow() sem mudar o valor gravado."""

import warnings
from datetime import datetime

from sqlalchemy import text

import models
from datas import agora_utc


def test_agora_utc_e_naive_e_igual_ao_utcnow():
    """Sem fuso (como as colunas do banco) e no mesmo instante do antigo utcnow()."""
    with warnings.catch_warnings():
        # utcnow() só aparece aqui, como referência; o aviso de obsoleto é esperado.
        warnings.simplefilter("ignore", DeprecationWarning)
        referencia = datetime.utcnow()
    valor = agora_utc()
    assert valor.tzinfo is None
    assert abs((valor - referencia).total_seconds()) < 1


def test_ocorrencia_nova_grava_data_em_utc_sem_deslocamento(client, db, motor, h_analista):
    """A data gravada continua em UTC: comparada ao relógio do Postgres em UTC, sem os 3 h do fuso."""
    corpo = {"motor_id": motor.id, "cliente_nome": "Cliente Ficticio Ltda", "relato_tecnico": "Relato ficticio."}
    r = client.post("/ocorrencias", json=corpo, headers=h_analista)
    assert r.status_code in (200, 201), r.text
    db.expire_all()
    o = db.get(models.Ocorrencia, r.json()["id"])
    agora_no_banco_utc = db.execute(text("select now() at time zone 'utc'")).scalar()
    for valor in (o.data_abertura, o.atualizada_em):
        assert valor.tzinfo is None
        assert abs((valor - agora_no_banco_utc).total_seconds()) < 120  # 3 h de fuso daria 10.800 s
