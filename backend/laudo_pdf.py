import io
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

from PIL import Image as PilImage
from PIL import ImageOps
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    HRFlowable,
    Image,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

logger = logging.getLogger(__name__)

COR_DESTAQUE = "#006557"
COR_TEXTO = "#1A1A1A"
COR_SECUNDARIA = "#5F6B68"
COR_LINHA = "#C9CFCD"
COR_FUNDO = "#F1F4F3"

MARGEM = 15 * mm
MAX_FOTOS = 3
LOGO = Path(__file__).resolve().parent / "assets" / "logo_famac.png"
LARGURA_LOGO = 46 * mm
COLUNAS_FOTOS = 3
LADO_MAIOR_FOTO_PX = 600
FUSO_EXIBICAO = ZoneInfo("America/Sao_Paulo")

ROTULO_DESFECHO = {
    "devolucao": "Devolução",
    "reembolso": "Reembolso",
    "conserto_interno": "Conserto Interno",
    "encaminhado_fabricante": "Encaminhado ao Fabricante",
    "cortesia": "Cortesia",
    "outro": "Outro",
}



def juntar_tipos(nomes: list[str]) -> str:
    return " + ".join(nomes)


@dataclass
class DadosLaudoPdf:
    numero_laudo: str
    data_emissao: datetime
    ocorrencia_id: int
    data_abertura: datetime
    data_conclusao: datetime | None
    analista: str
    tipos_falha: list[str]
    desfecho: str
    conclusao: str | None
    codigo_motobomba: str | None = None
    numero_op: str | None = None
    numero_rat: str | None = None
    foto_etiqueta: Path | None = None
    fotos: list[Path] = field(default_factory=list)


def _data(valor: datetime | None) -> str:
    if valor is None:
        return "—"
    if valor.tzinfo is None:
        valor = valor.replace(tzinfo=timezone.utc)
    return valor.astimezone(FUSO_EXIBICAO).strftime("%d/%m/%Y")


def _texto(valor: str | None) -> str:
    return escape(valor or "").replace("\n", "<br/>")


def _imagem(caminho: Path, largura_max: float, altura_max: float) -> Image | None:
    try:
        with PilImage.open(caminho) as original:
            foto = ImageOps.exif_transpose(original).convert("RGB")
    except Exception as erro:
        logger.warning("Foto fora do PDF do laudo (%s): %s", Path(caminho).name, type(erro).__name__)
        return None
    foto.thumbnail((LADO_MAIOR_FOTO_PX, LADO_MAIOR_FOTO_PX))
    buffer = io.BytesIO()
    foto.save(buffer, format="JPEG", quality=85)
    buffer.seek(0)
    escala = min(largura_max / foto.width, altura_max / foto.height)
    return Image(buffer, width=foto.width * escala, height=foto.height * escala)


