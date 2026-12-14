"""Renderiza um currículo adaptado em PDF limpo, legível e 100% compatível com ATS."""
from __future__ import annotations

import re
import unicodedata
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import HRFlowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.integrations.ai.tailor import TailoredResume

INK = colors.HexColor("#0F172A")
ACCENT = colors.HexColor("#3730A3")
MUTED = colors.HexColor("#475569")
BODY = colors.HexColor("#1E293B")
RULE = colors.HexColor("#CBD5E1")

FONT_CANDIDATES = (
    (
        "ResumeFont",
        Path(r"C:\Windows\Fonts\calibri.ttf"),
        Path(r"C:\Windows\Fonts\calibrib.ttf"),
        Path(r"C:\Windows\Fonts\calibrii.ttf"),
    ),
    (
        "ResumeFont",
        Path(r"C:\Windows\Fonts\arial.ttf"),
        Path(r"C:\Windows\Fonts\arialbd.ttf"),
        Path(r"C:\Windows\Fonts\ariali.ttf"),
    ),
)

_FONTS_REGISTERED: tuple[str, str, str] | None = None


def _resolve_fonts() -> tuple[str, str, str]:
    """Registra fonte TrueType UTF-8 do sistema quando disponível; senão usa Helvetica."""
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED is not None:
        return _FONTS_REGISTERED

    for family, regular, bold, italic in FONT_CANDIDATES:
        if regular.is_file() and bold.is_file():
            reg_name = f"{family}-Regular"
            bold_name = f"{family}-Bold"
            ital_name = f"{family}-Italic" if italic.is_file() else reg_name
            pdfmetrics.registerFont(TTFont(reg_name, str(regular)))
            pdfmetrics.registerFont(TTFont(bold_name, str(bold)))
            if italic.is_file():
                pdfmetrics.registerFont(TTFont(ital_name, str(italic)))
            _FONTS_REGISTERED = (reg_name, bold_name, ital_name)
            return _FONTS_REGISTERED

    _FONTS_REGISTERED = ("Helvetica", "Helvetica-Bold", "Helvetica-Oblique")
    return _FONTS_REGISTERED


def _styles() -> dict[str, ParagraphStyle]:
    regular, bold, italic = _resolve_fonts()
    return {
        "name": ParagraphStyle("name", fontName=bold, fontSize=18, leading=21, textColor=INK, spaceAfter=2),
        "headline": ParagraphStyle(
            "headline", fontName=bold, fontSize=10.5, leading=13, textColor=ACCENT, spaceAfter=4
        ),
        "contact": ParagraphStyle("contact", fontName=regular, fontSize=9, leading=12, textColor=MUTED, spaceAfter=6),
        "section": ParagraphStyle(
            "section",
            fontName=bold,
            fontSize=10,
            leading=13,
            textColor=ACCENT,
            spaceBefore=10,
            spaceAfter=3,
        ),
        "body": ParagraphStyle("body", fontName=regular, fontSize=9.8, leading=13.5, textColor=BODY, spaceAfter=3),
        "role": ParagraphStyle("role", fontName=bold, fontSize=10, leading=13, textColor=INK),
        "period": ParagraphStyle(
            "period", fontName=regular, fontSize=9, leading=13, textColor=MUTED, alignment=TA_RIGHT
        ),
        "meta": ParagraphStyle("meta", fontName=italic, fontSize=9, leading=12, textColor=MUTED, spaceAfter=2),
        "bullet": ParagraphStyle(
            "bullet",
            fontName=regular,
            fontSize=9.5,
            leading=13,
            textColor=BODY,
            leftIndent=11,
            firstLineIndent=-8,
            spaceAfter=2,
        ),
    }


def _clean(text: str) -> str:
    return escape(" ".join(text.split()))


def _section_heading(title: str, styles: dict[str, ParagraphStyle]) -> list:
    return [
        Paragraph(_clean(title.upper()), styles["section"]),
        HRFlowable(width="100%", thickness=0.75, color=RULE, spaceBefore=0, spaceAfter=5),
    ]


