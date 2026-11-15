import warnings
from datetime import datetime

from sqlalchemy import text

import models
from datas import agora_utc


def test_agora_utc_e_naive_e_igual_ao_utcnow():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        referencia = datetime.utcnow()
    valor = agora_utc()
    assert valor.tzinfo is None
    assert abs((valor - referencia).total_seconds()) < 1


def test_ocorrencia_nova_grava_data_em_utc_sem_deslocamento(client, db, motor, h_analista):
    corpo = {"motor_id": motor.id, "cliente_nome": "Cliente Ficticio Ltda", "relato_tecnico": "Relato ficticio."}
    r = client.post("/ocorrencias", json=corpo, headers=h_analista)
    assert r.status_code in (200, 201), r.text
    db.expire_all()
    o = db.get(models.Ocorrencia, r.json()["id"])
    agora_no_banco_utc = db.execute(text("select now() at time zone 'utc'")).scalar()
    for valor in (o.data_abertura, o.atualizada_em):
        assert valor.tzinfo is None
        assert abs((valor - agora_no_banco_utc).total_seconds()) < 120
