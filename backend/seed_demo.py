"""Dados de DEMONSTRAÇÃO, 100% fictícios: motobombas, ocorrências e fotos geradas na hora (Pillow).

Serve para ver o sistema funcionando num banco novo (ex.: o computador do professor), sem nenhum
dado real. Nada aqui vem de RATs, clientes ou fotos de verdade: as imagens são desenhos com o
aviso "IMAGEM FICTÍCIA" e as ocorrências não têm número de RAT.

Travas de segurança:
- só roda com a tabela de ocorrências VAZIA (recusa num banco que já tem ocorrências);
- pede confirmação digitada (DEMO) antes de gravar;
- se algo falhar, desfaz o banco e apaga as imagens que já tinha gravado.

Uso (dentro de backend/, com o venv ativado, depois de `alembic upgrade head` e `criar_admin.py`):
    python seed_demo.py
"""

import sys
from pathlib import Path
from uuid import uuid4

from PIL import Image, ImageDraw, ImageFont
from sqlalchemy import func, select
from sqlalchemy.engine import make_url

import models
from config import BACKEND_DIR, settings
from datas import agora_utc
from seed_dev import TIPOS_FALHA

CONFIRMACAO = "DEMO"

# (código da motobomba, OP, modelo) -- números fictícios, prefixo 9999 e OPs 999xxx.
MOTOBOMBAS = [
    ("9999.0001", "999001", "Motobomba Demonstração A (fictícia)"),
    ("9999.0002", "999002", "Motobomba Demonstração B (fictícia)"),
    ("9999.0003", "999003", "Motobomba Demonstração C (fictícia)"),
    ("9999.0004", "999004", "Motobomba Demonstração D (fictícia)"),
]

# (índice da motobomba, cliente, status, relato, desenho das fotos)
OCORRENCIAS = [
    (0, "Cliente Fictício 01", models.StatusOcorrencia.aberta,
     ("Motor parou de funcionar depois de uma queda de energia. Bobina com cheiro de queimado e "
      "verniz escurecido no estator."), "bobina"),
    (1, "Cliente Fictício 02", models.StatusOcorrencia.em_analise,
     ("Ruído alto e vibração no lado do acoplamento. Rolamento com folga e marcas de "
      "superaquecimento na pista."), "rolamento"),
    (2, "Cliente Fictício 03", models.StatusOcorrencia.aguardando_info,
     "Motor desarma o disjuntor ao ligar. Isolação da bobinagem baixa no teste de megômetro.",
     "bobina"),
    (3, "Cliente Fictício 04", models.StatusOcorrencia.aberta,
     "Carcaça trincada perto da base de fixação após transporte. Motor gira, mas com barulho.",
     "carcaca"),
    (0, "Cliente Fictício 05", models.StatusOcorrencia.aberta,
     "Segunda ocorrência da mesma motobomba: rolamento travado e eixo com dificuldade para girar.",
     "rolamento"),
]

FOTOS_POR_OCORRENCIA = 2


class Recusa(Exception):
    """O banco não está em condições de receber os dados de demonstração (nada foi gravado)."""


def _fonte(tamanho: int):
    try:
        return ImageFont.load_default(size=tamanho)
    except TypeError:  # Pillow antigo, sem tamanho na fonte padrão
        return ImageFont.load_default()


def _aviso(desenho: ImageDraw.ImageDraw, largura: int, altura: int) -> None:
    desenho.rectangle((0, altura - 44, largura, altura), fill=(160, 20, 20))
    desenho.text((16, altura - 38), "IMAGEM FICTÍCIA - DEMONSTRAÇÃO", fill="white", font=_fonte(26))


def imagem_etiqueta(codigo: str, op: str) -> Image.Image:
    """Desenho de uma etiqueta de motobomba (fictícia)."""
    im = Image.new("RGB", (800, 500), (205, 210, 215))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((40, 30, 760, 430), radius=18, fill=(240, 240, 235), outline=(60, 60, 60), width=4)
    linhas = ["MOTOBOMBA DE DEMONSTRAÇÃO", f"CÓDIGO  {codigo}", f"OP  {op}", "3~  60 Hz  IP55  (fictício)"]
    for i, linha in enumerate(linhas):
        d.text((80, 70 + i * 80), linha, fill=(30, 30, 30), font=_fonte(40 if i == 0 else 34))
    _aviso(d, *im.size)
    return im


def imagem_avaria(desenho: str, variante: int) -> Image.Image:
    """Desenho simples de uma avaria (bobina, rolamento ou carcaça); não é foto de verdade."""
    im = Image.new("RGB", (800, 600), (70 + 20 * variante, 75, 80))
    d = ImageDraw.Draw(im)
    if desenho == "bobina":
        for i in range(12):
            cor = (150 - i * 6, 70, 20) if i % 3 else (40, 30, 25)  # cobre com trechos "queimados"
            d.ellipse((150 + i * 8, 100 + i * 6, 650 - i * 8, 500 - i * 6), outline=cor, width=7)
    elif desenho == "rolamento":
        d.ellipse((200, 100, 600, 500), outline=(190, 190, 195), width=40)
        d.ellipse((300, 200, 500, 400), outline=(150, 150, 155), width=25)
        for i in range(8):
            x, y = [(400, 150), (535, 205), (590, 300), (535, 395), (400, 450), (265, 395), (210, 300), (265, 205)][i]
            d.ellipse((x - 22, y - 22, x + 22, y + 22), fill=(120, 80, 50) if i == variante else (210, 210, 215))
    else:
        d.rectangle((150, 150, 650, 450), fill=(90, 100, 110), outline=(30, 30, 30), width=6)
        d.line((300, 150, 380, 300, 340, 450), fill=(20, 20, 20), width=6)  # trinca
    d.text((24, 20), f"Foto {variante + 1} ({desenho})", fill="white", font=_fonte(30))
    _aviso(d, *im.size)
    return im