def _header_row(left_html: str, right_text: str, styles: dict[str, ParagraphStyle], width: float) -> Table:
    table = Table(
        [[Paragraph(left_html, styles["role"]), Paragraph(_clean(right_text), styles["period"])]],
        colWidths=[width * 0.72, width * 0.28],
    )
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
            ]
        )
    )
    return table


def render_resume_pdf(resume: TailoredResume) -> bytes:
    """Gera os bytes de um PDF A4 limpo e selecionável para envio em ATS."""
    buffer = BytesIO()
    margin_x = 18 * mm
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=margin_x,
        rightMargin=margin_x,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=f"Currículo - {resume.full_name}",
        author=resume.full_name,
    )
    content_width = A4[0] - 2 * margin_x
    styles = _styles()
    story: list = []

    story.append(Paragraph(_clean(resume.full_name), styles["name"]))
    if resume.headline.strip():
        story.append(Paragraph(_clean(resume.headline), styles["headline"]))
    contacts = [item.strip() for item in resume.contact_items if item.strip()]
    if contacts:
        story.append(Paragraph(_clean("  |  ".join(contacts)), styles["contact"]))
    story.append(HRFlowable(width="100%", thickness=1.5, color=ACCENT, spaceBefore=2, spaceAfter=6))

    if resume.summary.strip():
        story.extend(_section_heading("Resumo Profissional", styles))
        story.append(Paragraph(_clean(resume.summary), styles["body"]))

    skills = [s.strip() for s in resume.skills if s.strip()]
    if skills:
        story.extend(_section_heading("Habilidades Técnicas", styles))
        story.append(Paragraph(_clean(" · ".join(skills)), styles["body"]))

    if resume.experiences:
        story.extend(_section_heading("Experiência Profissional", styles))
        for exp in resume.experiences:
            block: list = []
            title = f"{_clean(exp.role)} — {_clean(exp.company)}" if exp.company.strip() else _clean(exp.role)
            block.append(_header_row(title, exp.period, styles, content_width))
            if exp.location.strip():
                block.append(Paragraph(_clean(exp.location), styles["meta"]))
            for bullet in exp.bullets:
                if bullet.strip():
                    block.append(Paragraph(f"• {_clean(bullet)}", styles["bullet"]))
            block.append(Spacer(1, 4))
            story.append(KeepTogether(block))

    if resume.projects:
        story.extend(_section_heading("Projetos", styles))
        for project in resume.projects:
            block = [Paragraph(_clean(project.name), styles["role"])]
            if project.technologies:
                techs = ", ".join(t.strip() for t in project.technologies if t.strip())
                if techs:
                    block.append(Paragraph(_clean(f"Tecnologias: {techs}"), styles["meta"]))
            if project.description.strip():
                block.append(Paragraph(_clean(project.description), styles["body"]))
            block.append(Spacer(1, 3))
            story.append(KeepTogether(block))

    if resume.education:
        story.extend(_section_heading("Formação Acadêmica", styles))
        for edu in resume.education:
            label = (
                f"{_clean(edu.degree)} — {_clean(edu.institution)}"
                if edu.institution.strip()
                else _clean(edu.degree)
            )
            story.append(_header_row(label, edu.period, styles, content_width))
            story.append(Spacer(1, 2))

    languages = [lang.strip() for lang in resume.languages if lang.strip()]
    if languages:
        story.extend(_section_heading("Idiomas", styles))
        story.append(Paragraph(_clean(" · ".join(languages)), styles["body"]))

    certs = [cert.strip() for cert in resume.certifications if cert.strip()]
    if certs:
        story.extend(_section_heading("Certificações", styles))
        for cert in certs:
            story.append(Paragraph(f"• {_clean(cert)}", styles["bullet"]))

    doc.build(story)
    return buffer.getvalue()


def safe_pdf_filename(job_title: str) -> str:
    """Monta um nome de arquivo ASCII limpo para o download do PDF."""
    normalized = unicodedata.normalize("NFKD", job_title).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", normalized).strip("-").lower()[:48]
    return f"curriculo-{slug or 'adaptado'}.pdf"