def _estilos(compacto: bool = False) -> dict[str, ParagraphStyle]:
    base = ParagraphStyle("base", fontName="Helvetica", fontSize=9.5, leading=13, textColor=COR_TEXTO)
    return {
        "base": base,
        "titulo_doc": ParagraphStyle(
            "titulo_doc",
            parent=base,
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=16,
            alignment=TA_RIGHT,
            textColor=COR_DESTAQUE,
        ),
        "numero_doc": ParagraphStyle(
            "numero_doc", parent=base, fontName="Helvetica-Bold", fontSize=10, leading=13, alignment=TA_RIGHT
        ),
        "dir": ParagraphStyle(
            "dir", parent=base, fontSize=8.5, leading=11, alignment=TA_RIGHT, textColor=COR_SECUNDARIA
        ),
        "emissao": ParagraphStyle(
            "emissao", parent=base, fontSize=7.5, leading=10, textColor=COR_SECUNDARIA, alignment=TA_CENTER
        ),
        "secao": ParagraphStyle(
            "secao",
            parent=base,
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=12,
            textColor=COR_DESTAQUE,
            spaceBefore=10,
            spaceAfter=5,
            keepWithNext=True,
        ),
        "rotulo": ParagraphStyle("rotulo", parent=base, fontSize=7.5, leading=9.5, textColor=COR_SECUNDARIA),
        "parecer": ParagraphStyle(
            "parecer", parent=base, fontName="Helvetica-Bold", fontSize=11, leading=14, textColor=COR_DESTAQUE
        ),
        "rotulo_ficha": ParagraphStyle("rotulo_ficha", parent=base, fontSize=8, leading=10, textColor=COR_SECUNDARIA),
        "valor_ficha": ParagraphStyle("valor_ficha", parent=base, fontName="Helvetica-Bold", fontSize=9.5, leading=12),
        "legenda": ParagraphStyle(
            "legenda", parent=base, fontSize=7.5, leading=9, textColor=COR_SECUNDARIA, alignment=TA_CENTER
        ),
        "corpo": ParagraphStyle(
            "corpo",
            parent=base,
            fontSize=8.8 if compacto else 9.5,
            leading=12 if compacto else 13.5,
            alignment=TA_JUSTIFY,
        ),
    }


def _secao(titulo: str, e: dict) -> Paragraph:
    return Paragraph(escape(titulo.upper()), e["secao"])


def _grade_fotos(fotos: list[Path], largura: float, e: dict, altura: float = 42 * mm) -> Table | None:
    espaco = 4 * mm
    lado = (largura - espaco * (COLUNAS_FOTOS - 1)) / COLUNAS_FOTOS
    folga = 2 * mm
    imagens = [
        img for f in fotos[:MAX_FOTOS] if (img := _imagem(f, lado - 2 * folga, altura - 2 * folga)) is not None
    ]
    if not imagens:
        return None
    celulas = [(img, Paragraph(f"Foto {n}", e["legenda"])) for n, img in enumerate(imagens, 1)]
    grupos = [celulas[i : i + COLUNAS_FOTOS] for i in range(0, len(celulas), COLUNAS_FOTOS)]

    larguras = []
    for i in range(COLUNAS_FOTOS):
        larguras += [lado] + ([espaco] if i < COLUNAS_FOTOS - 1 else [])
    estilo = [
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]
    linhas, alturas = [], []

    def intercalar(itens: list) -> list:
        itens = itens + [""] * (COLUNAS_FOTOS - len(itens))
        return sum(([c, ""] for c in itens), [])[:-1]

    for n, grupo in enumerate(grupos):
        r = len(linhas)
        linhas += [intercalar([c[0] for c in grupo]), intercalar([c[1] for c in grupo])]
        alturas += [altura, 5 * mm]
        for col in range(len(grupo)):
            estilo += [
                ("BOX", (2 * col, r), (2 * col, r), 0.6, colors.HexColor(COR_LINHA)),
                ("BACKGROUND", (2 * col, r), (2 * col, r), colors.HexColor(COR_FUNDO)),
            ]
        if n < len(grupos) - 1:
            linhas.append([""] * len(larguras))
            alturas.append(3 * mm)
    tabela = Table(linhas, colWidths=larguras, rowHeights=alturas, hAlign="LEFT")
    tabela.setStyle(TableStyle(estilo))
    return tabela


def _ficha(pares: list[tuple[str, str]], largura: float, e: dict, colunas: int = 2) -> Table:
    larg_rotulo = 33 * mm
    larg_valor = largura / colunas - larg_rotulo
    celulas = [[Paragraph(escape(r), e["rotulo_ficha"]), Paragraph(escape(v), e["valor_ficha"])] for r, v in pares]
    linhas, extras = [], []
    for i in range(0, len(celulas), colunas):
        grupo = celulas[i : i + colunas]
        r = len(linhas)
        extras += [("BACKGROUND", (2 * c, r), (2 * c, r), colors.HexColor(COR_FUNDO)) for c in range(len(grupo))]
        faltam = colunas - len(grupo)
        if faltam:
            extras.append(("SPAN", (2 * len(grupo) - 1, r), (-1, r)))
            grupo += [["", ""]] * faltam
        linhas.append(sum(grupo, []))
    tabela = Table(linhas, colWidths=[larg_rotulo, larg_valor] * colunas)
    estilo = extras + [
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor(COR_LINHA)),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
    ]
    tabela.setStyle(TableStyle(estilo))
    return tabela


