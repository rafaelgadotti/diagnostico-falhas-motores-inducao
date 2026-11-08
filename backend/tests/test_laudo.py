import json
import re
from datetime import datetime

import pytest
from sqlalchemy import func, select

import models
from datas import agora_utc

S = models.StatusOcorrencia
FORMATO_LAUDO = re.compile(r"^LD-\d{4}-\d{4}$")


def corpo(tipo, procedente=False, **extra):
    return {"tipo_falha_id": tipo.id, "garantia_procedente": procedente, "desfecho": "devolucao", **extra}


def logs(db, ocorrencia_id, acao):
    db.expire_all()
    return db.scalars(
        select(models.LogAuditoria).where(
            models.LogAuditoria.ocorrencia_id == ocorrencia_id, models.LogAuditoria.acao == acao
        )
    ).all()


# ---------------------------------------------------------------- permissões e 404
ROTAS_POST = ("assumir", "aguardar-informacao", "retomar", "laudo")


@pytest.mark.parametrize("rota", ROTAS_POST)
def test_sem_token_da_401(client, nova_ocorrencia, rota):
    o = nova_ocorrencia()
    assert client.post(f"/ocorrencias/{o.id}/{rota}", json={}).status_code == 401


def test_delete_sem_token_da_401(client, nova_ocorrencia):
    assert client.delete(f"/ocorrencias/{nova_ocorrencia().id}").status_code == 401


@pytest.mark.parametrize("rota", ROTAS_POST)
def test_tecnico_da_403(client, nova_ocorrencia, h_tecnico, rota, tipos):
    o = nova_ocorrencia()
    r = client.post(f"/ocorrencias/{o.id}/{rota}", json=corpo(tipos["Rolamento"]), headers=h_tecnico)
    assert r.status_code == 403


def test_analista_nao_exclui(client, nova_ocorrencia, h_analista):
    assert client.delete(f"/ocorrencias/{nova_ocorrencia().id}", headers=h_analista).status_code == 403


@pytest.mark.parametrize("rota", ROTAS_POST)
def test_ocorrencia_inexistente_da_404(client, h_analista, rota, tipos):
    r = client.post(f"/ocorrencias/99999999/{rota}", json=corpo(tipos["Rolamento"]), headers=h_analista)
    assert r.status_code == 404


def test_delete_inexistente_da_404(client, h_admin):
    assert client.delete("/ocorrencias/99999999", headers=h_admin).status_code == 404


# ---------------------------------------------------------------- status
def test_assumir(client, db, nova_ocorrencia, h_analista):
    o = nova_ocorrencia()
    r = client.post(f"/ocorrencias/{o.id}/assumir", headers=h_analista)
    assert r.status_code == 200 and r.json()["status"] == "em_analise"
    assert len(logs(db, o.id, "analise_assumida")) == 1
    # repetir é idempotente: 200, sem novo log
    r = client.post(f"/ocorrencias/{o.id}/assumir", headers=h_analista)
    assert r.status_code == 200 and r.json()["status"] == "em_analise"
    assert len(logs(db, o.id, "analise_assumida")) == 1


def test_assumir_aguardando_e_concluida_dao_409(client, nova_ocorrencia, h_analista):
    r = client.post(f"/ocorrencias/{nova_ocorrencia(S.aguardando_info).id}/assumir", headers=h_analista)
    assert r.status_code == 409 and r.json()["detail"] == "Use 'Retomar análise'."
    assert client.post(f"/ocorrencias/{nova_ocorrencia(S.concluida).id}/assumir", headers=h_analista).status_code == 409


def test_aguardar_informacao(client, db, nova_ocorrencia, h_analista):
    for inicial in (S.aberta, S.em_analise):
        o = nova_ocorrencia(inicial)
        r = client.post(f"/ocorrencias/{o.id}/aguardar-informacao", headers=h_analista)
        assert r.status_code == 200 and r.json()["status"] == "aguardando_info"
        assert len(logs(db, o.id, "aguardando_informacao")) == 1
        # já aguardando: 200 sem alterar
        assert client.post(f"/ocorrencias/{o.id}/aguardar-informacao", headers=h_analista).status_code == 200
        assert len(logs(db, o.id, "aguardando_informacao")) == 1
    assert client.post(f"/ocorrencias/{nova_ocorrencia(S.concluida).id}/aguardar-informacao", headers=h_analista).status_code == 409


