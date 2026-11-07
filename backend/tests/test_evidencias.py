"""POST /ocorrencias/{id}/evidencias: o conteúdo real do arquivo (assinatura) precisa bater com o tipo.

Os arquivos vão para a pasta temporária da fixture `uploads`; nada é gravado em backend/uploads.
"""

import io

import pytest
from PIL import Image
from sqlalchemy import select

import models


def _imagem(formato: str) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (8, 8), (200, 30, 30)).save(buffer, format=formato)
    return buffer.getvalue()


def _enviar(client, ocorrencia_id, headers, nome, conteudo, content_type, tipo="foto"):
    return client.post(
        f"/ocorrencias/{ocorrencia_id}/evidencias",
        files={"arquivo": (nome, conteudo, content_type)},
        data={"tipo": tipo},
        headers=headers,
    )


def _arquivos(uploads):
    return [p for p in uploads.rglob("*") if p.is_file()]


def _evidencias(db, ocorrencia_id):
    db.expire_all()
    return db.scalars(select(models.Evidencia).where(models.Evidencia.ocorrencia_id == ocorrencia_id)).all()


@pytest.mark.parametrize(
    "formato, content_type, nome",
    [("JPEG", "image/jpeg", "avaria.jpg"), ("PNG", "image/png", "avaria.png"), ("WEBP", "image/webp", "avaria.webp")],
)
def test_imagem_valida_e_gravada(client, db, uploads, nova_ocorrencia, h_analista, formato, content_type, nome):
    o = nova_ocorrencia()
    r = _enviar(client, o.id, h_analista, nome, _imagem(formato), content_type)
    assert r.status_code == 201, r.text
    assert len(_arquivos(uploads)) == 1
    assert len(_evidencias(db, o.id)) == 1


def test_arquivo_falso_com_extensao_jpg_da_400(client, db, uploads, nova_ocorrencia, h_analista):
    o = nova_ocorrencia()
    falso = b"<html><script>alert(1)</script></html>"
    r = _enviar(client, o.id, h_analista, "foto.jpg", falso, "image/jpeg")
    assert r.status_code == 400
    assert "não é uma imagem JPEG, PNG ou WebP válida" in r.json()["detail"]
    assert _arquivos(uploads) == []
    assert _evidencias(db, o.id) == []


def test_arquivo_vazio_da_400(client, db, uploads, nova_ocorrencia, h_analista):
    o = nova_ocorrencia()
    r = _enviar(client, o.id, h_analista, "vazio.jpg", b"", "image/jpeg")
    assert r.status_code == 400
    assert "arquivo vazio" in r.json()["detail"]
    assert _arquivos(uploads) == []
    assert _evidencias(db, o.id) == []


def test_conteudo_de_outro_tipo_da_400(client, db, uploads, nova_ocorrencia, h_analista):
    """PNG verdadeiro enviado como image/jpeg: o conteúdo não bate com o tipo informado."""
    o = nova_ocorrencia()
    r = _enviar(client, o.id, h_analista, "foto.jpg", _imagem("PNG"), "image/jpeg")
    assert r.status_code == 400
    assert r.json()["detail"] == "O conteúdo do arquivo (PNG) não corresponde ao tipo informado (JPEG)."
    assert _arquivos(uploads) == []


def test_content_type_nao_aceito_continua_415(client, uploads, nova_ocorrencia, h_analista):
    o = nova_ocorrencia()
    r = _enviar(client, o.id, h_analista, "laudo.pdf", b"%PDF-1.7 ...", "application/pdf")
    assert r.status_code == 415
    assert _arquivos(uploads) == []


def test_imagem_valida_como_etiqueta(client, db, uploads, nova_ocorrencia, h_analista):
    o = nova_ocorrencia()
    r = _enviar(client, o.id, h_analista, "etiqueta.jpg", _imagem("JPEG"), "image/jpeg", tipo="etiqueta_motor")
    assert r.status_code == 201, r.text
    assert _evidencias(db, o.id)[0].tipo == models.TipoEvidencia.etiqueta_motor
