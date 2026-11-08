import pymupdf
import pytest
from PIL import Image
from sqlalchemy import select

import models

S = models.StatusOcorrencia


def corpo(tipo, procedente=False, **extra):
    return {"tipo_falha_id": tipo.id, "garantia_procedente": procedente, "desfecho": "devolucao", **extra}


def _foto(db, uploads, ocorrencia, nome, tipo=models.TipoEvidencia.foto, tamanho=(1200, 900)):
    pasta = uploads / str(ocorrencia.id)
    pasta.mkdir(exist_ok=True)
    # Cor diferente por arquivo: o ReportLab reaproveita imagens idênticas.
    cor = (len(list(pasta.iterdir())) * 30 % 256, 90, 120)
    Image.new("RGB", tamanho, cor).save(pasta / nome)
    db.add(models.Evidencia(ocorrencia_id=ocorrencia.id, tipo=tipo, caminho_arquivo=f"uploads/{ocorrencia.id}/{nome}"))
    db.flush()


def _imagens_no_pdf(conteudo: bytes) -> int:
    """Quantas imagens estão desenhadas no PDF (somando todas as páginas)."""
    with pymupdf.open(stream=conteudo, filetype="pdf") as doc:
        return sum(len(p.get_image_info()) for p in doc)


@pytest.mark.parametrize("n_fotos", [0, 1, 3, 6])
def test_pdf_com_fotos(client, db, uploads, nova_ocorrencia, h_analista, tipos, n_fotos):
    o = nova_ocorrencia(S.em_analise)
    o.numero_rat = "12345"
    for i in range(n_fotos):
        _foto(db, uploads, o, f"f{i}.jpg", tamanho=(1200, 900) if i % 2 else (700, 1000))
    _foto(db, uploads, o, "etiqueta.png", tipo=models.TipoEvidencia.etiqueta_motor)

    r = client.post(
        f"/ocorrencias/{o.id}/laudo",
        json=corpo(tipos["Rolamento"], detalhes_desfecho="Conclusão fictícia com acentuação: ação, não."),
        headers=h_analista,
    )
    assert r.status_code == 201, r.text
    numero = r.json()["numero_laudo"]
    assert r.json()["arquivo_pdf"] == f"uploads/laudos/{numero}.pdf"
    assert (uploads / "laudos" / f"{numero}.pdf").is_file()

    r = client.get(f"/ocorrencias/{o.id}/laudo/pdf", headers=h_analista)
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF")
    assert _imagens_no_pdf(r.content) == min(n_fotos, 3) + 2  # até 3 fotos + etiqueta + logo
    with pymupdf.open(stream=r.content, filetype="pdf") as doc:
        assert doc.page_count == 1
        texto = "".join(p.get_text() for p in doc)
    assert numero in texto and "GARANTIA IMPROCEDENTE" in texto
    assert "Conclusão fictícia com acentuação: ação, não." in texto
    assert "Cliente Ficticio" not in texto  # o cliente não entra no laudo
    assert "ASSISTÊNCIA TÉCNICA AUTORIZADA" not in texto
    assert "Assinatura" not in texto  # laudo digital, sem campo de assinatura
    assert "Laudo emitido eletronicamente" in texto


def test_pdf_usa_no_maximo_3_fotos(client, db, uploads, nova_ocorrencia, h_analista, tipos):
    o = nova_ocorrencia()
    for i in range(8):
        _foto(db, uploads, o, f"f{i}.jpg")
    assert client.post(f"/ocorrencias/{o.id}/laudo", json=corpo(tipos["Rolamento"]), headers=h_analista).status_code == 201
    r = client.get(f"/ocorrencias/{o.id}/laudo/pdf", headers=h_analista)
    assert r.status_code == 200 and _imagens_no_pdf(r.content) == 3 + 1  # 3 fotos + logo (sem etiqueta)


def test_pdf_procedente_da_404(client, nova_ocorrencia, h_analista, tipos):
    o = nova_ocorrencia()
    r = client.post(f"/ocorrencias/{o.id}/laudo", json=corpo(tipos["Rolamento"], True), headers=h_analista)
    assert r.status_code == 201 and r.json()["arquivo_pdf"] is None
    r = client.get(f"/ocorrencias/{o.id}/laudo/pdf", headers=h_analista)
    assert r.status_code == 404
    assert "procedente" in r.json()["detail"].lower()


def test_pdf_sem_laudo_da_404(client, nova_ocorrencia, h_analista):
    assert client.get(f"/ocorrencias/{nova_ocorrencia().id}/laudo/pdf", headers=h_analista).status_code == 404


def test_pdf_sem_token_da_401(client, nova_ocorrencia, h_analista, tipos):
    o = nova_ocorrencia()
    client.post(f"/ocorrencias/{o.id}/laudo", json=corpo(tipos["Rolamento"]), headers=h_analista)
    assert client.get(f"/ocorrencias/{o.id}/laudo/pdf").status_code == 401


def test_pdf_gerado_sob_demanda_se_o_arquivo_sumiu(client, db, uploads, nova_ocorrencia, h_tecnico, h_analista, tipos):
    o = nova_ocorrencia()
    numero = client.post(f"/ocorrencias/{o.id}/laudo", json=corpo(tipos["Rolamento"]), headers=h_analista).json()[
        "numero_laudo"
    ]
    arquivo = uploads / "laudos" / f"{numero}.pdf"
    arquivo.unlink()
    r = client.get(f"/ocorrencias/{o.id}/laudo/pdf", headers=h_tecnico)  # leitura vale para qualquer logado
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert arquivo.is_file()
    db.expire_all()
    laudo = db.scalar(select(models.Laudo).where(models.Laudo.ocorrencia_id == o.id))
    assert laudo.arquivo_pdf == f"uploads/laudos/{numero}.pdf"


def test_pdf_com_parecer_longo_continua_em_uma_pagina(client, db, uploads, nova_ocorrencia, h_analista, tipos):
    """Texto longo + 3 fotos + etiqueta: o modo compacto mantém o laudo em uma página."""
    o = nova_ocorrencia()
    for i in range(3):
        _foto(db, uploads, o, f"f{i}.jpg")
    _foto(db, uploads, o, "etiqueta.png", tipo=models.TipoEvidencia.etiqueta_motor)
    paragrafo = "Texto de conclusão fictício para testar o tamanho do parecer no laudo. " * 8
    corpo_longo = corpo(tipos["Rolamento"], detalhes_desfecho="\n".join([paragrafo] * 3))
    assert client.post(f"/ocorrencias/{o.id}/laudo", json=corpo_longo, headers=h_analista).status_code == 201
    r = client.get(f"/ocorrencias/{o.id}/laudo/pdf", headers=h_analista)
    with pymupdf.open(stream=r.content, filetype="pdf") as doc:
        assert doc.page_count == 1