def test_retomar(client, db, nova_ocorrencia, h_analista):
    o = nova_ocorrencia(S.aguardando_info)
    r = client.post(f"/ocorrencias/{o.id}/retomar", headers=h_analista)
    assert r.status_code == 200 and r.json()["status"] == "em_analise"
    assert len(logs(db, o.id, "analise_retomada")) == 1
    for status in (S.aberta, S.em_analise, S.concluida):
        r = client.post(f"/ocorrencias/{nova_ocorrencia(status).id}/retomar", headers=h_analista)
        assert r.status_code == 409
        assert r.json()["detail"] == "A ocorrência não está aguardando informação."


def test_atualizada_em_muda_nas_transicoes(client, db, nova_ocorrencia, h_analista):
    passado = datetime(2020, 1, 1)
    o = nova_ocorrencia()
    for rota in ("assumir", "aguardar-informacao", "retomar"):
        o.atualizada_em = passado
        db.flush()
        assert client.post(f"/ocorrencias/{o.id}/{rota}", headers=h_analista).status_code == 200
        db.expire_all()
        assert db.get(models.Ocorrencia, o.id).atualizada_em > passado, rota
    # sem mudança (idempotente), o campo não é tocado
    o = nova_ocorrencia(S.em_analise)
    o.atualizada_em = passado
    db.flush()
    client.post(f"/ocorrencias/{o.id}/assumir", headers=h_analista)
    db.expire_all()
    assert db.get(models.Ocorrencia, o.id).atualizada_em == passado


def test_ocorrencia_read_devolve_atualizada_em(client, nova_ocorrencia, h_analista):
    o = nova_ocorrencia()
    r = client.get(f"/ocorrencias/{o.id}", headers=h_analista)
    assert r.status_code == 200 and r.json()["atualizada_em"]


def test_criacao_grava_atualizada_em_e_auditoria(client, db, motor, h_analista):
    r = client.post(
        "/ocorrencias",
        json={"motor_id": motor.id, "cliente_nome": "Cliente Ficticio", "relato_tecnico": "relato ficticio"},
        headers=h_analista,
    )
    assert r.status_code == 200
    corpo_r = r.json()
    assert corpo_r["atualizada_em"] == corpo_r["data_abertura"]
    [log] = logs(db, corpo_r["id"], "ocorrencia_criada")
    assert json.loads(log.detalhes) == {"motor_id": motor.id}


# ---------------------------------------------------------------- laudo
def test_laudo_improcedente(client, db, nova_ocorrencia, h_analista, analista, tipos):
    o = nova_ocorrencia(S.em_analise)
    r = client.post(
        f"/ocorrencias/{o.id}/laudo",
        json=corpo(tipos["Rolamento"], False, detalhes_desfecho="  detalhes  "),
        headers=h_analista,
    )
    assert r.status_code == 201, r.text
    j = r.json()
    assert FORMATO_LAUDO.match(j["numero_laudo"])
    assert j["numero_laudo"].startswith(f"LD-{agora_utc().year}-")
    assert j["gera_pdf"] is True and j["garantia_procedente"] is False
    assert j["detalhes_desfecho"] == "detalhes"
    # Improcedente: o PDF é gerado na emissão (Bloco 1).
    assert j["arquivo_pdf"] == f"uploads/laudos/{j['numero_laudo']}.pdf"
    assert j["analista"] == {"id": analista.id, "nome": analista.nome}
    assert j["tipo_falha"]["nome"] == "Rolamento"
    assert j["ia"] == "ia_nao_usada"
    db.expire_all()
    oc = db.get(models.Ocorrencia, o.id)
    assert oc.status == S.concluida and oc.data_conclusao is not None
    assert oc.atualizada_em == oc.data_conclusao
    [log] = logs(db, o.id, "laudo_emitido")
    detalhes = json.loads(log.detalhes)
    assert detalhes["numero_laudo"] == j["numero_laudo"]
    assert detalhes["tipo_falha_id"] == tipos["Rolamento"].id
    assert detalhes["garantia_procedente"] is False and detalhes["ia"] == "ia_nao_usada"
    assert detalhes["tipo_sugerido"] is None


def test_laudo_procedente_nao_gera_pdf(client, db, nova_ocorrencia, h_analista, tipos):
    o = nova_ocorrencia()
    r = client.post(f"/ocorrencias/{o.id}/laudo", json=corpo(tipos["Rolamento"], True), headers=h_analista)
    assert r.status_code == 201 and r.json()["gera_pdf"] is False
    assert len(logs(db, o.id, "decisao_registrada")) == 1
    assert logs(db, o.id, "laudo_emitido") == []


def test_segundo_laudo_da_409(client, nova_ocorrencia, h_analista, tipos):
    o = nova_ocorrencia()
    assert client.post(f"/ocorrencias/{o.id}/laudo", json=corpo(tipos["Rolamento"]), headers=h_analista).status_code == 201
    r = client.post(f"/ocorrencias/{o.id}/laudo", json=corpo(tipos["Rolamento"]), headers=h_analista)
    assert r.status_code == 409 and r.json()["detail"] == "Esta ocorrência já tem laudo ou decisão registrada."