class _CanvasNumerado(rl_canvas.Canvas):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._paginas = []

    def showPage(self):
        self._paginas.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._paginas)
        for estado in self._paginas:
            self.__dict__.update(estado)
            self._decorar(total)
            super().showPage()
        super().save()

    def _decorar(self, total: int) -> None:
        largura, altura = A4
        self.saveState()
        self.setFillColor(colors.HexColor(COR_DESTAQUE))
        self.rect(0, altura - 4 * mm, largura, 4 * mm, stroke=0, fill=1)
        self.setStrokeColor(colors.HexColor(COR_LINHA))
        self.setLineWidth(0.5)
        self.line(MARGEM, 11 * mm, largura - MARGEM, 11 * mm)
        self.setFont("Helvetica", 7.5)
        self.setFillColor(colors.HexColor(COR_SECUNDARIA))
        self.drawString(MARGEM, 7 * mm, "FAMAC Indústria de Máquinas")
        self.drawRightString(largura - MARGEM, 7 * mm, f"Página {self._pageNumber}/{total}")
        self.restoreState()


def _logo() -> Image | Paragraph:
    try:
        with PilImage.open(LOGO) as arquivo:
            proporcao = arquivo.height / arquivo.width
        return Image(str(LOGO), width=LARGURA_LOGO, height=LARGURA_LOGO * proporcao, mask="auto")
    except OSError:
        estilo = ParagraphStyle("logo_texto", fontName="Helvetica-Bold", fontSize=20, leading=22,
                                textColor=COR_DESTAQUE)
        return Paragraph("FAMAC", estilo)


def gerar_pdf_laudo(d: DadosLaudoPdf) -> bytes:
    conteudo, paginas = _montar_pdf(d, compacto=False)
    if paginas > 1:
        conteudo, _ = _montar_pdf(d, compacto=True)
    return conteudo


