"""Limpeza dos dados de teste do banco local (ocorrências e tudo o que pertence a elas).

Uso (dentro de backend/, com o venv ativado):

    python limpar_dados_teste.py                      # simulação: lista tudo, NÃO apaga nada
    python limpar_dados_teste.py --ids 4,5,6          # simulação só dessas ocorrências
    python limpar_dados_teste.py --confirmar 4,5,6 --backup-feito
    python limpar_dados_teste.py --confirmar 4,5,6 --backup-feito --incluir-motores

Por padrão o script só lê o banco. Para apagar é preciso informar os ids em --confirmar, ter feito
backup (--backup-feito; o comando pg_dump pronto é exibido pelo script) e digitar SIM.

O que é apagado com --confirmar, para cada ocorrência informada, numa transação só:
casos_historicos dos laudos dela, laudos, pre_diagnosticos, evidencias, logs_auditoria ligados a
ela e a própria ocorrência. Depois do commit: a pasta uploads/<id>/, o PDF do laudo e os arquivos
de evidência fora dessa pasta que nenhuma outra evidência usa.
Com --incluir-motores, também o motor cujas ocorrências foram TODAS informadas (fica sem nenhuma).

Nunca apaga usuários, tipos_falha, nem nada de ocorrências que não foram informadas. A saída não
mostra nome de cliente nem relato: só ids, código da motobomba, OP, datas e contagens.
"""

import argparse
import shutil
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

import models
from config import settings
from database import SessionLocal

BASE_DIR = Path(__file__).resolve().parent
UPLOADS_DIR = BASE_DIR / "uploads"
PASTA_BACKUP = Path(r"D:\diagnostico-motores-dados\backups")


# ---------------------------------------------------------------- identificação de dados de teste


def motivo_motor_teste(m: models.Motor) -> str | None:
    """Indício de que o motor é de teste (None = nenhum indício)."""
    codigo, op = m.codigo_produto_famac or "", m.numero_op or ""
    if codigo.startswith("9999") or op.startswith("999"):
        return "código/OP de teste (9999.*)"
    if not codigo and not op:
        return "motor antigo sem código e OP (fase de desenvolvimento)"
    return None


# ---------------------------------------------------------------- levantamento (só leitura)


@dataclass
class Item:
    ocorrencia: models.Ocorrencia
    motivo: str | None
    laudos: list[models.Laudo] = field(default_factory=list)
    casos: int = 0
    pre_diagnosticos: int = 0
    evidencias: list[models.Evidencia] = field(default_factory=list)
    logs: int = 0
    arquivos: list[Path] = field(default_factory=list)


def _dentro_de_uploads(caminho: Path) -> bool:
    raiz = UPLOADS_DIR.resolve()
    alvo = caminho.resolve()
    return alvo.is_relative_to(raiz) and alvo != raiz


def _arquivo_de(caminho_relativo: str | None) -> Path | None:
    if not caminho_relativo:
        return None
    alvo = (BASE_DIR / caminho_relativo).resolve()
    return alvo if _dentro_de_uploads(alvo) else None


