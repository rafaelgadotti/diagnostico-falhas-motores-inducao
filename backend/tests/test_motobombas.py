"""Motobomba = CÓDIGO (a OP identifica cada unidade fabricada).

Cobre GET /motores (agrupado por código), GET /motores/verificar, GET /motores/codigo/{codigo}/ocorrencias
e o bloco de motobombas do /dashboard. Tudo roda na transação desfeita da fixture db: nada fica gravado.
"""

import random
from datetime import timedelta

import pytest
from sqlalchemy import update

import models
from datas import agora_utc

S = models.StatusOcorrencia


@pytest.fixture()
def prefixo():
    """Prefixo de código único por teste (4 dígitos + ponto + 3), para isolar dos dados reais."""
    return f"{random.randint(7000, 7999)}.{random.randint(100, 999)}"


@pytest.fixture()
def criar(db, tecnico):
    """criar(codigo, op, n_ocorrencias, dias_atras_da_ultima) -> motor (uma linha código + OP)."""

    def _criar(codigo, op, n=0, dias=0):
        m = models.Motor(codigo_produto_famac=codigo, numero_op=op)
        db.add(m)
        db.flush()
        base = agora_utc() - timedelta(days=dias)
        for i in range(n):
            quando = base - timedelta(days=n - 1 - i)  # a última é "base"
            db.add(
                models.Ocorrencia(
                    motor_id=m.id,
                    tecnico_id=tecnico.id,
                    cliente_nome="Cliente Ficticio Ltda",
                    status=S.aberta,
                    relato_tecnico="Relato ficticio de teste.",
                    data_abertura=quando,
                    atualizada_em=quando,
                )
            )
        db.flush()
        return m

    return _criar


def _laudo(client, db, motor, h_analista, tipos):
    """Registra decisão (procedente: sem PDF) na ocorrência mais antiga daquela linha código + OP."""
    o = min((o for o in db.query(models.Ocorrencia).filter_by(motor_id=motor.id)), key=lambda o: o.id)
    corpo = {"tipo_falha_id": tipos["Rolamento"].id, "garantia_procedente": True, "desfecho": "devolucao"}
    assert client.post(f"/ocorrencias/{o.id}/laudo", json=corpo, headers=h_analista).status_code == 201