def _montar_pdf(d: DadosLaudoPdf, compacto: bool) -> tuple[bytes, int]:
    e = _estilos(compacto)
    buffer = io.BytesIO()
    doc = BaseDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=MARGEM,
        rightMargin=MARGEM,
        topMargin=MARGEM + 2 * mm,
        bottomMargin=MARGEM + 2 * mm,
        title=f"Laudo técnico de garantia {d.numero_laudo}",
        author="FAMAC",
    )
    frame = Frame(
        doc.leftMargin, doc.bottomMargin, doc.width, doc.height,
        leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0,
    )
    doc.addPageTemplates([PageTemplate(id="laudo", frames=[frame])])
    largura = doc.width
    historia = []

    cabecalho = Table(
        [
            [
                _logo(),
                [
                    Paragraph("LAUDO TÉCNICO DE GARANTIA", e["titulo_doc"]),
                    Spacer(1, 1 * mm),
                    Paragraph(f"Nº {escape(d.numero_laudo)}", e["numero_doc"]),
                    Paragraph(f"Emitido em {_data(d.data_emissao)}", e["dir"]),
                ],
            ]
        ],
        colWidths=[largura * 0.45, largura * 0.55],
    )
    cabecalho.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (0, 0), "LEFT"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    historia += [
        cabecalho,
        Spacer(1, 4 * mm),
        HRFlowable(width="100%", thickness=1.4, color=colors.HexColor(COR_DESTAQUE), spaceAfter=1),
    ]

    pares = [("Nº da ocorrência", f"OC-{d.ocorrencia_id:04d}")]
    if d.numero_rat:
        pares.append(("Nº da RAT", d.numero_rat))
    pares += [
        ("Data de abertura", _data(d.data_abertura)),
        ("Data de conclusão", _data(d.data_conclusao)),
        ("Analista responsável", d.analista),
    ]
    historia.append(_secao("Produto analisado", e))
    largura_etiqueta = 52 * mm
    altura_etiqueta = 30 * mm if compacto else 38 * mm
    etiqueta = (
        _imagem(d.foto_etiqueta, largura_etiqueta - 4 * mm, altura_etiqueta - 4 * mm) if d.foto_etiqueta else None
    )
    largura_ficha = largura - (largura_etiqueta + 5 * mm if etiqueta else 0)
    ficha_produto = _ficha(
        [("Código da motobomba", d.codigo_motobomba or "—"), ("Nº da OP", d.numero_op or "—")],
        largura_ficha,
        e,
    )
    if etiqueta:
        quadro_etiqueta = Table(
            [[etiqueta], [Paragraph("Etiqueta do produto", e["legenda"])]],
            colWidths=[largura_etiqueta],
            rowHeights=[altura_etiqueta, 5 * mm],
        )
        quadro_etiqueta.setStyle(
            TableStyle(
                [
                    ("BOX", (0, 0), (0, 0), 0.6, colors.HexColor(COR_LINHA)),
                    ("BACKGROUND", (0, 0), (0, 0), colors.HexColor(COR_FUNDO)),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ]
            )
        )
        coluna_esquerda = [ficha_produto, _secao("Dados da ocorrência", e), _ficha(pares, largura_ficha, e)]
        produto = Table(
            [[coluna_esquerda, "", quadro_etiqueta]],
            colWidths=[largura_ficha, 5 * mm, largura_etiqueta],
        )
        produto.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ]
            )
        )
        historia.append(produto)
    else:
        historia += [ficha_produto, _secao("Dados da ocorrência", e), _ficha(pares, largura, e)]

    historia.append(_secao("Diagnóstico", e))
    rotulo_tipo = "Tipos de falha" if len(d.tipos_falha) > 1 else "Tipo de falha"
    historia.append(_ficha([(rotulo_tipo, juntar_tipos(d.tipos_falha))], largura, e, colunas=1))
    fotos = _grade_fotos(d.fotos, largura, e, altura=32 * mm if compacto else 42 * mm)
    if fotos is not None:
        historia += [Spacer(1, 3 * mm), Paragraph("Fotos da avaria", e["rotulo"]), Spacer(1, 1.5 * mm), fotos]

    historia.append(_secao("Parecer de garantia", e))
    linhas = [[Paragraph("GARANTIA IMPROCEDENTE", e["parecer"])]]
    if d.desfecho and d.desfecho != "outro":
        linhas.append(
            [Paragraph(f"<b>Desfecho:</b> {escape(ROTULO_DESFECHO.get(d.desfecho, d.desfecho))}", e["base"])]
        )
    paragrafos = [p.strip() for p in (d.conclusao or "").split("\n") if p.strip()]
    linhas += [[Paragraph(_texto(p), e["corpo"])] for p in paragrafos]
    parecer = Table(linhas, colWidths=[largura], splitByRow=1)
    parecer.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor(COR_DESTAQUE)),
                ("LINEBEFORE", (0, 0), (0, -1), 3, colors.HexColor(COR_DESTAQUE)),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, 0), 9),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 5),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 9),
            ]
        )
    )
    historia.append(parecer)

    historia += [
        Spacer(1, 5 * mm),
        Paragraph(
            f"Laudo emitido eletronicamente em {_data(d.data_emissao)} pelo sistema de diagnóstico da FAMAC. "
            f"Analista responsável: {escape(d.analista)}.",
            e["emissao"],
        ),
    ]

    doc.build(historia, canvasmaker=_CanvasNumerado)
    return buffer.getvalue(), doc.page