def test_ocorrencia_concluida_sem_laudo_da_409(client, nova_ocorrencia, h_analista, tipos):
    o = nova_ocorrencia(S.concluida)
    assert client.post(f"/ocorrencias/{o.id}/laudo", json=corpo(tipos["Rolamento"]), headers=h_analista).status_code == 409


def test_tipo_inexistente_da_422(client, nova_ocorrencia, h_analista):
    o = nova_ocorrencia()
    r = client.post(
        f"/ocorrencias/{o.id}/laudo",
        json={"tipo_falha_id": 99999999, "garantia_procedente": False, "desfecho": "devolucao"},
        headers=h_analista,
    )
    assert r.status_code == 422


def test_validacao_do_corpo(client, nova_ocorrencia, h_analista, tipos):
    o = nova_ocorrencia()
    t = tipos["Rolamento"]
    sem_desfecho = {"tipo_falha_id": t.id, "garantia_procedente": False}
    assert client.post(f"/ocorrencias/{o.id}/laudo", json=sem_desfecho, headers=h_analista).status_code == 422
    longo = corpo(t, detalhes_desfecho="x" * 2001)
    assert client.post(f"/ocorrencias/{o.id}/laudo", json=longo, headers=h_analista).status_code == 422
    # vazio vira None
    r = client.post(f"/ocorrencias/{o.id}/laudo", json=corpo(t, detalhes_desfecho="   "), headers=h_analista)
    assert r.status_code == 201 and r.json()["detalhes_desfecho"] is None


def test_numeracao_sequencial(client, db, nova_ocorrencia, h_analista, tipos):
    ano = agora_utc().year
    prefixo = f"LD-{ano}-"
    maior = db.scalar(select(func.max(models.Laudo.numero_laudo)).where(models.Laudo.numero_laudo.like(prefixo + "%")))
    base = int(maior.removeprefix(prefixo)) if maior else 0
    numeros = []
    for _ in range(2):
        o = nova_ocorrencia()
        r = client.post(f"/ocorrencias/{o.id}/laudo", json=corpo(tipos["Rolamento"]), headers=h_analista)
        assert r.status_code == 201
        numeros.append(r.json()["numero_laudo"])
    assert numeros == [f"{prefixo}{base + 1:04d}", f"{prefixo}{base + 2:04d}"]


def test_get_laudo(client, nova_ocorrencia, h_analista, h_tecnico, tipos):
    o = nova_ocorrencia()
    assert client.get(f"/ocorrencias/{o.id}/laudo", headers=h_tecnico).status_code == 404
    criado = client.post(f"/ocorrencias/{o.id}/laudo", json=corpo(tipos["Rolamento"]), headers=h_analista).json()
    r = client.get(f"/ocorrencias/{o.id}/laudo", headers=h_tecnico)
    assert r.status_code == 200
    esperado = {**criado, "ia": None}
    assert r.json() == esperado


# ---------------------------------------------------------------- concordância com a IA
def _linhas_ia(db, ocorrencia, sugerido=None, so_texto=False):
    t_bob, t_rol = None, None
    from sqlalchemy import select as sel

    tipos_ = {t.nome: t for t in db.scalars(sel(models.TipoFalha))}
    t_bob, t_rol = tipos_["Bobinagem/Estator"], tipos_["Rolamento"]
    if so_texto or sugerido is not None:
        db.add(models.PreDiagnostico(ocorrencia_id=ocorrencia.id, tipo_falha_id=t_bob.id, confianca=0.8, modelo_versao="texto-tfidf-v2"))
        db.add(models.PreDiagnostico(ocorrencia_id=ocorrencia.id, tipo_falha_id=t_rol.id, confianca=0.2, modelo_versao="texto-tfidf-v2"))
    if sugerido is not None:
        db.add(models.PreDiagnostico(ocorrencia_id=ocorrencia.id, tipo_falha_id=sugerido.id, confianca=0.9, modelo_versao="sugestao-v2"))
    db.flush()