def _listar(client, h, **params):
    r = client.get("/motores", params=params, headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def _codigos(itens):
    return [i["codigo_produto_famac"] for i in itens]


# ---------------------------------------------------------------- GET /motores (por código)


def test_sem_token_da_401(client):
    assert client.get("/motores").status_code == 401
    assert client.get("/motores/verificar", params={"codigo_produto_famac": "4121.1006", "numero_op": "123456"}).status_code == 401
    assert client.get("/motores/codigo/4121.1006/ocorrencias").status_code == 401


def test_mesma_motobomba_com_duas_ops_soma_ocorrencias(client, db, criar, prefixo, h_analista, tipos):
    codigo = f"{prefixo}1"
    op_a = criar(codigo, "110001", n=2, dias=10)
    criar(codigo, "110002", n=3, dias=2)
    _laudo(client, db, op_a, h_analista, tipos)

    itens = _listar(client, h_analista, q=codigo)
    assert len(itens) == 1  # uma linha por código, não por OP
    m = itens[0]
    assert m["codigo_produto_famac"] == codigo
    assert (m["total_ops"], m["total_ocorrencias"], m["total_laudos"]) == (2, 5, 1)
    assert m["ultima_ocorrencia_em"] is not None


def test_listagem_ordem_pela_ocorrencia_mais_recente(client, criar, prefixo, h_analista):
    antigo = criar(f"{prefixo}1", "120001", n=1, dias=9)
    recente = criar(f"{prefixo}2", "120002", n=1, dias=1)
    sem_oc = criar(f"{prefixo}3", "120003", n=0)  # sem ocorrência: vai para o fim
    assert _codigos(_listar(client, h_analista, q=prefixo)) == [
        recente.codigo_produto_famac,
        antigo.codigo_produto_famac,
        sem_oc.codigo_produto_famac,
    ]


def test_busca_por_codigo_com_e_sem_ponto(client, criar, prefixo, h_analista):
    codigo = f"{prefixo}4"
    criar(codigo, "345678", n=1)
    assert _codigos(_listar(client, h_analista, q=codigo)) == [codigo]
    assert _codigos(_listar(client, h_analista, q=codigo.replace(".", ""))) == [codigo]


def test_busca_por_uma_op_traz_o_codigo_inteiro(client, criar, prefixo, h_analista):
    """Buscar uma OP de um código com várias OPs devolve o código com TODAS as OPs somadas."""
    codigo = f"{prefixo}5"
    op_buscada = f"9{random.randint(10000, 99999)}"
    criar(codigo, op_buscada, n=1)
    criar(codigo, "130002", n=2)
    itens = [i for i in _listar(client, h_analista, q=op_buscada) if i["codigo_produto_famac"] == codigo]
    assert len(itens) == 1
    assert (itens[0]["total_ops"], itens[0]["total_ocorrencias"]) == (2, 3)


def test_paginacao(client, criar, prefixo, h_analista):
    codigos = [criar(f"{prefixo}{i}", f"14000{i}", n=1, dias=i).codigo_produto_famac for i in range(5)]
    paginas = [_listar(client, h_analista, q=prefixo, limit=2, offset=o) for o in (0, 2, 4)]
    assert _codigos(paginas[0] + paginas[1] + paginas[2]) == codigos  # i=0 é a mais recente
    assert len(paginas[2]) == 1
    assert client.get("/motores", params={"limit": 0}, headers=h_analista).status_code == 422


def test_motor_sem_codigo_fica_fora(client, db, h_analista):
    antigo = models.Motor(codigo_produto_famac=None, numero_op=None, modelo="ANTIGO-TESTE")
    db.add(antigo)
    db.flush()
    assert None not in _codigos(_listar(client, h_analista))


# ---------------------------------------------------------------- GET /motores/verificar


def _verificar(client, h, codigo, op):
    r = client.get("/motores/verificar", params={"codigo_produto_famac": codigo, "numero_op": op}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def test_verificar_par_existente(client, criar, prefixo, h_analista):
    codigo = f"{prefixo}1"
    m = criar(codigo, "150001", n=2)
    criar(codigo, "150002", n=1)
    v = _verificar(client, h_analista, codigo.replace(".", ""), "150001")  # sem ponto: normaliza
    assert v["par_existe"] is True and v["codigo_existe"] is True
    assert v["motor"]["id"] == m.id
    assert (v["ocorrencias_do_par"], v["ocorrencias_do_codigo"], v["ops_do_codigo"]) == (2, 3, 2)
    assert v["codigo_produto_famac"] == codigo


def test_verificar_codigo_existente_com_op_nova(client, criar, prefixo, h_analista):
    codigo = f"{prefixo}2"
    criar(codigo, "160001", n=2)
    criar(codigo, "160002", n=1)
    v = _verificar(client, h_analista, codigo, "169999")
    assert v["par_existe"] is False and v["codigo_existe"] is True and v["motor"] is None
    assert (v["ocorrencias_do_par"], v["ocorrencias_do_codigo"], v["ops_do_codigo"]) == (0, 3, 2)


def test_verificar_codigo_novo(client, prefixo, h_analista):
    v = _verificar(client, h_analista, f"{prefixo}3", "170001")
    assert v["par_existe"] is False and v["codigo_existe"] is False and v["motor"] is None
    assert (v["ocorrencias_do_par"], v["ocorrencias_do_codigo"], v["ops_do_codigo"]) == (0, 0, 0)


def test_verificar_valida_formato(client, h_analista):
    r = client.get("/motores/verificar", params={"codigo_produto_famac": "123", "numero_op": "1"}, headers=h_analista)
    assert r.status_code == 422


def test_cadastro_com_op_nova_continua_criando_a_linha(client, db, criar, prefixo, h_analista):
    """O par novo continua virando uma linha nova em motores (a ligação da ocorrência não muda)."""
    codigo = f"{prefixo}4"
    criar(codigo, "180001", n=1)
    r = client.post("/motores", json={"codigo_produto_famac": codigo, "numero_op": "180002"}, headers=h_analista)
    assert r.status_code in (200, 201), r.text
    assert _verificar(client, h_analista, codigo, "180002")["par_existe"] is True
    assert _verificar(client, h_analista, codigo, "180001")["ops_do_codigo"] == 2


# ---------------------------------------------------------------- GET /motores/codigo/{codigo}/ocorrencias


def test_historico_por_codigo_traz_todas_as_ops(client, db, criar, prefixo, h_analista, tipos):
    codigo = f"{prefixo}5"
    a = criar(codigo, "190001", n=1, dias=5)
    criar(codigo, "190002", n=2, dias=1)
    _laudo(client, db, a, h_analista, tipos)

    r = client.get(f"/motores/codigo/{codigo.replace('.', '')}/ocorrencias", headers=h_analista)
    assert r.status_code == 200, r.text
    h = r.json()
    assert h["codigo_produto_famac"] == codigo
    assert (h["total_ops"], h["total_ocorrencias"], h["total_laudos"]) == (2, 3, 1)
    assert [o["numero_op"] for o in h["ocorrencias"]] == ["190002", "190002", "190001"]  # mais recente primeiro
    assert sum(o["tem_laudo"] for o in h["ocorrencias"]) == 1
    assert h["limite"] == 50


def test_historico_codigo_inexistente_da_404(client, prefixo, h_analista):
    assert client.get(f"/motores/codigo/{prefixo}9/ocorrencias", headers=h_analista).status_code == 404


# ---------------------------------------------------------------- /dashboard


def _sem_motobombas_existentes(db):
    """Dentro da transação do teste (desfeita no fim): tira o código das motobombas já cadastradas."""
    db.execute(update(models.Motor).values(codigo_produto_famac=None))
    db.flush()


def test_ranking_por_codigo_somando_ops(client, db, criar, prefixo, h_analista, tipos):
    _sem_motobombas_existentes(db)
    c1, c2, c3, c4 = (f"{prefixo}{i}" for i in range(1, 5))
    criar(c1, "200001", n=1, dias=10)  # c1: 1 + 2 = 3 ocorrências em 2 OPs
    l1 = criar(c1, "200002", n=2, dias=10)
    criar(c2, "200003", n=1, dias=1)  # c2: 1 + 1 = 2 em 2 OPs (cada OP sozinha tem só 1)
    criar(c2, "200004", n=1, dias=1)
    criar(c3, "200005", n=2, dias=20)  # c3: 2 numa OP, mais antiga que c2
    criar(c4, "200006", n=1)  # c4: só 1 -> fora do ranking
    _laudo(client, db, l1, h_analista, tipos)

    d = client.get("/dashboard", headers=h_analista).json()
    ranking = d["motobombas_reincidentes"]
    assert _codigos(ranking) == [c1, c2, c3]  # c2 empata com c3 em 2, mas é mais recente
    assert (ranking[0]["total_ops"], ranking[0]["total_ocorrencias"], ranking[0]["total_laudos"]) == (2, 3, 1)
    assert (ranking[1]["total_ops"], ranking[1]["total_ocorrencias"]) == (2, 2)
    assert d["total_motobombas"] == 4  # códigos distintos, não pares código + OP


def test_ranking_no_maximo_cinco(client, db, criar, prefixo, h_analista):
    _sem_motobombas_existentes(db)
    for i in range(7):
        criar(f"{prefixo}{i}", f"21000{i}", n=2, dias=i)
    assert len(client.get("/dashboard", headers=h_analista).json()["motobombas_reincidentes"]) == 5


def test_ranking_vazio_e_total(client, db, criar, prefixo, h_analista):
    _sem_motobombas_existentes(db)
    criar(f"{prefixo}1", "220001", n=1)
    criar(f"{prefixo}1", "220002", n=0)  # mesmo código, outra OP: continua 1 motobomba
    criar(f"{prefixo}2", "220003", n=0)
    d = client.get("/dashboard", headers=h_analista).json()
    assert d["motobombas_reincidentes"] == []
    assert d["total_motobombas"] == 2
