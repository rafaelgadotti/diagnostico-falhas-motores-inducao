"""POST /ocorrencias/{id}/pre-diagnostico: a análise não pode ser refeita depois do laudo.

A inferência é trocada por funções falsas (os testes nunca carregam os modelos de IA).
"""

import pytest
from sqlalchemy import select

import main
import models

S = models.StatusOcorrencia
CORPO_LAUDO = {"garantia_procedente": False, "desfecho": "devolucao"}


@pytest.fixture()
def ia_falsa(monkeypatch):
    """Inferência falsa e determinística; `chamadas` conta quantas análises rodaram."""
    chamadas = []
    scores = {"bobinagem_estator": 0.9, "rolamento": 0.1}

    def texto(_relato):
        chamadas.append("texto")
        return {"disponivel": True, "motivo": None, "scores": scores, "casos_parecidos": []}

    def fotos(_caminhos):
        return {"disponivel": False, "motivo": "Nenhuma foto legível.", "n_fotos": 0, "scores": None}

    monkeypatch.setattr(main.inferencia, "analisar_texto", texto)
    monkeypatch.setattr(main.inferencia, "analisar_fotos", fotos)
    monkeypatch.setattr(main.inferencia, "versoes", lambda: ("texto-teste", "foto-teste"))
    return chamadas


def _linhas_ia(db, ocorrencia_id):
    db.expire_all()
    return db.scalars(
        select(models.PreDiagnostico).where(models.PreDiagnostico.ocorrencia_id == ocorrencia_id)
    ).all()


def test_analise_em_ocorrencia_aberta_funciona(client, db, nova_ocorrencia, h_analista, tipos, ia_falsa):
    o = nova_ocorrencia()
    r = client.post(f"/ocorrencias/{o.id}/pre-diagnostico", headers=h_analista)
    assert r.status_code == 200
    assert ia_falsa == ["texto"]
    assert len(_linhas_ia(db, o.id)) == 2  # só a fonte texto (2 rótulos), sem sugestão


@pytest.mark.parametrize("procedente", [False, True])
def test_analise_depois_do_laudo_da_409(client, db, nova_ocorrencia, h_analista, tipos, ia_falsa, procedente):
    o = nova_ocorrencia()
    corpo = {**CORPO_LAUDO, "tipo_falha_id": tipos["Rolamento"].id, "garantia_procedente": procedente}
    assert client.post(f"/ocorrencias/{o.id}/laudo", json=corpo, headers=h_analista).status_code == 201
    antes = len(_linhas_ia(db, o.id))

    r = client.post(f"/ocorrencias/{o.id}/pre-diagnostico", headers=h_analista)
    assert r.status_code == 409
    assert "já tem laudo" in r.json()["detail"]
    assert ia_falsa == []  # recusa antes de rodar a inferência
    assert len(_linhas_ia(db, o.id)) == antes


def test_analise_em_ocorrencia_concluida_da_409(client, nova_ocorrencia, h_analista, tipos, ia_falsa):
    o = nova_ocorrencia(S.concluida)
    assert client.post(f"/ocorrencias/{o.id}/pre-diagnostico", headers=h_analista).status_code == 409
    assert ia_falsa == []


def test_laudo_emitido_durante_a_inferencia_nao_e_sobrescrito(
    client, db, nova_ocorrencia, h_analista, tipos, monkeypatch
):
    """Simula a carga lenta dos modelos: o laudo é emitido enquanto a análise roda."""
    o = nova_ocorrencia()
    corpo = {**CORPO_LAUDO, "tipo_falha_id": tipos["Rolamento"].id}

    def texto_lento(_relato):
        assert client.post(f"/ocorrencias/{o.id}/laudo", json=corpo, headers=h_analista).status_code == 201
        return {"disponivel": True, "motivo": None, "scores": {"bobinagem_estator": 0.9, "rolamento": 0.1}, "casos_parecidos": []}

    monkeypatch.setattr(main.inferencia, "analisar_texto", texto_lento)
    monkeypatch.setattr(
        main.inferencia, "analisar_fotos", lambda _c: {"disponivel": False, "motivo": "x", "n_fotos": 0, "scores": None}
    )
    monkeypatch.setattr(main.inferencia, "versoes", lambda: ("texto-teste", "foto-teste"))

    r = client.post(f"/ocorrencias/{o.id}/pre-diagnostico", headers=h_analista)
    assert r.status_code == 409
    assert _linhas_ia(db, o.id) == []
    db.expire_all()
    assert db.scalar(select(models.Laudo).where(models.Laudo.ocorrencia_id == o.id)) is not None