def levantar(db: Session, ids: list[int] | None) -> tuple[list[Item], list[models.Motor]]:
    """Ocorrências (todas, ou só `ids`) com tudo o que pertence a cada uma."""
    consulta = select(models.Ocorrencia).order_by(models.Ocorrencia.id)
    if ids is not None:
        consulta = consulta.where(models.Ocorrencia.id.in_(ids))
    ocorrencias = db.scalars(consulta).all()
    escolhidos = {o.id for o in ocorrencias}

    itens = []
    for o in ocorrencias:
        item = Item(ocorrencia=o, motivo=motivo_motor_teste(o.motor))
        item.laudos = db.scalars(select(models.Laudo).where(models.Laudo.ocorrencia_id == o.id)).all()
        if item.laudos:
            item.casos = db.scalar(
                select(func.count())
                .select_from(models.CasoHistorico)
                .where(models.CasoHistorico.laudo_id.in_([la.id for la in item.laudos]))
            )
        item.pre_diagnosticos = db.scalar(
            select(func.count()).select_from(models.PreDiagnostico).where(models.PreDiagnostico.ocorrencia_id == o.id)
        )
        item.evidencias = db.scalars(
            select(models.Evidencia).where(models.Evidencia.ocorrencia_id == o.id).order_by(models.Evidencia.id)
        ).all()
        item.logs = db.scalar(
            select(func.count()).select_from(models.LogAuditoria).where(models.LogAuditoria.ocorrencia_id == o.id)
        )

        # Arquivos: a pasta da ocorrência, os PDFs dos laudos e evidências gravadas fora da pasta
        # (como as de exemplo do seed), estas só se nenhuma evidência de outra ocorrência as usa.
        pasta = UPLOADS_DIR / str(o.id)
        if pasta.is_dir():
            item.arquivos += sorted(p for p in pasta.rglob("*") if p.is_file())
        for la in item.laudos:
            if (pdf := _arquivo_de(la.arquivo_pdf)) is not None and pdf.is_file():
                item.arquivos.append(pdf)
        for ev in item.evidencias:
            arquivo = _arquivo_de(ev.caminho_arquivo)
            if arquivo is None or not arquivo.is_file() or arquivo.is_relative_to(pasta.resolve()):
                continue
            outros = db.scalar(
                select(func.count())
                .select_from(models.Evidencia)
                .where(
                    models.Evidencia.caminho_arquivo == ev.caminho_arquivo,
                    models.Evidencia.ocorrencia_id.not_in(escolhidos),
                )
            )
            if not outros:
                item.arquivos.append(arquivo)
        itens.append(item)

    # Motores que ficariam sem nenhuma ocorrência.
    motores_ids = {i.ocorrencia.motor_id for i in itens}
    orfaos = []
    for motor_id in sorted(motores_ids):
        restantes = db.scalar(
            select(func.count())
            .select_from(models.Ocorrencia)
            .where(models.Ocorrencia.motor_id == motor_id, models.Ocorrencia.id.not_in(escolhidos))
        )
        if restantes == 0:
            orfaos.append(db.get(models.Motor, motor_id))
    return itens, orfaos


# ---------------------------------------------------------------- saída


def _data(valor: datetime | None) -> str:
    return valor.strftime("%d/%m/%Y") if valor else "—"


def _motor(m: models.Motor) -> str:
    return f"motor {m.id} ({m.codigo_produto_famac or 'sem código'} / OP {m.numero_op or '—'})"


def _relativo(p: Path) -> str:
    return p.resolve().relative_to(BASE_DIR).as_posix()


