"""seed_demo.py: só dados fictícios, só em banco sem ocorrências e só com confirmação digitada.

Tudo dentro da transação desfeita da fixture db; as imagens vão para a pasta temporária `uploads`.
"""

import pytest
from PIL import Image
from sqlalchemy import func, select

import main
import models
import seed_demo


def _contar(db, modelo):
    return db.scalar(select(func.count()).select_from(modelo))


def test_recusa_quando_ja_existem_ocorrencias(db, nova_ocorrencia, uploads, admin):
    nova_ocorrencia()
    antes = {m: _contar(db, m) for m in (models.Motor, models.Ocorrencia, models.Evidencia)}
    with pytest.raises(seed_demo.Recusa, match="não está vazia"):
        seed_demo.semear(db, base_dir=main.BASE_DIR)
    assert {m: _contar(db, m) for m in antes} == antes
    assert not any(uploads.iterdir())  # nenhuma imagem gravada


def test_recusa_sem_administrador(db, uploads):
    if _contar(db, models.Ocorrencia):
        pytest.skip("banco de teste com ocorrências gravadas fora da transação")
    db.execute(models.Usuario.__table__.update().values(ativo=False))  # desfeito no fim do teste
    with pytest.raises(seed_demo.Recusa, match="criar_admin"):
        seed_demo.semear(db, base_dir=main.BASE_DIR)
    assert not any(uploads.iterdir())


def test_banco_sem_ocorrencias_recebe_dados_ficticios_com_imagens_validas(db, admin, uploads):
    if _contar(db, models.Ocorrencia):
        pytest.skip("banco de teste com ocorrências gravadas fora da transação")
    gravados = []
    contagem = seed_demo.semear(db, base_dir=main.BASE_DIR, gravados=gravados)

    n_imagens = len(seed_demo.OCORRENCIAS) * (1 + seed_demo.FOTOS_POR_OCORRENCIA)
    assert contagem["ocorrencias"] == len(seed_demo.OCORRENCIAS)
    assert contagem["evidencias"] == n_imagens == len(gravados)
    ocorrencias = db.scalars(select(models.Ocorrencia)).all()
    assert all(o.numero_rat is None and "Fictício" in o.cliente_nome for o in ocorrencias)
    responsaveis = {o.tecnico_id for o in ocorrencias}
    assert responsaveis and all(db.get(models.Usuario, i).perfil == models.PerfilUsuario.admin for i in responsaveis)

    evidencias = db.scalars(select(models.Evidencia)).all()
    assert len(evidencias) == n_imagens
    assert {e.tipo for e in evidencias} == {models.TipoEvidencia.etiqueta_motor, models.TipoEvidencia.foto}
    for e in evidencias:
        # A API acha o arquivo pelo mesmo caminho relativo que ela mesma grava nos uploads.
        caminho = main._caminho_de_upload(e.caminho_arquivo)
        assert caminho is not None and caminho.parent.name == str(e.ocorrencia_id)
        assert main.tipo_pela_assinatura(caminho.read_bytes()[:12]) == "image/png"
        with Image.open(caminho) as im:
            assert im.size[0] >= 800


def test_erro_no_meio_apaga_as_imagens_ja_gravadas(db, admin, uploads, monkeypatch):
    if _contar(db, models.Ocorrencia):
        pytest.skip("banco de teste com ocorrências gravadas fora da transação")
    original = seed_demo.imagem_avaria
    chamadas = []

    def falha_na_terceira(*args):
        chamadas.append(args)
        if len(chamadas) == 3:
            raise RuntimeError("falha simulada")
        return original(*args)

    monkeypatch.setattr(seed_demo, "imagem_avaria", falha_na_terceira)
    with pytest.raises(RuntimeError):
        seed_demo.semear(db, base_dir=main.BASE_DIR)
    assert not [p for p in uploads.rglob("*") if p.is_file()]


def test_sem_digitar_demo_nada_e_gravado(monkeypatch):
    if seed_demo_tem_ocorrencias():
        pytest.skip("banco de teste com ocorrências gravadas")

    def nao_deve_gravar(*_a, **_k):
        raise AssertionError("semear() não deveria ser chamado sem a confirmação")

    monkeypatch.setattr(seed_demo, "semear", nao_deve_gravar)
    monkeypatch.setattr("builtins.input", lambda _rotulo: "sim")
    with pytest.raises(SystemExit, match="Cancelado"):
        seed_demo.main()


def seed_demo_tem_ocorrencias() -> bool:
    from database import SessionLocal

    with SessionLocal() as s:
        return not seed_demo.ocorrencias_vazia(s)
