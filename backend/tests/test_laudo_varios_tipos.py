"""Laudo com mais de um tipo de falha (principal + adicionais) e concordância com a IA por conjunto.

Exige a migração c3e9a5f17b20 (tabela laudo_tipos_adicionais).
"""

import json

import pymupdf
import pytest
from sqlalchemy import select

import models


def corpo(principal, adicionais=(), procedente=False, **extra):
    return {
        "tipo_falha_id": principal.id,
        "tipos_adicionais_ids": [t.id for t in adicionais],
        "garantia_procedente": procedente,
        "desfecho": "devolucao",
        **extra,
    }


def _sugestoes(db, ocorrencia, *tipos_sugeridos):
    """Linhas de pré-diagnóstico: fonte texto e uma linha de sugestão por tipo sugerido."""
    for t in tipos_sugeridos:
        db.add(models.PreDiagnostico(ocorrencia_id=ocorrencia.id, tipo_falha_id=t.id, confianca=0.8, modelo_versao="texto-tfidf-v2"))
    for i, t in enumerate(tipos_sugeridos):
        db.add(models.PreDiagnostico(ocorrencia_id=ocorrencia.id, tipo_falha_id=t.id, confianca=0.9 - i / 10, modelo_versao="sugestao-v2"))
    db.flush()


def _detalhes_do_log(db, ocorrencia_id):
    db.expire_all()
    log = db.scalar(
        select(models.LogAuditoria).where(
            models.LogAuditoria.ocorrencia_id == ocorrencia_id, models.LogAuditoria.acao == "laudo_emitido"
        )
    )
    return json.loads(log.detalhes) if isinstance(log.detalhes, str) else log.detalhes


def test_laudo_com_dois_tipos(client, db, uploads, nova_ocorrencia, h_analista, tipos):
    bob, rol = tipos["Bobinagem/Estator"], tipos["Rolamento"]
    o = nova_ocorrencia()
    r = client.post(f"/ocorrencias/{o.id}/laudo", json=corpo(bob, [rol]), headers=h_analista)
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["tipo_falha"]["id"] == bob.id  # principal
    assert [t["id"] for t in j["tipos_falha"]] == [bob.id, rol.id]

    assert [t["id"] for t in client.get(f"/ocorrencias/{o.id}/laudo", headers=h_analista).json()["tipos_falha"]] == [bob.id, rol.id]

    historico = client.get("/laudos", params={"q": j["numero_laudo"]}, headers=h_analista).json()
    assert historico[0]["tipo_falha"] == "Bobinagem/Estator + Rolamento"

    pdf = client.get(f"/ocorrencias/{o.id}/laudo/pdf", headers=h_analista)
    with pymupdf.open(stream=pdf.content, filetype="pdf") as doc:
        texto = "".join(p.get_text() for p in doc)
    assert "Tipos de falha" in texto and "Bobinagem/Estator + Rolamento" in texto


def test_laudo_com_um_tipo_continua_igual(client, nova_ocorrencia, h_analista, tipos):
    rol = tipos["Rolamento"]
    o = nova_ocorrencia()
    # Sem tipos_adicionais_ids no corpo (formato antigo da API).
    r = client.post(
        f"/ocorrencias/{o.id}/laudo",
        json={"tipo_falha_id": rol.id, "garantia_procedente": True, "desfecho": "devolucao"},
        headers=h_analista,
    )
    assert r.status_code == 201, r.text
    assert [t["id"] for t in r.json()["tipos_falha"]] == [rol.id]


@pytest.mark.parametrize(
    "caso",
    ["principal_repetido_nos_adicionais", "adicional_repetido", "adicional_inexistente"],
)
def test_validacao_dos_tipos(client, db, nova_ocorrencia, h_analista, tipos, caso):
    bob, rol = tipos["Bobinagem/Estator"], tipos["Rolamento"]
    o = nova_ocorrencia()
    c = corpo(bob)
    if caso == "principal_repetido_nos_adicionais":
        c["tipos_adicionais_ids"] = [bob.id]
    elif caso == "adicional_repetido":
        c["tipos_adicionais_ids"] = [rol.id, rol.id]
    else:
        c["tipos_adicionais_ids"] = [999999]
    r = client.post(f"/ocorrencias/{o.id}/laudo", json=c, headers=h_analista)
    assert r.status_code == 422
    db.expire_all()
    assert db.scalar(select(models.Laudo).where(models.Laudo.ocorrencia_id == o.id)) is None


@pytest.mark.parametrize(
    "escolha, esperado",
    [("os_dois", "ia_concordou"), ("so_bobinagem", "ia_discordou"), ("so_rolamento", "ia_discordou")],
)
def test_concordancia_por_conjunto(client, db, nova_ocorrencia, h_analista, tipos, escolha, esperado):
    """A IA sugeriu os dois tipos: só concorda quando o analista escolhe exatamente os dois."""
    bob, rol = tipos["Bobinagem/Estator"], tipos["Rolamento"]
    o = nova_ocorrencia()
    _sugestoes(db, o, bob, rol)
    c = {"os_dois": corpo(bob, [rol]), "so_bobinagem": corpo(bob), "so_rolamento": corpo(rol)}[escolha]
    r = client.post(f"/ocorrencias/{o.id}/laudo", json=c, headers=h_analista)
    assert r.status_code == 201, r.text
    assert r.json()["ia"] == esperado
    detalhes = _detalhes_do_log(db, o.id)
    assert detalhes["tipo_sugerido"] == bob.id  # principal: maior confiança
    assert detalhes["tipos_sugeridos"] == [bob.id, rol.id]


def test_relatorios_contam_todos_os_tipos_do_laudo(client, nova_ocorrencia, h_analista, tipos):
    bob, rol = tipos["Bobinagem/Estator"], tipos["Rolamento"]

    def contagem():
        d = client.get("/dashboard", headers=h_analista).json()
        return {c["tipo_falha"]: c["total"] for c in d["laudos_por_tipo_falha"]}

    antes = contagem()
    o = nova_ocorrencia()
    assert client.post(f"/ocorrencias/{o.id}/laudo", json=corpo(bob, [rol], procedente=True), headers=h_analista).status_code == 201
    depois = contagem()
    assert depois.get("Bobinagem/Estator", 0) - antes.get("Bobinagem/Estator", 0) == 1
    assert depois.get("Rolamento", 0) - antes.get("Rolamento", 0) == 1