@pytest.mark.parametrize("cenario", ["ia_nao_usada", "ia_sem_sugestao", "ia_concordou", "ia_discordou"])
def test_concordancia_com_a_ia(client, db, nova_ocorrencia, h_analista, tipos, cenario):
    o = nova_ocorrencia()
    escolhido, outro = tipos["Rolamento"], tipos["Bobinagem/Estator"]
    if cenario == "ia_sem_sugestao":
        _linhas_ia(db, o, so_texto=True)
    elif cenario == "ia_concordou":
        _linhas_ia(db, o, sugerido=escolhido)
    elif cenario == "ia_discordou":
        _linhas_ia(db, o, sugerido=outro)
    r = client.post(f"/ocorrencias/{o.id}/laudo", json=corpo(escolhido), headers=h_analista)
    assert r.status_code == 201
    assert r.json()["ia"] == cenario
    [log] = logs(db, o.id, "laudo_emitido")
    detalhes = json.loads(log.detalhes)
    assert detalhes["ia"] == cenario
    esperado_sugerido = {"ia_concordou": escolhido.id, "ia_discordou": outro.id}.get(cenario)
    assert detalhes["tipo_sugerido"] == esperado_sugerido


# ---------------------------------------------------------------- exclusão
def test_exclusao_pelo_admin(client, db, motor, nova_ocorrencia, h_admin, admin, tecnico, uploads, tipos):
    o = nova_ocorrencia()
    oid = o.id
    pasta = uploads / str(oid)
    pasta.mkdir()
    (pasta / "a.jpg").write_bytes(b"x")
    for n in range(2):
        db.add(models.Evidencia(ocorrencia_id=oid, tipo=models.TipoEvidencia.foto, caminho_arquivo=f"uploads/{oid}/a{n}.jpg"))
    db.add(models.PreDiagnostico(ocorrencia_id=oid, tipo_falha_id=tipos["Rolamento"].id, confianca=0.5, modelo_versao="foto-clip-v2b"))
    antigo = models.LogAuditoria(ocorrencia_id=oid, usuario_id=tecnico.id, acao="ocorrencia_criada", detalhes="{}")
    db.add(antigo)
    o.numero_rat = "12345"
    db.flush()
    antigo_id, motor_id = antigo.id, motor.id

    r = client.delete(f"/ocorrencias/{oid}", headers=h_admin)
    assert r.status_code == 200, r.text
    assert r.json() == {"excluida": True, "ocorrencia_id": oid, "arquivos_removidos": True}
    assert not pasta.exists()

    db.expire_all()
    assert db.get(models.Ocorrencia, oid) is None
    assert db.get(models.Motor, motor_id) is not None  # o motor permanece
    assert db.scalar(select(func.count()).select_from(models.Evidencia).where(models.Evidencia.ocorrencia_id == oid)) == 0
    assert db.scalar(select(func.count()).select_from(models.PreDiagnostico).where(models.PreDiagnostico.ocorrencia_id == oid)) == 0
    # o log antigo sobrevive, com ocorrencia_id NULL
    sobrevivente = db.get(models.LogAuditoria, antigo_id)
    assert sobrevivente is not None and sobrevivente.ocorrencia_id is None
    # auditoria da exclusão: sem ocorrencia_id e sem nome de cliente nem relato
    exclusoes = db.scalars(
        select(models.LogAuditoria).where(
            models.LogAuditoria.acao == "ocorrencia_excluida", models.LogAuditoria.usuario_id == admin.id
        )
    ).all()
    assert len(exclusoes) == 1 and exclusoes[0].ocorrencia_id is None
    texto = exclusoes[0].detalhes
    detalhes = json.loads(texto)
    assert detalhes == {
        "codigo": f"OC-{oid:04d}",
        "numero_rat": "12345",
        "codigo_motobomba": "9000.0001",
        "numero_op": motor.numero_op,
        "status": "aberta",
        "evidencias": 2,
        "admin_id": admin.id,
    }
    assert "Cliente Ficticio" not in texto and "Relato ficticio" not in texto


def test_exclusao_com_laudo_da_409(client, db, nova_ocorrencia, h_admin, h_analista, tipos):
    o = nova_ocorrencia()
    assert client.post(f"/ocorrencias/{o.id}/laudo", json=corpo(tipos["Rolamento"]), headers=h_analista).status_code == 201
    r = client.delete(f"/ocorrencias/{o.id}", headers=h_admin)
    assert r.status_code == 409
    assert r.json()["detail"] == "Ocorrência com laudo ou decisão registrada não pode ser excluída."
    db.expire_all()
    assert db.get(models.Ocorrencia, o.id) is not None


def test_laudo_com_desfecho_cortesia(client, nova_ocorrencia, h_analista, tipos):
    """Exige a migração b7c4e2a91d03 (valor 'cortesia' no enum desfecho do banco)."""
    o = nova_ocorrencia()
    r = client.post(
        f"/ocorrencias/{o.id}/laudo", json=corpo(tipos["Rolamento"], desfecho="cortesia"), headers=h_analista
    )
    assert r.status_code == 201, r.text
    assert r.json()["desfecho"] == "cortesia"
    r = client.get(f"/ocorrencias/{o.id}/laudo/pdf", headers=h_analista)
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
