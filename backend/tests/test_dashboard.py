"""O banco de desenvolvimento já tem dados: os testes comparam diferenças (antes/depois)."""

from datetime import timedelta

from sqlalchemy import delete

import models
from datas import agora_utc

S = models.StatusOcorrencia


def _laudo(client, ocorrencia, tipo, headers, procedente=False, desfecho="devolucao"):
    r = client.post(
        f"/ocorrencias/{ocorrencia.id}/laudo",
        json={"tipo_falha_id": tipo.id, "garantia_procedente": procedente, "desfecho": desfecho},
        headers=headers,
    )
    assert r.status_code == 201, r.text


def _pre_diagnostico(db, ocorrencia, tipo_texto, sugerido=None):
    """Linhas de pre_diagnosticos: só a fonte texto (sem sugestão) ou também a sugestão."""
    linhas = [(tipo_texto, "texto-tfidf-v2")] + ([(sugerido, "sugestao-v2")] if sugerido else [])
    for tipo, versao in linhas:
        db.add(models.PreDiagnostico(ocorrencia_id=ocorrencia.id, tipo_falha_id=tipo.id, confianca=0.5, modelo_versao=versao))
    db.flush()


def test_dashboard_sem_token_da_401(client):
    assert client.get("/dashboard").status_code == 401


def test_dashboard_contagens(client, db, nova_ocorrencia, h_analista, h_tecnico, tipos):
    antes = client.get("/dashboard", headers=h_tecnico).json()
    rol, bob = tipos["Rolamento"], tipos["Bobinagem/Estator"]

    aberta_antiga = nova_ocorrencia()
    aberta_antiga.atualizada_em = agora_utc() - timedelta(days=10)
    nova_ocorrencia(S.aguardando_info)  # recente: não conta como sem atualização
    concluida_antiga = nova_ocorrencia(S.concluida)
    concluida_antiga.atualizada_em = agora_utc() - timedelta(days=10)  # concluída nunca conta
    db.flush()

    o_nao_usada, o_sem, o_conc, o_disc = (nova_ocorrencia() for _ in range(4))
    _pre_diagnostico(db, o_sem, rol)
    _pre_diagnostico(db, o_conc, rol, sugerido=rol)
    _pre_diagnostico(db, o_disc, rol, sugerido=bob)
    _laudo(client, o_nao_usada, rol, h_analista)
    _laudo(client, o_sem, rol, h_analista, procedente=True, desfecho="reembolso")
    _laudo(client, o_conc, rol, h_analista)
    _laudo(client, o_disc, rol, h_analista, desfecho="outro")

    r = client.get("/dashboard", headers=h_tecnico)
    assert r.status_code == 200
    depois = r.json()

    def delta(*chaves):
        a, d = antes, depois
        for c in chaves:
            a, d = a[c], d[c]
        return d - a

    assert delta("total_ocorrencias") == 7
    assert delta("por_status", "aberta") == 1
    assert delta("por_status", "aguardando_info") == 1
    assert delta("por_status", "concluida") == 5  # 1 criada concluída + 4 com laudo
    assert delta("por_status", "em_analise") == 0
    assert delta("sem_atualizacao") == 1
    assert depois["dias_sem_atualizacao"] == 5
    assert delta("total_laudos") == 4
    assert delta("por_garantia", "procedente") == 1
    assert delta("por_garantia", "improcedente") == 3
    assert delta("por_desfecho", "devolucao") == 2
    assert delta("por_desfecho", "reembolso") == 1
    assert delta("por_desfecho", "outro") == 1
    tipo_antes = {t["tipo_falha"]: t["total"] for t in antes["laudos_por_tipo_falha"]}
    tipo_depois = {t["tipo_falha"]: t["total"] for t in depois["laudos_por_tipo_falha"]}
    assert tipo_depois["Rolamento"] - tipo_antes.get("Rolamento", 0) == 4
    for categoria in ("ia_nao_usada", "ia_sem_sugestao", "ia_concordou", "ia_discordou"):
        assert delta("ia", categoria) == 1, categoria
    ia = depois["ia"]
    assert ia["taxa_concordancia"] == ia["ia_concordou"] / (ia["ia_concordou"] + ia["ia_discordou"])


def test_dashboard_taxa_null_sem_comparaveis(client, db, nova_ocorrencia, h_analista, tipos):
    # Apaga os logs de emissão só dentro da transação do teste (desfeita no fim, nada é gravado).
    db.execute(
        delete(models.LogAuditoria).where(models.LogAuditoria.acao.in_(("laudo_emitido", "decisao_registrada")))
    )
    db.flush()
    _laudo(client, nova_ocorrencia(), tipos["Rolamento"], h_analista)  # IA não usada
    ia = client.get("/dashboard", headers=h_analista).json()["ia"]
    assert ia == {
        "ia_nao_usada": 1,
        "ia_sem_sugestao": 0,
        "ia_concordou": 0,
        "ia_discordou": 0,
        "taxa_concordancia": None,
    }