def ocorrencias_vazia(db) -> bool:
    return db.scalar(select(func.count()).select_from(models.Ocorrencia)) == 0


def _responsavel(db) -> models.Usuario:
    admin = db.scalar(
        select(models.Usuario)
        .where(models.Usuario.perfil == models.PerfilUsuario.admin, models.Usuario.ativo.is_(True))
        .order_by(models.Usuario.id)
    )
    if admin is None:
        raise Recusa("não há administrador ativo. Rode antes: python criar_admin.py")
    return admin


def _gravar(imagem: Image.Image, base_dir: Path, ocorrencia_id: int, gravados: list[Path]) -> str:
    pasta = base_dir / "uploads" / str(ocorrencia_id)
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"{uuid4().hex}.png"
    imagem.save(destino, "PNG")
    gravados.append(destino)
    return destino.relative_to(base_dir).as_posix()  # mesmo formato que a API grava


def semear(db, base_dir: Path = BACKEND_DIR, gravados: list[Path] | None = None) -> dict[str, int]:
    """Insere os dados fictícios na sessão (sem commit) e grava as imagens em base_dir/uploads.

    Levanta Recusa (sem gravar nada) se já houver ocorrências. Os arquivos gravados entram em
    `gravados`, para o chamador apagá-los se o commit falhar; se der erro aqui dentro, eles já são
    apagados e o erro é repassado (o chamador desfaz a sessão).
    """
    if not ocorrencias_vazia(db):
        raise Recusa("a tabela de ocorrências não está vazia. O seed_demo.py só roda num banco sem ocorrências.")
    responsavel = _responsavel(db)
    gravados = [] if gravados is None else gravados
    contagem = {"tipos_falha": 0, "motobombas": 0, "ocorrencias": 0, "evidencias": 0}
    try:
        if db.scalar(select(func.count()).select_from(models.TipoFalha)) == 0:
            for nome, categoria, descricao in TIPOS_FALHA:
                db.add(models.TipoFalha(nome=nome, categoria=categoria, descricao=descricao))
            contagem["tipos_falha"] = len(TIPOS_FALHA)

        motores = []
        for codigo, op, modelo in MOTOBOMBAS:
            motor = db.scalar(
                select(models.Motor).where(models.Motor.codigo_produto_famac == codigo, models.Motor.numero_op == op)
            )
            if motor is None:
                motor = models.Motor(codigo_produto_famac=codigo, numero_op=op, modelo=modelo, fabricante="Fictício")
                db.add(motor)
                contagem["motobombas"] += 1
            motores.append(motor)
        db.flush()

        for indice, cliente, status, relato, desenho in OCORRENCIAS:
            agora = agora_utc()
            ocorrencia = models.Ocorrencia(
                motor_id=motores[indice].id,
                tecnico_id=responsavel.id,
                cliente_nome=cliente,
                numero_rat=None,  # sem RAT: um número inventado poderia coincidir com uma RAT real
                status=status,
                relato_tecnico=relato,
                data_abertura=agora,
                atualizada_em=agora,
            )
            db.add(ocorrencia)
            db.flush()
            codigo, op, _ = MOTOBOMBAS[indice]
            imagens = [(models.TipoEvidencia.etiqueta_motor, imagem_etiqueta(codigo, op))]
            imagens += [(models.TipoEvidencia.foto, imagem_avaria(desenho, i)) for i in range(FOTOS_POR_OCORRENCIA)]
            for tipo, imagem in imagens:
                caminho = _gravar(imagem, base_dir, ocorrencia.id, gravados)
                db.add(models.Evidencia(ocorrencia_id=ocorrencia.id, tipo=tipo, caminho_arquivo=caminho))
                contagem["evidencias"] += 1
            contagem["ocorrencias"] += 1
        db.flush()
    except BaseException:
        apagar_imagens(gravados)
        raise
    return contagem


def apagar_imagens(caminhos: list[Path]) -> None:
    for caminho in caminhos:
        caminho.unlink(missing_ok=True)


def _banco_sem_senha() -> str:
    url = make_url(settings.database_url)
    return f"{url.database} em {url.host or 'localhost'}:{url.port or 5432}"


def main() -> None:
    from database import SessionLocal

    with SessionLocal() as db:
        if not ocorrencias_vazia(db):
            sys.exit("Recusado: a tabela de ocorrências não está vazia. O seed_demo.py só roda num banco sem ocorrências.")
        print(f"Vai inserir dados FICTÍCIOS de demonstração no banco {_banco_sem_senha()}:")
        print(f"  {len(MOTOBOMBAS)} motobombas, {len(OCORRENCIAS)} ocorrências e "
              f"{len(OCORRENCIAS) * (1 + FOTOS_POR_OCORRENCIA)} imagens geradas em backend/uploads/.")
        if input(f"Digite {CONFIRMACAO} para confirmar: ").strip() != CONFIRMACAO:
            sys.exit("Cancelado. Nada foi gravado.")
        gravados: list[Path] = []
        try:
            contagem = semear(db, gravados=gravados)
            db.commit()
        except Recusa as motivo:
            db.rollback()
            sys.exit(f"Recusado: {motivo}")
        except BaseException:
            db.rollback()
            apagar_imagens(gravados)
            raise
    print("Pronto: " + ", ".join(f"{n} {k}" for k, n in contagem.items()) + ".")


if __name__ == "__main__":
    main()