def imprimir(
    itens: list[Item],
    orfaos: list[models.Motor],
    db: Session,
    simulacao_geral: bool,
    itens_contagem: list[Item] | None = None,
) -> None:
    """Lista `itens`; as contagens usam `itens_contagem` (padrão: os mesmos itens)."""
    contar = itens if itens_contagem is None else itens_contagem
    if simulacao_geral:
        print("\n== Motores ==")
        for m in db.scalars(select(models.Motor).order_by(models.Motor.id)):
            n = db.scalar(select(func.count()).select_from(models.Ocorrencia).where(models.Ocorrencia.motor_id == m.id))
            motivo = motivo_motor_teste(m)
            print(f"  {_motor(m)}: {n} ocorrência(s) | {('TESTE: ' + motivo) if motivo else 'sem indício de teste'}")

    print("\n== Ocorrências ==")
    if not itens:
        print("  (nenhuma)")
    for i in itens:
        o = i.ocorrencia
        laudos = ", ".join(la.numero_laudo for la in i.laudos) or "sem laudo"
        marca = f"TESTE: {i.motivo}" if i.motivo else "sem indício de teste (confira)"
        print(
            f"  OC-{o.id:04d} | {_motor(o.motor)} | status {o.status.value} | aberta em {_data(o.data_abertura)}"
            f" | RAT {o.numero_rat or '—'} | {laudos} | {marca}"
        )
        print(
            f"      evidências {len(i.evidencias)} | pré-diagnósticos {i.pre_diagnosticos} | laudos {len(i.laudos)}"
            f" | casos_historicos {i.casos} | logs_auditoria {i.logs} | arquivos {len(i.arquivos)}"
        )
        for p in i.arquivos:
            print(f"      arquivo: {_relativo(p)}")

    if itens_contagem is None:
        print("\n== Contagens por tabela (o que seria removido das ocorrências acima) ==")
    else:
        ids = ", ".join(str(i.ocorrencia.id) for i in contar) or "nenhuma"
        print(f"\n== Contagens por tabela: só as marcadas como TESTE (ids {ids}) ==")
    contagens = {
        "ocorrencias": len(contar),
        "evidencias": sum(len(i.evidencias) for i in contar),
        "pre_diagnosticos": sum(i.pre_diagnosticos for i in contar),
        "laudos": sum(len(i.laudos) for i in contar),
        "casos_historicos": sum(i.casos for i in contar),
        "logs_auditoria": sum(i.logs for i in contar),
        "arquivos no disco": sum(len(i.arquivos) for i in contar),
    }
    for tabela, n in contagens.items():
        print(f"  {tabela:<18} {n}")
    if orfaos:
        print("  motores que ficariam sem ocorrência (só removidos com --incluir-motores):")
        for m in orfaos:
            print(f"    {_motor(m)}")
    print("  usuarios           0 (nunca)")
    print("  tipos_falha        0 (nunca)")


def comando_backup() -> str:
    url = make_url(settings.database_url)
    carimbo = datetime.now().strftime("%Y%m%d-%H%M")
    destino = PASTA_BACKUP / f"{url.database}-{carimbo}.dump"
    return (
        f'pg_dump -h {url.host or "localhost"} -p {url.port or 5432} -U {url.username} '
        f'-F c -f "{destino}" {url.database}'
    )


def imprimir_backup() -> None:
    print("\n== Backup (obrigatório antes de apagar) ==")
    print(f"  1. Crie a pasta, se não existir: {PASTA_BACKUP}")
    print("  2. Rode (a senha do banco é pedida pelo pg_dump; não a coloque no comando):")
    print(f"     {comando_backup()}")
    print(f"  3. Copie também a pasta de arquivos: {UPLOADS_DIR}")
    print("  Para restaurar: pg_restore -h <host> -U <usuario> -d <banco> --clean <arquivo .dump>")


# ---------------------------------------------------------------- apagamento


def apagar(db: Session, itens: list[Item], orfaos: list[models.Motor], incluir_motores: bool) -> list[Path]:
    """Apaga na ordem das chaves estrangeiras, numa transação só. Devolve os arquivos a remover."""
    ids = [i.ocorrencia.id for i in itens]
    laudos_ids = [la.id for i in itens for la in i.laudos]
    arquivos = [p for i in itens for p in i.arquivos]
    pastas = [UPLOADS_DIR / str(i) for i in ids]
    try:
        if laudos_ids:
            db.execute(delete(models.CasoHistorico).where(models.CasoHistorico.laudo_id.in_(laudos_ids)))
            db.execute(delete(models.Laudo).where(models.Laudo.id.in_(laudos_ids)))
        db.execute(delete(models.PreDiagnostico).where(models.PreDiagnostico.ocorrencia_id.in_(ids)))
        db.execute(delete(models.Evidencia).where(models.Evidencia.ocorrencia_id.in_(ids)))
        db.execute(delete(models.LogAuditoria).where(models.LogAuditoria.ocorrencia_id.in_(ids)))
        db.execute(delete(models.Ocorrencia).where(models.Ocorrencia.id.in_(ids)))
        if incluir_motores and orfaos:
            db.execute(delete(models.Motor).where(models.Motor.id.in_([m.id for m in orfaos])))
        db.commit()
    except BaseException:
        db.rollback()
        raise
    return arquivos + [p for p in pastas if p.is_dir()]