@pytest.fixture()
def ia_dois_tipos(monkeypatch):
    """Relato e fotos indicam os DOIS tipos (Rolamento um pouco mais forte)."""
    texto = {"bobinagem_estator": 0.6, "rolamento": 0.8}
    foto = {"bobinagem_estator": 0.7, "rolamento": 0.9}
    monkeypatch.setattr(
        main.inferencia,
        "analisar_texto",
        lambda _r: {"disponivel": True, "motivo": None, "scores": texto, "casos_parecidos": []},
    )
    monkeypatch.setattr(
        main.inferencia,
        "analisar_fotos",
        lambda _c: {"disponivel": True, "motivo": None, "n_fotos": 2, "scores": foto},
    )
    monkeypatch.setattr(main.inferencia, "versoes", lambda: ("texto-teste", "foto-teste"))


def test_ia_sugere_os_dois_tipos_quando_ambos_sao_indicados(client, nova_ocorrencia, h_analista, tipos, ia_dois_tipos):
    o = nova_ocorrencia()
    r = client.post(f"/ocorrencias/{o.id}/pre-diagnostico", headers=h_analista)
    assert r.status_code == 200, r.text
    j = r.json()
    assert [s["nome"] for s in j["sugestoes"]] == ["Rolamento", "Bobinagem/Estator"]
    assert j["sugestao"]["nome"] == "Rolamento"  # principal = maior confiança
    # O GET devolve o mesmo, na mesma ordem.
    g = client.get(f"/ocorrencias/{o.id}/pre-diagnostico", headers=h_analista).json()
    assert [s["nome"] for s in g["sugestoes"]] == ["Rolamento", "Bobinagem/Estator"]


def test_rodar_a_ia_assume_a_ocorrencia_aberta(client, db, nova_ocorrencia, h_analista, tipos, ia_falsa):
    o = nova_ocorrencia()
    assert client.post(f"/ocorrencias/{o.id}/pre-diagnostico", headers=h_analista).status_code == 200
    db.expire_all()
    assert db.get(models.Ocorrencia, o.id).status == S.em_analise
    log = db.scalar(
        select(models.LogAuditoria).where(
            models.LogAuditoria.ocorrencia_id == o.id, models.LogAuditoria.acao == "analise_assumida"
        )
    )
    assert log is not None and "analise_ia" in str(log.detalhes)


def test_rodar_a_ia_nao_muda_quem_aguarda_informacao(client, db, nova_ocorrencia, h_analista, tipos, ia_falsa):
    o = nova_ocorrencia(S.aguardando_info)
    assert client.post(f"/ocorrencias/{o.id}/pre-diagnostico", headers=h_analista).status_code == 200
    db.expire_all()
    assert db.get(models.Ocorrencia, o.id).status == S.aguardando_info


def test_ia_indisponivel_nao_devolve_caminho_interno(client, nova_ocorrencia, h_analista, tipos, monkeypatch):
    """503 com mensagem genérica: o detalhe (com pastas do servidor) fica só no log."""

    def falha(_relato):
        raise main.inferencia.ModelosIndisponiveis(r"Arquivos de modelo ausentes em D:\pasta\modelos: x.joblib.")

    monkeypatch.setattr(main.inferencia, "analisar_texto", falha)
    o = nova_ocorrencia()
    r = client.post(f"/ocorrencias/{o.id}/pre-diagnostico", headers=h_analista)
    assert r.status_code == 503
    detalhe = r.json()["detail"]
    assert "IA indisponível" in detalhe
    assert "D:" not in detalhe and "joblib" not in detalhe and "pasta" not in detalhe