def remover_arquivos(caminhos: list[Path]) -> None:
    for p in caminhos:
        if not _dentro_de_uploads(p):
            print(f"  RECUSADO (fora de uploads/): {p}")
            continue
        try:
            if p.is_dir():
                shutil.rmtree(p)
            elif p.exists():
                p.unlink()
            else:
                continue
            print(f"  removido: {_relativo(p)}")
        except OSError as erro:
            print(f"  FALHA ao remover {_relativo(p)}: {erro}")


# ---------------------------------------------------------------- linha de comando


def _ids(texto: str) -> list[int]:
    try:
        ids = sorted({int(x) for x in texto.split(",") if x.strip()})
    except ValueError:
        raise argparse.ArgumentTypeError("use ids numéricos separados por vírgula, ex.: 4,5,6")
    if not ids:
        raise argparse.ArgumentTypeError("informe ao menos um id")
    return ids


def main() -> None:
    # Acentos legíveis também quando a saída vai para um pipe ou terminal que não é UTF-8.
    for fluxo in (sys.stdout, sys.stderr):
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Lista (padrão) ou apaga ocorrências de teste.")
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument("--ids", type=_ids, help="simulação só destas ocorrências (ex.: 4,5,6)")
    grupo.add_argument("--confirmar", type=_ids, metavar="IDS", help="APAGA estas ocorrências (ex.: 4,5,6)")
    parser.add_argument("--backup-feito", action="store_true", help="confirma que o backup foi feito")
    parser.add_argument(
        "--incluir-motores", action="store_true", help="apaga também motores que ficarem sem nenhuma ocorrência"
    )
    args = parser.parse_args()

    with SessionLocal() as db:
        if args.confirmar is None:
            print("SIMULAÇÃO: nada será apagado.")
            itens, orfaos = levantar(db, args.ids)
            if args.ids:
                faltando = sorted(set(args.ids) - {i.ocorrencia.id for i in itens})
                if faltando:
                    print(f"Ocorrências inexistentes ignoradas: {faltando}")
            if args.ids is None:
                # Lista tudo; as contagens e os motores órfãos consideram só as marcadas como teste.
                candidatos = [i.ocorrencia.id for i in itens if i.motivo]
                itens_teste, orfaos = levantar(db, candidatos) if candidatos else ([], [])
                imprimir(itens, orfaos, db, simulacao_geral=True, itens_contagem=itens_teste)
                if candidatos:
                    print(f"\nSugestão (confira antes): --confirmar {','.join(map(str, candidatos))}")
            else:
                imprimir(itens, orfaos, db, simulacao_geral=False)
            imprimir_backup()
            print("\nPara apagar: python limpar_dados_teste.py --confirmar <ids> --backup-feito")
            return

        if not args.backup_feito:
            imprimir_backup()
            sys.exit("\nRecusado: faça o backup e rode de novo com --backup-feito. Nada foi apagado.")

        itens, orfaos = levantar(db, args.confirmar)
        faltando = sorted(set(args.confirmar) - {i.ocorrencia.id for i in itens})
        if faltando:
            sys.exit(f"Recusado: ocorrências inexistentes {faltando}. Nada foi apagado.")

        print("SERÁ APAGADO:")
        imprimir(itens, orfaos, db, simulacao_geral=False)
        if args.incluir_motores and orfaos:
            print("  --incluir-motores: os motores listados acima também serão apagados.")
        resposta = input("\nDigite SIM para apagar (qualquer outra coisa cancela): ").strip()
        if resposta != "SIM":
            sys.exit("Cancelado. Nada foi apagado.")

        caminhos = apagar(db, itens, orfaos, args.incluir_motores)
        print("\nBanco: removido (transação concluída). Arquivos:")
        remover_arquivos(caminhos)
        print("Concluído.")


if __name__ == "__main__":
    main()
