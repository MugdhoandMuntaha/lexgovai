"""Generate comprehensive, publication-grade PDF documentation for LexGOV AI.

Usage:
    cd backend
    .\\.venv\\Scripts\\python.exe scripts\\generate_project_docs_pdf.py

Output:
    docs/LexGOV_AI_Full_Project_Documentation.pdf

Security note:
    Never reads backend/.env and never includes any secret keys or tokens.
"""

from __future__ import annotations

import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# ---------------------------------------------------------------------------
# Brand Palette (matches LexGOV AI quiet chrome & deep teal identity)
# ---------------------------------------------------------------------------
TEAL = colors.HexColor("#0D6E6E")
TEAL_DARK = colors.HexColor("#094E4E")
MINT_BG = colors.HexColor("#E8F5F4")
MINT_SOFT = colors.HexColor("#F4FAFA")
SLATE_INK = colors.HexColor("#0F172A")
BODY_SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748B")
BORDER = colors.HexColor("#DCE9E7")
ROW_ALT = colors.HexColor("#F8FBFB")
AMBER_TEXT = colors.HexColor("#92400E")
AMBER_BG = colors.HexColor("#FFFBEB")
AMBER_BORDER = colors.HexColor("#FCD34D")
ROSE_TEXT = colors.HexColor("#9F1239")
ROSE_BG = colors.HexColor("#FFF1F2")
WHITE = colors.white

PAGE_W, PAGE_H = A4
MARGIN_X = 52
MARGIN_TOP = 56
MARGIN_BOTTOM = 56
CONTENT_W = PAGE_W - (2 * MARGIN_X)  # 491.28 pt

GENERATED_DATE = datetime.now(timezone.utc).strftime("%Y-%m-%d")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_PATH = PROJECT_ROOT / "docs" / "LexGOV_AI_Full_Project_Documentation.pdf"


# ---------------------------------------------------------------------------
# Numbered Canvas with running header / footer (suppressed on cover page)
# ---------------------------------------------------------------------------
class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict] = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_chrome(total)
            super().showPage()
        super().save()

    def _draw_chrome(self, page_count: int):
        page_num = self._pageNumber
        if page_num == 1:
            return
        self.saveState()
        # Running header
        self.setStrokeColor(BORDER)
        self.setLineWidth(0.6)
        self.line(MARGIN_X, PAGE_H - 38, PAGE_W - MARGIN_X, PAGE_H - 38)
        self.setFont("Helvetica-Bold", 7.5)
        self.setFillColor(TEAL)
        self.drawString(MARGIN_X, PAGE_H - 33, "LEXGOV AI")
        self.setFont("Helvetica", 7.5)
        self.setFillColor(MUTED)
        self.drawString(MARGIN_X + 46, PAGE_H - 33, "— Full Technical & Product Documentation")
        self.drawRightString(PAGE_W - MARGIN_X, PAGE_H - 33, "Schema V13  |  Phase 14")

        # Running footer
        self.line(MARGIN_X, 38, PAGE_W - MARGIN_X, 38)
        self.setFont("Helvetica", 7.5)
        self.setFillColor(MUTED)
        self.drawString(
            MARGIN_X,
            26,
            f"Bangladesh Regulatory Intelligence Platform  |  Generated {GENERATED_DATE}",
        )
        self.drawRightString(PAGE_W - MARGIN_X, 26, f"Page {page_num} of {page_count}")
        self.restoreState()


# ---------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------
def build_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "cover_kicker": ParagraphStyle(
            "cover_kicker",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=12,
            textColor=TEAL,
            spaceAfter=8,
        ),
        "cover_title": ParagraphStyle(
            "cover_title",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=30,
            leading=35,
            textColor=SLATE_INK,
            alignment=TA_LEFT,
            spaceAfter=10,
        ),
        "cover_sub": ParagraphStyle(
            "cover_sub",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=12.5,
            leading=18,
            textColor=BODY_SLATE,
            spaceAfter=22,
        ),
        "h1": ParagraphStyle(
            "h1",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=15.5,
            leading=20,
            textColor=SLATE_INK,
            spaceBefore=16,
            spaceAfter=6,
        ),
        "h2": ParagraphStyle(
            "h2",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=15,
            textColor=TEAL_DARK,
            spaceBefore=11,
            spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "body",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.8,
            leading=13.2,
            textColor=BODY_SLATE,
            spaceAfter=5,
        ),
        "bullet": ParagraphStyle(
            "bullet",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.6,
            leading=12.8,
            textColor=BODY_SLATE,
            leftIndent=13,
            firstLineIndent=-8,
            spaceAfter=3,
        ),
        "code": ParagraphStyle(
            "code",
            parent=base["Normal"],
            fontName="Courier",
            fontSize=7.4,
            leading=10.6,
            textColor=SLATE_INK,
        ),
        "code_block": ParagraphStyle(
            "code_block",
            parent=base["Normal"],
            fontName="Courier",
            fontSize=7.3,
            leading=10.5,
            textColor=SLATE_INK,
            leftIndent=4,
            rightIndent=4,
        ),
        "th": ParagraphStyle(
            "th",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=7.6,
            leading=10,
            textColor=WHITE,
        ),
        "td": ParagraphStyle(
            "td",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.5,
            leading=10.2,
            textColor=BODY_SLATE,
        ),
        "td_bold": ParagraphStyle(
            "td_bold",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=7.5,
            leading=10.2,
            textColor=SLATE_INK,
        ),
        "td_mono": ParagraphStyle(
            "td_mono",
            parent=base["Normal"],
            fontName="Courier",
            fontSize=6.3,
            leading=8.8,
            textColor=SLATE_INK,
            wordWrap="CJK",
            splitLongWords=1,
        ),
        "callout": ParagraphStyle(
            "callout",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.2,
            leading=12,
            textColor=BODY_SLATE,
        ),
        "callout_amber": ParagraphStyle(
            "callout_amber",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.2,
            leading=12,
            textColor=AMBER_TEXT,
        ),
        "meta_label": ParagraphStyle(
            "meta_label",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=7.2,
            leading=9.5,
            textColor=MUTED,
        ),
        "meta_val": ParagraphStyle(
            "meta_val",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9.2,
            leading=12.5,
            textColor=SLATE_INK,
        ),
        "small_muted": ParagraphStyle(
            "small_muted",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.5,
            leading=10.5,
            textColor=MUTED,
        ),
        "toc_num": ParagraphStyle(
            "toc_num",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=12,
            textColor=TEAL,
            alignment=TA_CENTER,
        ),
        "toc_title": ParagraphStyle(
            "toc_title",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=12,
            textColor=SLATE_INK,
        ),
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def section_header(num: str, title: str, st: dict[str, ParagraphStyle]) -> KeepTogether:
    heading = Paragraph(f"<font color='#0D6E6E'>{num}.</font>&nbsp;&nbsp;{title}", st["h1"])
    rule = HRFlowable(width="100%", thickness=1.0, color=TEAL, spaceBefore=0, spaceAfter=8)
    return KeepTogether([heading, rule])


def bullet(text: str, st: dict[str, ParagraphStyle]) -> Paragraph:
    return Paragraph(f"&bull;&nbsp;&nbsp;{text}", st["bullet"])


def callout_box(
    title: str,
    body: str,
    st: dict[str, ParagraphStyle],
    *,
    kind: str = "teal",
) -> Table:
    if kind == "amber":
        bg, bd, tc, pstyle = AMBER_BG, AMBER_BORDER, "#92400E", st["callout_amber"]
    elif kind == "rose":
        bg, bd, tc, pstyle = ROSE_BG, colors.HexColor("#FECDD3"), "#9F1239", st["callout"]
    else:
        bg, bd, tc, pstyle = MINT_SOFT, BORDER, "#0D6E6E", st["callout"]
    content = Paragraph(f"<font color='{tc}'><b>{title}</b></font><br/>{body}", pstyle)
    tbl = Table([[content]], colWidths=[CONTENT_W])
    tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), bg),
            ("LINEBEFORE", (0, 0), (0, -1), 3.0, bd if kind != "teal" else TEAL),
            ("BOX", (0, 0), (-1, -1), 0.5, bd),
            ("LEFTPADDING", (0, 0), (-1, -1), 11),
            ("RIGHTPADDING", (0, 0), (-1, -1), 11),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ])
    )
    return tbl


def code_box(text: str, st: dict[str, ParagraphStyle]) -> Table:
    escaped = (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("\n", "<br/>")
        .replace(" ", "&nbsp;")
    )
    tbl = Table([[Paragraph(escaped, st["code_block"])]], colWidths=[CONTENT_W])
    tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F1F5F9")),
            ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
            ("LEFTPADDING", (0, 0), (-1, -1), 9),
            ("RIGHTPADDING", (0, 0), (-1, -1), 9),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ])
    )
    return tbl


def styled_table(
    headers: list[str],
    rows: list[list[str | Paragraph]],
    col_widths: list[float],
    st: dict[str, ParagraphStyle],
    mono_cols: set[int] | None = None,
    bold_first: bool = True,
) -> Table:
    mono_cols = mono_cols or set()
    data: list[list[Paragraph]] = [[Paragraph(h, st["th"]) for h in headers]]
    for r in rows:
        prow: list[Paragraph] = []
        for idx, cell in enumerate(r):
            if isinstance(cell, Paragraph):
                prow.append(cell)
            elif idx in mono_cols:
                prow.append(Paragraph(str(cell), st["td_mono"]))
            elif idx == 0 and bold_first:
                prow.append(Paragraph(str(cell), st["td_bold"]))
            else:
                prow.append(Paragraph(str(cell), st["td"]))
        data.append(prow)

    tbl = Table(data, colWidths=col_widths, repeatRows=1, splitByRow=1)
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), TEAL),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LINEBELOW", (0, 0), (-1, 0), 1.0, TEAL_DARK),
        ("GRID", (0, 1), (-1, -1), 0.35, BORDER),
    ]
    for r_idx in range(1, len(data)):
        if r_idx % 2 == 0:
            style_cmds.append(("BACKGROUND", (0, r_idx), (-1, r_idx), ROW_ALT))
    tbl.setStyle(TableStyle(style_cmds))
    return tbl


# ---------------------------------------------------------------------------
# Vector Graphics (Logo Mark, Architecture Diagram, Traceability Flow)
# ---------------------------------------------------------------------------
def logo_drawing(size: float = 54) -> Drawing:
    d = Drawing(size, size)
    # Rounded square badge
    d.add(Rect(0, 0, size, size, rx=10, ry=10, fillColor=TEAL, strokeColor=None))
    cx = size / 2
    # Center pillar & base
    d.add(Line(cx, size * 0.22, cx, size * 0.78, strokeColor=WHITE, strokeWidth=2.6))
    d.add(Line(size * 0.30, size * 0.22, size * 0.70, size * 0.22, strokeColor=WHITE, strokeWidth=2.8))
    # Crossbar
    d.add(Line(size * 0.22, size * 0.66, size * 0.78, size * 0.66, strokeColor=WHITE, strokeWidth=2.4))
    # Left & right scale pans
    d.add(Polygon([size * 0.22, size * 0.65, size * 0.14, size * 0.42, size * 0.30, size * 0.42], fillColor=None, strokeColor=WHITE, strokeWidth=1.8))
    d.add(Polygon([size * 0.78, size * 0.65, size * 0.70, size * 0.42, size * 0.86, size * 0.42], fillColor=None, strokeColor=WHITE, strokeWidth=1.8))
    return d


def architecture_drawing() -> Drawing:
    w, h = CONTENT_W, 196
    d = Drawing(w, h)
    d.add(Rect(0, 0, w, h, rx=8, ry=8, fillColor=MINT_SOFT, strokeColor=BORDER, strokeWidth=0.7))

    def box(x, y, bw, bh, title, sub, fill=WHITE, stroke=TEAL, title_col=SLATE_INK):
        d.add(Rect(x, y, bw, bh, rx=5, ry=5, fillColor=fill, strokeColor=stroke, strokeWidth=0.9))
        d.add(String(x + bw / 2, y + bh - 14, title, fontName="Helvetica-Bold", fontSize=7.4, fillColor=title_col, textAnchor="middle"))
        if sub:
            lines = sub.split("\n")
            for i, ln in enumerate(lines):
                d.add(String(x + bw / 2, y + bh - 24 - (i * 8.5), ln, fontName="Helvetica", fontSize=6.2, fillColor=MUTED, textAnchor="middle"))

    def arrow(x1, y1, x2, y2):
        d.add(Line(x1, y1, x2, y2, strokeColor=TEAL, strokeWidth=1.0))
        if x2 > x1 and y1 == y2:
            d.add(Polygon([x2, y2, x2 - 4, y2 + 2.5, x2 - 4, y2 - 2.5], fillColor=TEAL, strokeColor=None))
        elif y2 < y1 and x1 == x2:
            d.add(Polygon([x2, y2, x2 - 2.5, y2 + 4, x2 + 2.5, y2 + 4], fillColor=TEAL, strokeColor=None))

    # Row 1: Clients / Frontend
    d.add(Rect(16, 146, 459, 34, rx=5, ry=5, fillColor=TEAL, strokeColor=TEAL_DARK, strokeWidth=0.9))
    d.add(String(w / 2, 166, "FRONTEND  --  Next.js 16 + React 19 + Tailwind CSS  (Port 3000)", fontName="Helvetica-Bold", fontSize=7.6, fillColor=WHITE, textAnchor="middle"))
    d.add(String(w / 2, 154, "Public Browse (/, /pricing)  |  6-Tab /monitoring Impact Center  |  Legal Review Workspace  |  Legal Library  |  Alert Center", fontName="Helvetica", fontSize=6.2, fillColor=MINT_BG, textAnchor="middle"))

    arrow(w / 2, 146, w / 2, 130)

    # Row 2: API Backend
    box(16, 86, 224, 44, "FASTAPI BACKEND  (Port 8000)",
        "Auth, RBAC, Quotas, CSRF, SSE\n5-Agent RAG Pipeline & Verification\nMonitoring, Provision Review & File API",
        fill=WHITE, stroke=TEAL)
    box(252, 86, 223, 44, "BACKGROUND WORKER  (app.worker)",
        "Transactional SQLite Job Queue\nFault-Isolated Gov Connector Syncs\nOutbox, Deadlines & Alert Escalation",
        fill=WHITE, stroke=TEAL)
    arrow(240, 108, 252, 108)

    arrow(128, 86, 128, 70)
    arrow(364, 86, 364, 70)

    # Row 3: Data & External Integrations
    box(16, 16, 150, 54, "SQLite Schema V13",
        "compliance.db\n45+ normalized tables\nFTS5 Legal Library\nAppend-only Audit Logs",
        fill=WHITE, stroke=BORDER)
    box(176, 16, 144, 54, "Vector + File Archive",
        "ChromaDB SOP Chunks\ngov_documents/ SHA-256\nImmutable PDF/HTML\noriginals (never overwritten)",
        fill=WHITE, stroke=BORDER)
    box(330, 16, 145, 54, "External Sources & AI",
        "7 BD Gov Portals (Strict TLS)\nGoogle Gemini LLM/Embed\nSMS / WhatsApp / SMTP\n(mock-safe fallback)",
        fill=WHITE, stroke=BORDER)
    return d


def traceability_drawing() -> Drawing:
    w, h = CONTENT_W, 88
    d = Drawing(w, h)
    d.add(Rect(0, 0, w, h, rx=6, ry=6, fillColor=MINT_SOFT, strokeColor=BORDER, strokeWidth=0.6))
    row1 = ["1. Official Doc", "2. Verified Prov.", "3. Legal Obligation", "4. Applicability", "5. Company SOP"]
    row2 = ["6. SOP Section", "7. Control", "8. Req. Evidence", "9. Finding", "10. Action (CA)"]
    bw, bh, gap = 82, 26, 11
    start_x = 18

    for row_idx, labels in enumerate((row1, row2)):
        y = 50 if row_idx == 0 else 12
        for i, lbl in enumerate(labels):
            x = start_x + i * (bw + gap)
            fill = TEAL if (row_idx == 0 and i == 1) or (row_idx == 1 and i == 4) else WHITE
            tcol = WHITE if fill == TEAL else SLATE_INK
            d.add(Rect(x, y, bw, bh, rx=4, ry=4, fillColor=fill, strokeColor=TEAL, strokeWidth=0.7))
            d.add(String(x + bw / 2, y + 10, lbl, fontName="Helvetica-Bold", fontSize=6.6, fillColor=tcol, textAnchor="middle"))
            if i < len(labels) - 1:
                ax1, ax2 = x + bw, x + bw + gap
                ay = y + bh / 2
                d.add(Line(ax1, ay, ax2, ay, strokeColor=TEAL, strokeWidth=0.85))
                d.add(Polygon([ax2, ay, ax2 - 3, ay + 2, ax2 - 3, ay - 2], fillColor=TEAL, strokeColor=None))
    # Connector down from Step 5 to Step 6
    d.add(Line(start_x + 4 * (bw + gap) + bw / 2, 50, start_x + 4 * (bw + gap) + bw / 2, 44, strokeColor=TEAL, strokeWidth=0.85))
    d.add(Line(start_x + 4 * (bw + gap) + bw / 2, 44, start_x + bw / 2, 44, strokeColor=TEAL, strokeWidth=0.85))
    d.add(Line(start_x + bw / 2, 44, start_x + bw / 2, 38, strokeColor=TEAL, strokeWidth=0.85))
    d.add(Polygon([start_x + bw / 2, 38, start_x + bw / 2 - 2.2, 41.5, start_x + bw / 2 + 2.2, 41.5], fillColor=TEAL, strokeColor=None))
    return d


# ---------------------------------------------------------------------------
# Endpoint Extraction (live from FastAPI OpenAPI schema)
# ---------------------------------------------------------------------------
_GROUP_ORDER = [
    "Public & Health",
    "Auth & Sessions",
    "Workspace & Account",
    "Subscriptions & Billing",
    "Companies & SOP Docs",
    "5-Agent Analysis",
    "Regulations",
    "Monitoring & Impact",
    "Legal Library",
    "News & Notifications",
    "Alert Center",
    "Team & Collaboration",
    "Support & API Keys",
    "Public API v1",
    "Admin",
    "Webhooks & Links",
    "Other",
]


def _classify_endpoint(path: str) -> str:
    p = path.lower()
    if p in ("/api/health", "/api/plans", "/health", "/plans"):
        return "Public & Health"
    if p.startswith("/api/auth"):
        return "Auth & Sessions"
    if p.startswith("/api/v1"):
        return "Public API v1"
    if p.startswith("/api/admin"):
        return "Admin"
    if p.startswith("/api/webhooks") or p.startswith("/webhooks") or p.startswith("/l/"):
        return "Webhooks & Links"
    if p.startswith("/api/monitoring"):
        return "Monitoring & Impact"
    if p.startswith("/api/laws"):
        return "Legal Library"
    if p.startswith("/api/alerts"):
        return "Alert Center"
    if p.startswith("/api/news") or p.startswith("/api/notifications"):
        return "News & Notifications"
    if p.startswith("/api/subscriptions") or p.startswith("/api/billing") or p.startswith("/api/checkout"):
        return "Subscriptions & Billing"
    if p.startswith("/api/analyze") or p.startswith("/api/action-plans") or p.startswith("/api/analyses"):
        return "5-Agent Analysis"
    if p.startswith("/api/regulations"):
        return "Regulations"
    if p.startswith("/api/company") or p.startswith("/api/documents") or p.startswith("/api/starter") or p.startswith("/api/checklist"):
        return "Companies & SOP Docs"
    if p.startswith("/api/team") or p.startswith("/api/invites") or p.startswith("/api/comments") or p.startswith("/api/activity") or p.startswith("/api/findings") or p.startswith("/api/assistant"):
        return "Team & Collaboration"
    if p.startswith("/api/support") or p.startswith("/api/api-keys") or p.startswith("/api/deadlines"):
        return "Support & API Keys"
    if p.startswith("/api/me") or p.startswith("/api/usage") or p.startswith("/api/workspace") or p.startswith("/api/dashboard"):
        return "Workspace & Account"
    return "Other"


def _winansi_safe(text: str) -> str:
    replacements = {
        "\u2014": "--",
        "\u2013": "-",
        "\u2192": "->",
        "\u2190": "<-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u09f3": "BDT ",
        "\u2026": "...",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    # Strip any remaining non-WinAnsi chars cleanly
    return text.encode("latin-1", errors="ignore").decode("latin-1")


def collect_all_endpoints() -> list[tuple[str, str, str, str]]:
    """Introspects create_app().openapi() and returns all (method, path, group, purpose) tuples."""
    backend_dir = str(PROJECT_ROOT / "backend")
    if backend_dir not in sys.path:
        sys.path.insert(0, backend_dir)
    from app.main import create_app

    app = create_app()
    paths = app.openapi().get("paths", {})
    method_order = {"GET": 0, "POST": 1, "PUT": 2, "PATCH": 3, "DELETE": 4}
    items: list[tuple[str, str, str, str]] = []
    for path, ops in paths.items():
        grp = _classify_endpoint(path)
        for method, meta in ops.items():
            m = method.upper()
            if m not in method_order:
                continue
            raw_desc = str(meta.get("description") or meta.get("summary") or meta.get("operationId") or "").strip()
            first_line = raw_desc.splitlines()[0] if raw_desc else ""
            # Collapse whitespace and trim cleanly
            first_line = re.sub(r"\s+", " ", first_line).strip()
            if len(first_line) > 110:
                first_line = first_line[:107].rstrip() + "..."
            items.append((m, path, grp, _winansi_safe(first_line)))

    items.sort(key=lambda x: (_GROUP_ORDER.index(x[2]) if x[2] in _GROUP_ORDER else 99, x[1], method_order.get(x[0], 9)))
    return items


# ---------------------------------------------------------------------------
# Document Content Builder
# ---------------------------------------------------------------------------
def build_story(st: dict[str, ParagraphStyle], endpoints: list[tuple[str, str, str, str]]) -> list:
    story: list = []

    # ======================================================================
    # COVER PAGE
    # ======================================================================
    story.append(Spacer(1, 24))
    top_band = Table([[""]], colWidths=[CONTENT_W], rowHeights=[6])
    top_band.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), TEAL)]))
    story.append(top_band)
    story.append(Spacer(1, 34))

    story.append(logo_drawing(58))
    story.append(Spacer(1, 20))
    story.append(Paragraph("COMPLETE TECHNICAL &amp; PRODUCT DOCUMENTATION", st["cover_kicker"]))
    story.append(Paragraph("LexGOV AI", st["cover_title"]))
    story.append(
        Paragraph(
            "Bangladesh Regulatory Intelligence, Official Government Data Acquisition, "
            "Legal Verification Workflow &amp; SME SOP Compliance Management Platform",
            st["cover_sub"],
        )
    )
    story.append(HRFlowable(width="100%", thickness=0.8, color=BORDER, spaceBefore=6, spaceAfter=20))

    cover_meta = [
        ["DOCUMENT VERSION", "1.0  (Phase 14 Complete)", "DATABASE SCHEMA", "SQLite Schema V13"],
        ["BACKEND RUNTIME", "Python 3.14 / FastAPI 0.168", "FRONTEND STACK", "Next.js 16 / React 19"],
        ["LIVE DOCS ARCHIVED", "17 (15 Individual + 2 Index)", "EXTRACTED PROVISIONS", "57 (Pending Human Review)"],
        ["REST API ENDPOINTS", f"{len(endpoints)} Registered Routes", "GENERATED DATE", GENERATED_DATE],
    ]
    meta_tbl = Table(
        [
            [
                Paragraph(f"<font size='6.8' color='#64748B'><b>{r[0]}</b></font><br/><font size='9.5' color='#0F172A'><b>{r[1]}</b></font>", st["body"]),
                Paragraph(f"<font size='6.8' color='#64748B'><b>{r[2]}</b></font><br/><font size='9.5' color='#0F172A'><b>{r[3]}</b></font>", st["body"]),
            ]
            for r in cover_meta
        ],
        colWidths=[CONTENT_W / 2, CONTENT_W / 2],
    )
    meta_tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), MINT_SOFT),
            ("BOX", (0, 0), (-1, -1), 0.7, BORDER),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
            ("LEFTPADDING", (0, 0), (-1, -1), 14),
            ("RIGHTPADDING", (0, 0), (-1, -1), 14),
            ("TOPPADDING", (0, 0), (-1, -1), 11),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 11),
        ])
    )
    story.append(meta_tbl)
    story.append(Spacer(1, 36))

    story.append(
        callout_box(
            "LEGAL INTEGRITY &amp; EVIDENCE NOTICE",
            "LexGOV AI is an assistive regulatory intelligence and compliance management platform. "
            "It never claims '100% legal compliance' or 'zero hallucination risk'. Automated downloads, "
            "extractions, and AI explanations do not constitute legal verification. Every statutory requirement "
            "in production requires traceable official source evidence and mandatory human legal review.",
            st,
            kind="teal",
        )
    )
    story.append(Spacer(1, 20))
    story.append(
        Paragraph(
            "Prepared directly from the live repository at lexgovai-main (Schema V13, backend/, frontend/, docs/). "
            "All environment secrets and credentials are excluded.",
            st["small_muted"],
        )
    )
    story.append(PageBreak())

    # ======================================================================
    # TABLE OF CONTENTS (Page 2)
    # ======================================================================
    story.append(Paragraph("Contents", st["h1"]))
    story.append(HRFlowable(width="100%", thickness=1.0, color=TEAL, spaceBefore=0, spaceAfter=10))
    toc_rows = [
        ["01", "Executive Overview &amp; Product Mission", "Purpose, target SMEs, core honesty &amp; integrity rules"],
        ["02", "System Architecture &amp; Technology Stack", "Layered diagram, runtime versions, repository layout"],
        ["03", "Database Architecture (Schema V1 to V13)", "Full versioned migration timeline &amp; table inventory"],
        ["04", "Real Government Data Acquisition &amp; Monitoring", "7 BD portals, TLS/SSRF posture, live DB baseline"],
        ["05", "Legal Integrity &amp; Phase 14 Verified Intelligence", "Provision extraction, 3-check gate, 10-step traceability"],
        ["06", "5-Agent RAG Compliance Benchmarking Pipeline", "Watcher, Retriever, Impact Analyzer, Redliner, Critic"],
        ["07", "Complete REST API Reference", f"All {len(endpoints)} registered FastAPI endpoints by group"],
        ["08", "Frontend Application Architecture &amp; Route Map", "Public-browse access model &amp; all 27 Next.js routes"],
        ["09", "Subscriptions, Quotas, Security &amp; Audit Controls", "4-tier plans, fail-closed enforcement, audit logs"],
        ["10", "Setup, Operations, CLI, Worker &amp; Testing", "Local commands, env var names, CLI, 18 test modules"],
        ["11", "Known Limitations &amp; Recommended Roadmap", "TLS chains, Bangla OCR/fonts, polling &amp; review backlog"],
    ]
    toc_data = [
        [Paragraph(n, st["toc_num"]), Paragraph(t, st["toc_title"]), Paragraph(d, st["td"])]
        for n, t, d in toc_rows
    ]
    toc_tbl = Table(toc_data, colWidths=[30, 215, CONTENT_W - 245])
    toc_tbl.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LINEBELOW", (0, 0), (-1, -1), 0.35, BORDER),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("BACKGROUND", (0, 0), (0, -1), MINT_SOFT),
        ])
    )
    story.append(toc_tbl)
    story.append(Spacer(1, 20))
    story.append(
        callout_box(
            "DOCUMENT SCOPE",
            "This manual covers the entire LexGOV AI codebase as of Schema V13 / Phase 14: "
            "product mission, multi-layer system architecture, real Bangladesh government connectors, "
            "immutable SHA-256 document preservation, bilingual provision extraction, mandatory human review gates, "
            "5-agent RAG SOP benchmarking, Alert Center, Bangladesh Legal Library, REST API, Next.js UI, "
            "subscriptions/quotas, security controls, CLI operations, automated test suites, and open limitations.",
            st,
        )
    )
    story.append(PageBreak())

    # ======================================================================
    # SECTION 1: EXECUTIVE OVERVIEW & PRODUCT MISSION
    # ======================================================================
    story.append(section_header("01", "Executive Overview &amp; Product Mission", st))
    story.append(
        Paragraph(
            "LexGOV AI is a regulatory intelligence, official government data acquisition, and Standard Operating "
            "Procedure (SOP) compliance management platform built primarily for Bangladeshi manufacturing and "
            "commercial SMEs. It bridges the gap between official Bangladesh government publications (statutes, "
            "SROs, notifications, and gazettes) and real internal company policies, operational controls, and evidence.",
            st["body"],
        )
    )
    story.append(Paragraph("Core Product Capabilities", st["h2"]))
    for item in [
        "<b>Official Government Data Acquisition:</b> 7 fault-isolated, strict-TLS connectors retrieve real documents from official Bangladesh government portals, archiving originals immutably by SHA-256 hash.",
        "<b>Legal Source Verification &amp; Review Gates:</b> Structural provision extraction separates verbatim Bangla/English text from plain-language explanations and enforces a mandatory 3-check human legal review checklist before any provision becomes VERIFIED.",
        "<b>Phase 14 Verified Legal Intelligence:</b> Connects verified provisions to amendment intelligence, rich company applicability assessments, bilingual SOP mapping, a 10-step traceability chain, evidence assessments, and persistent corrective actions.",
        "<b>5-Agent RAG Compliance Benchmarking:</b> Compares uploaded company SOP PDFs/TXT documents against statutory changes using Gemini embeddings, ChromaDB vector search, semantic redline drafting, and deterministic RapidFuzz citation verification.",
        "<b>Bangladesh Legal Library &amp; Alert Center:</b> Provides FTS5 searchable legal library statutes, version diffs, watchlists, and multi-channel notifications (in-app, email, SMS, WhatsApp) with mock-safe fallback.",
    ]:
        story.append(bullet(item, st))

    story.append(Paragraph("Non-Negotiable Honesty &amp; Legal Integrity Principles", st["h2"]))
    for item in [
        "<b>Zero Fabricated Legal Claims:</b> Never invent laws, SRO numbers, section citations, deadlines, penalties, or entitlements. Unverified requirements display: <i>'Legal requirement not yet verified -- professional review required.'</i>",
        "<b>Strict Demo / Production Separation:</b> Seeded illustrative records carry <font name='Courier'>is_sample=1</font>, are quarantined inside the dedicated <b>Demo / Test Data</b> tab, and never generate real compliance orders or confirmed gaps.",
        "<b>Four Separated Monitoring Statuses:</b> Fetch success (<font name='Courier'>HTTP 200</font>) does not prove authenticity; authenticity does not prove in-force status; an authentic document does not automatically establish applicability to a specific SME.",
        "<b>Missing Upload != Legal Violation:</b> Absent SOP documents are classified as <font name='Courier'>EVIDENCE REQUIRED</font> or <font name='Courier'>INFORMATION REQUIRED</font>, never as confirmed statutory violations.",
        "<b>No Absolute Guarantees:</b> The platform replaces 'Zero Hallucination Risk' or '100% legally compliant' claims with multi-dimensional confidence breakdowns and append-only audit trails.",
    ]:
        story.append(bullet(item, st))

    story.append(Paragraph("Target SME Operational Roles", st["h2"]))
    story.append(
        Paragraph(
            "Rather than assuming enterprise legal departments, LexGOV AI assigns practical Bangladeshi SME roles: "
            "<b>Managing Director / Owner</b>, <b>Compliance Coordinator</b>, <b>Admin &amp; HR Officer</b>, "
            "<b>Accountant</b>, <b>Production Manager</b>, <b>Quality Supervisor</b>, <b>Warehouse Officer</b>, "
            "<b>Sales &amp; Procurement Officer</b>, and <b>External Legal Counsel</b> (for high-risk reviews and statutory filings).",
            st["body"],
        )
    )

    # ======================================================================
    # SECTION 2: SYSTEM ARCHITECTURE & TECHNOLOGY STACK
    # ======================================================================
    story.append(section_header("02", "System Architecture &amp; Technology Stack", st))
    story.append(architecture_drawing())
    story.append(Spacer(1, 8))

    story.append(Paragraph("Runtime &amp; Dependency Inventory", st["h2"]))
    stack_rows = [
        ["Backend Runtime", "Python 3.14.2", "Virtual env at backend/.venv; strict stdlib SSL &amp; robotparser"],
        ["API Framework", "FastAPI 0.168.4 / Uvicorn 0.58.0", "App factory app.main:create_app; SSE streaming &amp; middleware"],
        ["AI / LLM SDK", "google-genai 3.12.0", "Gemini text generation &amp; gemini-embedding-001 (429 retry logic)"],
        ["Vector Store", "ChromaDB 1.5.9", "Persistent SOP chunk indexing at backend/storage/chroma"],
        ["Citation Verification", "RapidFuzz 4.0.1", "Deterministic fuzzy span verification (no LLM hallucination)"],
        ["PDF &amp; Image Processing", "pypdf 7.4.2, pypdfium2 5.16.0, Pillow 13.0.0", "Page-level PDF text extraction &amp; OCR readiness detection"],
        ["Report Generation", "ReportLab 5.2.0", "Programmatic PDF documentation &amp; compliance audit exports"],
        ["Auth &amp; Security", "PyJWT 2.15.1, python-dotenv 1.2.4", "Signed session cookies, optional Supabase JWT verification"],
        ["Frontend Framework", "Next.js 16.2.12 / React 19.2.8", "App Router, Server Components, dev proxy rewrites to :8000"],
        ["Styling &amp; Icons", "Tailwind CSS 3.4.4 / lucide-react 1.16.0", "Deep Teal (#0D6E6E) design system; TypeScript 5"],
        ["Testing", "pytest 9.2.0 / ESLint 9.39.5", "Offline deterministic test suites + frontend lint checks"],
        ["Not Installed", "Playwright (optional)", "Connectors use strict-TLS HTTP + HTML/PDF parsing directly"],
    ]
    story.append(styled_table(["Layer", "Library / Version", "Role in LexGOV AI"], stack_rows, [110, 175, CONTENT_W - 285], st))

    story.append(Paragraph("Repository Directory Layout", st["h2"]))
    layout_text = (
        "lexgovai-main/\n"
        "|-- backend/\n"
        "|   |-- app/                 Core FastAPI services (see module inventory below)\n"
        "|   |   |-- alerts/          Multi-channel Alert Center (router, SMS, WhatsApp, email)\n"
        "|   |   |-- billing/         Billing provider abstraction (mock-safe default)\n"
        "|   |   +-- legal_library/   Discovery, ingestion pipeline, FTS5 search, seeding\n"
        "|   |-- data/                Seed regulations, law_sources.json, sample SOPs\n"
        "|   |-- scripts/             Utility scripts incl. generate_project_docs_pdf.py\n"
        "|   |-- storage/             compliance.db, chroma/, gov_documents/<connector>/<sha24>.<ext>\n"
        "|   |-- tests/               18 automated pytest modules (offline + real-file E2E)\n"
        "|   +-- requirements.txt     Python dependency spec\n"
        "|-- frontend/\n"
        "|   +-- src/\n"
        "|       |-- app/(public)/    /login and /signup (split-screen auth)\n"
        "|       |-- app/(app)/       25 authenticated &amp; public-browse routes\n"
        "|       |-- components/      Navbar, AppsMenu, Footer, BrandLogo, UsageMeter, etc.\n"
        "|       |-- context/         AuthContext (session &amp; upgrade modal state)\n"
        "|       |-- lib/             api.ts, serverApi.ts, types.ts\n"
        "|       +-- proxy.ts         Next.js 16 route protection middleware\n"
        "|-- docs/                    ADRs, checklists, and this PDF manual\n"
        "|-- manage_users.py          Root helper for user management\n"
        "+-- start.ps1                Convenience startup script (Windows PowerShell)"
    )
    story.append(code_box(layout_text, st))

    story.append(Paragraph("Key Backend Modules (backend/app/)", st["h2"]))
    mod_rows = [
        ["main.py", "FastAPI app factory, CSRF/CORS/logging middleware, all public &amp; protected REST endpoints."],
        ["db.py", "Thread-safe SQLite layer, versioned migrations V1-V13, all CRUD &amp; audit-logging helpers."],
        ["gov_connectors.py", "7 independent BD government connectors, strict-TLS HTTP, SSRF/robots guards, SHA-256 archiving."],
        ["source_monitoring.py", "UTF-16BE/UTF-8 BOM decoder, substantive HTML stack parser, source-identity validation."],
        ["provision_engine.py", "Structural extractor (Chapter/Section/Subsection/Clause) + Bijoy/legacy font noise detector."],
        ["impact_center.py", "6-section cards, 15-section dossier, amendment intelligence, applicability &amp; 10-step chain."],
        ["legal_integrity.py", "Citation verification, official domain checks, penalty/deadline extraction, semantic redlines."],
        ["agents.py / pipeline.py", "5-Agent RAG pipeline (Watcher, Retriever, Impact Analyzer, Action Planner, Critic/Verifier)."],
        ["llm.py / ocr.py", "Gemini API wrapper with 429 retry backoff, batched embeddings, and Vision OCR adapter."],
        ["documents.py / vectorstore.py", "PDF/TXT chunking, SOP ingestion, and persistent ChromaDB vector retrieval."],
        ["worker.py", "Transactional SQLite job queue daemon with atomic leases, retries, dead-lettering, outbox."],
        ["plans.py / entitlements.py / usage.py", "4-tier plan catalog, fail-closed capability checks, reserve/commit/release metering."],
        ["auth.py / subscriptions.py", "PBKDF2 password hashing, sessions, Supabase JWT support, plan lifecycle management."],
        ["report.py / sop_pdf.py", "Audit-ready Markdown export &amp; Legal Source Verification Summary generation."],
    ]
    story.append(styled_table(["Module", "Responsibility"], mod_rows, [145, CONTENT_W - 145], st, mono_cols={0}))

    # ======================================================================
    # SECTION 3: DATABASE ARCHITECTURE (SCHEMA V1 -> V13)
    # ======================================================================
    story.append(PageBreak())
    story.append(section_header("03", "Database Architecture (SQLite Schema V1 -&gt; V13)", st))
    story.append(
        Paragraph(
            "LexGOV AI persists state in a single thread-safe SQLite database (<font name='Courier'>backend/storage/compliance.db</font>) "
            "managed by sequential, idempotent migrations inside <font name='Courier'>Database._migrate()</font>. "
            "Every schema upgrade preserves existing rows and logs its version inside <font name='Courier'>schema_version</font>.",
            st["body"],
        )
    )
    mig_rows = [
        ["V1", "Core MVP", "company_profiles, documents, action_plans, watcher_results"],
        ["V2", "Multi-Tenant SaaS", "users, workspaces, memberships, sessions, subscriptions, subscription_events, usage_counters, usage_events, checklist_items, webhook_events"],
        ["V3", "Monitoring &amp; Ops", "regulations, regulation_versions, regulation_sources, regulatory_changes, news_items, monitor_subscriptions, notifications, notification_preferences, outbox, jobs, deadlines, reminder_log, assistant_threads, assistant_messages, invites, activity_events, comments, finding_reviews, api_keys, support_tickets"],
        ["V4", "Auth &amp; OCR", "Additive columns: users.supabase_user_id; documents.extraction_method, ocr_confidence, ocr_notes"],
        ["V5", "BD Legal Library", "law_sources, laws, law_versions, law_sections, law_sections_fts (FTS5), law_relations, law_review_queue, law_watchlist, law_ingest_runs"],
        ["V6-V7", "Alert Center", "alert_events, alerts, alert_deliveries, alert_preferences, compliance_owners, user_channels, workspace_alert_settings, sms_otps, short_links"],
        ["V8", "Account Recovery", "password_reset_tokens for secure reset flows"],
        ["V9", "Legal Integrity", "legal_sources and append-only legal_audit_logs"],
        ["V10", "Source Monitoring", "19 additive columns on regulation_sources for 4-status separation, timestamps, HTTP codes, hashes &amp; corrected official URLs"],
        ["V11", "Gov Acquisition", "gov_connectors (7 authorities), acquired_documents (8 stage statuses), acquired_document_versions, acquired_document_pages, connector_fetch_logs"],
        ["V12", "Provisions &amp; Review", "extracted_provisions, provision_review_logs, and acquired_documents.document_kind (individual_document vs portal_index)"],
        ["V13", "Phase 14 Intelligence", "compliance_evidence_records, verified_corrective_actions; additive amendment columns on extracted_provisions; 10 nullable applicability columns on company_profiles"],
    ]
    story.append(styled_table(["Ver.", "Milestone", "Tables &amp; Additive Changes"], mig_rows, [38, 108, CONTENT_W - 146], st))

    story.append(Paragraph("Key Relational Integrity Rules", st["h2"]))
    for item in [
        "<b>Immutable Document Preservation:</b> <font name='Courier'>acquired_documents</font> enforces <font name='Courier'>UNIQUE(connector_id, sha256_hash)</font>. Re-fetching identical bytes returns <font name='Courier'>DUPLICATE</font>; changed bytes at the same URL create a new version row in <font name='Courier'>acquired_document_versions</font> preserving <font name='Courier'>previous_hash</font> and both files on disk.",
        "<b>Human Decision Protection:</b> <font name='Courier'>save_extracted_provisions()</font> is idempotent and explicitly skips overwriting provisions already marked <font name='Courier'>VERIFIED</font>, <font name='Courier'>REJECTED</font>, or <font name='Courier'>SUPERSEDED</font>.",
        "<b>Workspace Isolation:</b> All tenant data (<font name='Courier'>company_profiles</font>, <font name='Courier'>documents</font>, <font name='Courier'>action_plans</font>, <font name='Courier'>compliance_evidence_records</font>, <font name='Courier'>verified_corrective_actions</font>) is scoped by <font name='Courier'>workspace_id</font>.",
        "<b>Append-Only Audit Trails:</b> Every poll, acquisition, human review, amendment update, evidence assessment, and corrective action transition writes an immutable record to <font name='Courier'>legal_audit_logs</font> (and <font name='Courier'>provision_review_logs</font> for provision reviews).",
    ]:
        story.append(bullet(item, st))

    # ======================================================================
    # SECTION 4: REAL GOVERNMENT DATA ACQUISITION & MONITORING
    # ======================================================================
    story.append(section_header("04", "Real Government Data Acquisition &amp; Source Monitoring", st))
    story.append(
        Paragraph(
            "LexGOV AI implements 7 independent, fault-isolated connectors in <font name='Courier'>backend/app/gov_connectors.py</font>. "
            "Every HTTP request enforces SSRF protection (<font name='Courier'>validate_url_ssrf</font>), strict TLS validation "
            "(<font name='Courier'>ssl.create_default_context()</font>), polite rate limiting, bounded retries (no retry on SSL failures), "
            "a 20 MB download cap, and <font name='Courier'>robots.txt</font> checks.",
            st["body"],
        )
    )
    conn_rows = [
        ["bdlaws", "https://bdlaws.minlaw.gov.bd/", "HTML (UTF-16BE BOM)", "CONNECTED", "VALID (HTTP 200)", "Labour Act 2006 &amp; Companies Act 1994 sections acquired"],
        ["nbr", "https://nbr.gov.bd/", "HTML + PDF download", "CONNECTED", "VALID (HTTP 200)", "VAT SRO-147/148 PDFs &amp; 287-page Income Tax Act 2023 PDF"],
        ["gazettes_dpp", "https://gazettes.dpp.gov.bd/", "HTML link discovery", "CONNECTED", "VALID (HTTP 200)", "Portal index pages archived &amp; versioned"],
        ["bdcode", "https://bdcode.gov.bd/", "HTML parsing", "CONNECTED", "VALID (HTTP 200)", "Reachable; homepage yielded no matching direct PDFs"],
        ["dife", "https://dife.gov.bd/", "HTML + PDF download", "TLS_ERROR", "CERT VERIFY FAILED", "Missing local issuer CA in server TLS chain"],
        ["doe", "https://doe.gov.bd/", "HTML + PDF download", "TLS_ERROR", "CERT VERIFY FAILED", "Missing local issuer CA in server TLS chain"],
        ["fireservice", "https://fireservice.gov.bd/", "HTML + PDF download", "TLS_ERROR", "CERT VERIFY FAILED", "Missing local issuer CA in server TLS chain"],
    ]
    story.append(
        styled_table(
            ["Connector ID", "Official Portal URL", "Access Method", "Status", "TLS / HTTP", "Live Evidence Notes"],
            conn_rows,
            [62, 118, 76, 56, 76, CONTENT_W - 388],
            st,
            mono_cols={0, 1},
        )
    )
    story.append(Spacer(1, 6))
    story.append(
        callout_box(
            "STRICT TLS POLICY (SECURITY RULE)",
            "SSL certificate verification is NEVER disabled (<font name='Courier'>verify=False</font> is prohibited). "
            "Portals with incomplete certificate chains (dife.gov.bd, doe.gov.bd, fireservice.gov.bd) are "
            "reported honestly as <font name='Courier'>TLS_ERROR / CERTIFICATE_VERIFY_FAILED</font> until official intermediate CA chains are valid.",
            st,
            kind="amber",
        )
    )

    story.append(Paragraph("Historical Source Mapping Corrections &amp; Technical Fixes", st["h2"]))
    for item in [
        "<b>Bangladesh Labour Act URL Fixed:</b> Replaced wrong URL <font name='Courier'>act-957.html</font> (Constitution of Bangladesh) with official <font name='Courier'>https://bdlaws.minlaw.gov.bd/act-952.html</font>.",
        "<b>Income Tax Act URL Fixed:</b> Replaced wrong URL <font name='Courier'>act-1440.html</font> (Palli Unnayan Academy, Rangpur Act) with NBR's official portal <font name='Courier'>https://nbr.gov.bd/regulations/acts/income-tax-acts/eng/eng</font>.",
        "<b>UTF-16BE Decoding:</b> <font name='Courier'>bdlaws.minlaw.gov.bd</font> serves UTF-16BE BOM (<font name='Courier'>0xFEFF</font>) bytes despite declaring UTF-8 in meta tags. <font name='Courier'>source_monitoring.decode_http_bytes()</font> detects BOMs accurately.",
        "<b>Substantive HTML Tag Stack:</b> Fixed <font name='Courier'>_SubstantiveHTMLParser</font> to use a tag stack so <font name='Courier'>&lt;div class='navbar'&gt;</font> closes cleanly -- expanding extracted Labour Act text from 23 characters to 16,034 Bangla characters.",
        "<b>NBR Relative URL &amp; Double-Slash Fix:</b> Normalized double slashes and malformed <font name='Courier'>/contents/uploads/</font> links, and increased NBR read timeout from 20s to 45s.",
        "<b>4-Status Separation in Monitoring:</b> Tracks <font name='Courier'>SOURCE_FETCH_STATUS</font>, <font name='Courier'>DOCUMENT_AUTHENTICITY_STATUS</font>, <font name='Courier'>LEGAL_STATUS</font>, and <font name='Courier'>CHANGE_STATUS</font> independently.",
    ]:
        story.append(bullet(item, st))

    story.append(Paragraph("Verified Live Database Baseline (compliance.db -- Schema V13)", st["h2"]))
    base_rows = [
        ["Acquired Documents (Total)", "17", "15 individual statutory documents + 2 BG Press portal index pages"],
        ["Real Extracted Provisions", "57", "Language breakdown: bn=2, bn+en=9, en=46"],
        ["Pending Human Legal Review", "57", "55 LEGAL_VERIFICATION_REQUIRED + 2 EXTRACTION_REVIEW_REQUIRED"],
        ["Human-Verified (VERIFIED)", "0", "Intentional honest baseline -- zero automated self-approvals"],
        ["Quarantined Demo Regulations", "3", "6 regulation_versions rows with is_sample=1 (Demo tab only)"],
        ["Bangladesh Legal Library", "8 laws", "9 law_versions, 63 law_sections with FTS5 search index"],
        ["Workspace Company Profiles", "2", "Bataa &amp; BCPL (with 2 uploaded SOP PDFs totaling 238 KB text)"],
    ]
    story.append(styled_table(["Metric", "Live Value", "Verification Notes"], base_rows, [155, 65, CONTENT_W - 220], st))

    story.append(Paragraph("Sample Real Official Documents Archived on Disk", st["h2"]))
    doc_rows = [
        ["BDLaws act-952 (6 sections)", "HTML", "49-61 KB", "bn+en", "Sections 5, 33, 46, 89, 100, 108 (Act No. 42 of 2006)"],
        ["BDLaws act-788 (3 sections)", "HTML", "50-75 KB", "bn+en", "Companies Act, 1994 Sections 1, 2, 3 (Act No. 18 of 1994)"],
        ["NBR VAT_SRO-148.pdf", "PDF", "165 KB", "bn", "SRO 148/2026/353-Mushak (flagged EXTRACTION_REVIEW_REQUIRED)"],
        ["NBR VAT_SRO-147.pdf", "PDF", "158 KB", "bn", "SRO 147/2026/352-Mushak (flagged EXTRACTION_REVIEW_REQUIRED)"],
        ["NBR 3190-SRO-404 (287 pp)", "PDF", "1.60 MB", "en", "The Income Tax Act, 2023 (Authentic English Text) -- 46 sections"],
        ["NBR Final_Report (pre-fix)", "PDF", "270 KB", "n/a", "Honestly retained as extraction FAILED (HTML error body)"],
    ]
    story.append(styled_table(["Official Document", "Fmt", "Size", "Lang", "Extraction / Metadata"], doc_rows, [140, 32, 48, 36, CONTENT_W - 256], st))

    # ======================================================================
    # SECTION 5: LEGAL INTEGRITY & PHASE 14 VERIFIED LEGAL INTELLIGENCE
    # ======================================================================
    story.append(PageBreak())
    story.append(section_header("05", "Legal Integrity &amp; Phase 14 Verified Legal Intelligence", st))
    story.append(
        Paragraph(
            "Phase 14 converts human-verified government provisions into company-specific, evidence-backed compliance "
            "intelligence through a deterministic, auditable 10-step traceability chain.",
            st["body"],
        )
    )
    story.append(traceability_drawing())
    story.append(Spacer(1, 8))

    story.append(Paragraph("Structural Provision Extraction (provision_engine.py)", st["h2"]))
    story.append(
        Paragraph(
            "Extracts hierarchical verbatim structures (<font name='Courier'>Document -&gt; Chapter -&gt; Section -&gt; Subsection -&gt; Clause -&gt; Verbatim Legal Text</font>) "
            "from BDLaws section HTML pages and NBR PDFs. Portal indexes (<font name='Courier'>document_kind='portal_index'</font>) yield zero provisions. "
            "A legacy-font detector flags Bijoy/ANSI-to-Unicode ligature noise as <font name='Courier'>EXTRACTION_REVIEW_REQUIRED</font> with lowered confidence (e.g., 0.58).",
            st["body"],
        )
    )

    story.append(Paragraph("Mandatory 3-Check Human Legal Review Gate", st["h2"]))
    story.append(
        Paragraph(
            "Supported review statuses: <font name='Courier'>EXTRACTED</font>, <font name='Courier'>EXTRACTION_REVIEW_REQUIRED</font>, "
            "<font name='Courier'>IDENTITY_VERIFICATION_REQUIRED</font>, <font name='Courier'>LEGAL_VERIFICATION_REQUIRED</font>, "
            "<font name='Courier'>VERIFIED</font>, <font name='Courier'>REJECTED</font>, and <font name='Courier'>SUPERSEDED</font>. "
            "Transitioning to <font name='Courier'>VERIFIED</font> returns <font name='Courier'>HTTP 400</font> unless ALL three checks are explicitly confirmed:",
            st["body"],
        )
    )
    for item in [
        "<b>document_identity_verified:</b> Reviewer matched the preserved original file against the official authority &amp; document number.",
        "<b>provision_number_verified:</b> Reviewer confirmed the exact section, subsection, and clause identifiers.",
        "<b>extraction_confirmed:</b> Reviewer confirmed verbatim text accuracy (or entered audited <font name='Courier'>corrected_text</font>, preserving original text).",
    ]:
        story.append(bullet(item, st))

    story.append(Paragraph("Phase 14 Intelligence Pillars", st["h2"]))
    p14_rows = [
        ["Amendment Intelligence", "Tracks amendment_status (UNKNOWN, UNAMENDED_VERIFIED, AMENDED, REPEALED, SUPERSEDED), in_force_status, superseded_by_provision_id, effective_date, applicable_from_date, and applicable_until_date. Evaluates applies_on_date for any as_of_date -- never assumes latest download equals current law."],
        ["Company Applicability Engine", "Reads 10 real company_profiles fields (manufacturing_activities, factory_location, factory_category, employee_count, female_employee_count, products_and_processes, tin_number, bin_number, env_license_status, operational_licenses). Classifies as APPLICABLE, POTENTIALLY APPLICABLE, NOT APPLICABLE -- REASON DOCUMENTED, or LEGAL VERIFICATION REQUIRED, listing exact missing_company_inputs."],
        ["Bilingual SOP Mapping", "Cross-lingual concept clusters map Bangla statutory terms (e.g., maternity, grievance, working hours, appointment, VAT/SRO) to English SME SOP sections and vice versa, explaining why_related on every mapping."],
        ["Evidence Assessment", "Distinguishes 5 statuses: CONTROL VERIFIED, EVIDENCE REQUIRED, POTENTIAL GAP, CONFIRMED GAP -- EVIDENCE SUPPORTS THE FINDING, and LEGAL REVIEW REQUIRED. Missing uploads never inflate into violations."],
        ["Corrective Action Lifecycle", "Persisted in verified_corrective_actions with finding_id, legal source &amp; provision, affected SOP section, risk rationale, responsible SME role, internal deadline, verified statutory deadline (null if unverified), required evidence, and reviewer closure history (OPEN -> IN_PROGRESS -> PENDING_CLOSURE_REVIEW -> CLOSED)."],
        ["Anti-Contamination Guards", "validate_source_relationships() and filter_cross_source_text() reject foreign-domain references (e.g., NBR VAT SRO text inside a Labour Act card) and isolate DEMO / HYPOTHETICAL records."],
    ]
    story.append(styled_table(["Pillar", "Implementation &amp; Rules"], p14_rows, [128, CONTENT_W - 128], st))

    # ======================================================================
    # SECTION 6: 5-AGENT RAG COMPLIANCE BENCHMARKING PIPELINE
    # ======================================================================
    story.append(section_header("06", "5-Agent RAG Compliance Benchmarking Pipeline", st))
    story.append(
        Paragraph(
            "When a user runs an audit on an uploaded SOP via <font name='Courier'>/api/analyze</font> or streaming "
            "<font name='Courier'>/api/analyze/stream</font> (SSE), LexGOV AI executes a five-stage pipeline "
            "implemented across <font name='Courier'>agents.py</font>, <font name='Courier'>pipeline.py</font>, and <font name='Courier'>legal_integrity.py</font>:",
            st["body"],
        )
    )
    ag_rows = [
        ["01", "Watcher", "SHA-256 + line diff of regulation versions; Gemini summarizes changes and extracts testable obligations (cached per version hash + model)."],
        ["02", "Retriever", "Batches embeddings (gemini-embedding-001, batch=50, 429 retryDelay backoff) and queries ChromaDB for top-k matching SOP chunks."],
        ["03", "Impact Analyzer", "Structured JSON evaluation comparing obligations to retrieved SOP chunks (gap, conflict, outdated_reference), impact score (0-100), and urgency."],
        ["04", "Action Plan / Redliner", "Drafts replacement SOP clauses with semantic conflict validation (duplicate clauses, contradictions, missing definitions, inconsistent deadlines, conflicting authority)."],
        ["05", "Critic / Verifier", "100% deterministic (NO LLM). RapidFuzz verifies every quoted span against source text, outputs multi-dimensional confidence breakdown (source verification, citation accuracy, applicability, interpretation, evidence completeness), and flags items below review threshold (0.75)."],
    ]
    story.append(styled_table(["#", "Agent", "Role &amp; Guarantees"], ag_rows, [26, 108, CONTENT_W - 134], st))
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            "<b>Audit Report Output:</b> Exported Markdown reports (<font name='Courier'>/api/action-plans/{id}/report</font>) "
            "include a dedicated <b>LEGAL SOURCE VERIFICATION SUMMARY</b> separating verified references, partial references, "
            "unverified references, citation mismatches, outdated references, and pending human legal reviews.",
            st["body"],
        )
    )

    # ======================================================================
    # SECTION 7: COMPLETE REST API REFERENCE (ALL REGISTERED ENDPOINTS)
    # ======================================================================
    story.append(PageBreak())
    story.append(section_header("07", "Complete REST API Reference", st))
    story.append(
        Paragraph(
            f"All <b>{len(endpoints)} registered HTTP endpoints</b> extracted directly from "
            "<font name='Courier'>create_app().openapi()['paths']</font> and served by FastAPI on port "
            "<font name='Courier'>8000</font>. In local development, <font name='Courier'>frontend/next.config.ts</font> "
            "proxies <font name='Courier'>/api/*</font> and <font name='Courier'>/l/*</font> to "
            "<font name='Courier'>http://127.0.0.1:8000</font> (with a 300s proxy timeout for large PDF ingestion).",
            st["body"],
        )
    )
    all_api_rows = [
        [
            xml_escape(m),
            xml_escape(path),
            xml_escape(grp),
            xml_escape(desc) if desc else "--",
        ]
        for m, path, grp, desc in endpoints
    ]
    story.append(
        styled_table(
            ["Method", "Endpoint Path", "Group", "Purpose / Summary"],
            all_api_rows,
            [40, 224, 78, CONTENT_W - 342],
            st,
            mono_cols={1},
        )
    )

    # ======================================================================
    # SECTION 8: FRONTEND APPLICATION ARCHITECTURE & ROUTE MAP
    # ======================================================================
    story.append(PageBreak())
    story.append(section_header("08", "Frontend Application Architecture &amp; Route Map", st))
    story.append(
        Paragraph(
            "LexGOV AI uses a <b>Public Browse + Login-to-Use</b> access model enforced by Next.js 16 "
            "<font name='Courier'>frontend/src/proxy.ts</font>. Visitors may freely browse <font name='Courier'>/</font> "
            "and <font name='Courier'>/pricing</font>; all operational routes redirect unauthenticated users to "
            "<font name='Courier'>/login?next=...</font>. The UI follows a calm Deep Teal (<font name='Courier'>#0D6E6E</font>) "
            "and soft mint (<font name='Courier'>#E8F5F4</font>) palette, 4px/8px spacing grid, monochromatic Lucide icons, "
            "and WCAG AA contrast with custom scales-of-justice branding (<font name='Courier'>BrandLogo.tsx</font>, SVG/ICO favicons).",
            st["body"],
        )
    )
    rt_rows = [
        ["/", "Public Browse", "Home overview / landing workspace with floating pill Navbar &amp; Footer."],
        ["/pricing", "Public Browse", "4-tier pricing cards &amp; full 23-capability comparison matrix."],
        ["/login, /signup", "Public", "Split-screen AuthSplitShell sign-in &amp; account creation pages."],
        ["/upload", "Protected", "SOP ingestion wizard (PDF/TXT), company profile reuse/resolution, Start Fresh mode."],
        ["/analysis", "Protected", "Real-time SSE execution view for the 5-Agent RAG pipeline."],
        ["/action-plan/[id]", "Protected", "Compliance Audit Report, LCS redline viewer, confidence breakdown, export."],
        ["/regulations", "Protected", "Regulation watcher, version diffs &amp; amendment tracking."],
        ["/monitoring", "Protected", "6-tab Impact Center: Acquired Docs, Extracted Provisions, Pending Review, Verified Legal, Official Sources, Demo/Test Data."],
        ["/monitoring/[sourceId]", "Protected", "15-section Regulatory Intelligence &amp; Compliance Impact dossier."],
        ["/monitoring/review/[provisionId]", "Protected", "Side-by-side Legal Review Workspace (iframe PDF/HTML + 3-check gate + 10-step chain)."],
        ["/laws, /laws/[id], /diff, /coverage", "Protected", "Bangladesh Legal Library search, statute reader, diffs &amp; source coverage."],
        ["/assistant", "Protected", "AI Compliance Assistant (reachable via AppsMenu)."],
        ["/news, /notifications, /alerts", "Protected", "Regulatory news feed, notification center, multi-channel alert center."],
        ["/account", "Protected", "Workspace info, active plan, fixed UsageMeter progress bars, renewal controls."],
        ["/team, /support", "Protected", "Member invites/roles &amp; priority support tickets."],
        ["/settings/alert-routing", "Protected", "Quiet hours, compliance owners, SMS/WhatsApp/email channel config."],
        ["/settings/api-keys, /notifications", "Protected", "Programmatic API key management &amp; personal notification prefs."],
        ["/admin, /admin/laws", "Admin", "Platform user management &amp; law source ingestion/review console."],
    ]
    story.append(styled_table(["Route(s)", "Access", "Description"], rt_rows, [160, 68, CONTENT_W - 228], st, mono_cols={0}))

    # ======================================================================
    # SECTION 9: SUBSCRIPTIONS, QUOTAS, SECURITY & AUDIT CONTROLS
    # ======================================================================
    story.append(section_header("09", "Subscriptions, Quotas, Security &amp; Audit Controls", st))
    plan_rows = [
        ["Free", "BDT 0 / mo", "Start Fresh questionnaire, curated news, general guidance; immediate history only."],
        ["Starter", "BDT 999 / mo", "10 detailed analyses/mo, 5 SOP docs, checklist, basic reports, 30-day retention."],
        ["Growth", "BDT 2,999 / mo", "50 detailed analyses/mo, 25 SOP docs, policy rewrites, crawler, 365-day retention."],
        ["Professional", "BDT 7,999 / mo", "200 detailed analyses/mo, 100 SOP docs, advanced scoring, 1,095-day retention, priority support."],
    ]
    story.append(styled_table(["Plan", "Monthly Price", "Core Quotas &amp; Capabilities"], plan_rows, [85, 88, CONTENT_W - 173], st))
    story.append(Spacer(1, 5))
    story.append(
        Paragraph(
            "Entitlements are enforced <b>server-side fail-closed</b> via <font name='Courier'>require_capability()</font>. "
            "Metered usage uses transactional <font name='Courier'>reserve() -&gt; commit() / release()</font> idempotency keys "
            "returning <font name='Courier'>HTTP 429</font> upon quota exhaustion.",
            st["body"],
        )
    )

    story.append(Paragraph("Security &amp; Compliance Controls", st["h2"]))
    for item in [
        "<b>Strict TLS &amp; SSRF Protection:</b> Outbound government fetches validate host/IP against private ranges (<font name='Courier'>validate_url_ssrf()</font>) and enforce full certificate verification.",
        "<b>Path Traversal Guard:</b> <font name='Courier'>GET /api/monitoring/acquired-documents/{id}/file</font> resolves paths and verifies they remain strictly inside <font name='Courier'>storage_dir/gov_documents/</font>.",
        "<b>CSRF &amp; Session Hardening:</b> Origin-validation middleware, HTTP-only session cookies, salted PBKDF2 passwords, optional Supabase JWT verification, and hashed API keys.",
        "<b>Workspace IDOR Isolation:</b> Every read/write enforces <font name='Courier'>workspace_id</font> ownership checks (covered by automated tests).",
        "<b>Secrets Hygiene:</b> API keys and gateway tokens live only in gitignored <font name='Courier'>backend/.env</font> and are never echoed in logs, API responses, or documentation.",
    ]:
        story.append(bullet(item, st))

    # ======================================================================
    # SECTION 10: SETUP, OPERATIONS, CLI, WORKER & TESTING
    # ======================================================================
    story.append(section_header("10", "Setup, Operations, CLI, Worker &amp; Testing", st))
    story.append(Paragraph("Local Startup Commands (Windows PowerShell)", st["h2"]))
    cmds = (
        "# 1. Backend API (http://127.0.0.1:8000)\n"
        "cd d:\\Downlods\\lexgovai-main\\lexgovai-main\\backend\n"
        ".\\.venv\\Scripts\\python.exe -m uvicorn app.main:create_app --factory --port 8000\n\n"
        "# 2. Transactional Background Worker (daemon or --once)\n"
        "cd d:\\Downlods\\lexgovai-main\\lexgovai-main\\backend\n"
        ".\\.venv\\Scripts\\python.exe -m app.worker\n\n"
        "# 3. Frontend Dev Server (http://127.0.0.1:3000) -- use --webpack to prevent Turbopack .next bloat\n"
        "cd d:\\Downlods\\lexgovai-main\\lexgovai-main\\frontend\n"
        "npx.cmd next dev --webpack"
    )
    story.append(code_box(cmds, st))

    story.append(Paragraph("Environment Variable Reference (backend/.env.example -- names only)", st["h2"]))
    env_rows = [
        ["GEMINI_API_KEY, GEMINI_MODEL, GEMINI_EMBEDDING_MODEL, GEMINI_EMBEDDING_DIMENSIONS", "Core Gemini LLM &amp; vector embedding configuration."],
        ["CORS_ORIGINS, RETRIEVAL_TOP_K, REVIEW_THRESHOLD, STORAGE_DIR", "API origins, RAG top-k, Critic confidence cutoff (0.75), storage path."],
        ["SUPABASE_URL, SUPABASE_JWT_SECRET, SUPABASE_SERVICE_ROLE_KEY", "Optional Supabase authentication integration."],
        ["SMS_PROVIDER, SSL_SMS_API_TOKEN, SSL_SMS_SID, SSL_SMS_API_URL, SMS_API_*", "Bangladesh SMS gateway (falls back to mock sandbox if unset)."],
        ["WHATSAPP_PHONE_NUMBER_ID, WHATSAPP_TOKEN, WHATSAPP_APP_SECRET, WHATSAPP_VERIFY_TOKEN", "Meta WhatsApp Business Cloud API credentials."],
        ["SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, FROM_EMAIL", "Email delivery (SMTP / Resend / SES / Brevo)."],
        ["ENABLE_TELEGRAM_ALERTS, TELEGRAM_BOT_TOKEN, ENABLE_SLACK_ALERTS, SLACK_WEBHOOK_URL, VAPID_*", "Optional Telegram, Slack, and Web Push channels."],
    ]
    story.append(styled_table(["Environment Variable(s)", "Purpose"], env_rows, [255, CONTENT_W - 255], st, mono_cols={0}))

    story.append(Paragraph("Management CLI (python -m app.cli)", st["h2"]))
    cli_cmds = (
        "python -m app.cli create-user <email> <password> [--plan starter] [--name 'Name']\n"
        "python -m app.cli set-plan <workspace_id_or_email> <free|starter|growth|professional>\n"
        "python -m app.cli purge-expired"
    )
    story.append(code_box(cli_cmds, st))

    story.append(Paragraph("Automated Test Suite Inventory (backend/tests/ -- 18 Modules)", st["h2"]))
    test_rows = [
        ["test_phase14_verified_intelligence.py", "Full 8-step acceptance test on real preserved Labour Act Section 46 HTML (isolated temp DB)."],
        ["test_real_doc_intelligence.py", "3 bilingual E2E tests (real NBR VAT_SRO-148.pdf, Labour Act Sec 46, SRO-404 EN PDF, portal index)."],
        ["test_impact_center.py", "11 regression tests: demo quarantine, cross-source anti-contamination, portal index, citations, SOP mapping."],
        ["test_gov_connectors.py", "9 tests: 7 connectors, PDF extraction, scanned OCR flagging, UTF-16BE, SHA-256 dedupe, TLS errors, isolation."],
        ["test_source_monitoring.py", "15 tests: URL mismatch rejection (Constitution/Palli Unnayan), HTTP/PDF errors, noise filter, retries, dead-letter."],
        ["test_legal_integrity.py", "12 tests: fake SRO, wrong clause, unsupported deadline/penalty, outdated law, redline contradictions."],
        ["test_subscriptions.py &amp; test_legal_library_models.py", "16 tests: plan drift, capability matrix, 429 quota, concurrency, IDOR, retention, V1-V13 migrations, FTS5."],
        ["Additional Suites", "test_alert_center.py, test_api.py, test_auth_wall.py, test_crawler.py, test_legal_library_api.py, test_legal_library_pipeline.py, test_ocr.py, test_password_reset.py, test_phase2_slices.py, test_starter.py."],
    ]
    story.append(styled_table(["Test Module", "Coverage"], test_rows, [195, CONTENT_W - 195], st, mono_cols={0}))
    story.append(Spacer(1, 5))
    story.append(
        Paragraph(
            "<b>Latest Verified Run:</b> Combined Phase 14 + Real Doc + Impact Center + Gov Connectors + Legal Library + "
            "Subscriptions suite: <b>40 passed, 0 failed</b>. Frontend ESLint on monitoring &amp; review workspace files: "
            "<b>0 errors, 0 warnings</b>.",
            st["body"],
        )
    )

    # ======================================================================
    # SECTION 11: KNOWN LIMITATIONS & RECOMMENDED ROADMAP
    # ======================================================================
    story.append(section_header("11", "Known Limitations &amp; Recommended Roadmap", st))
    lim_rows = [
        ["Incomplete Gov TLS Chains", "dife.gov.bd, doe.gov.bd, and fireservice.gov.bd fail strict TLS verification (CERTIFICATE_VERIFY_FAILED). Keep verify=True; ingest only once portals publish complete intermediate CA chains or verified CA bundles are explicitly provisioned."],
        ["Human Legal Review Backlog", "All 57 real extracted provisions currently sit in pending_review (verified=0) by design. Legal reviewers must inspect original preserved files inside /monitoring/review/[provisionId] before publishing into Verified Legal Requirements."],
        ["Bangla OCR &amp; Legacy Font Artifacts", "pypdf extracts embedded text layers only; scanned image-only PDFs are flagged PARTIAL / needs_ocr=True. Legacy Bijoy/ANSI Bangla PDFs (e.g., VAT_SRO-148.pdf) can show ligature artifacts and require human review."],
        ["Dynamic Portal HTML Tokens", "Sites like gazettes.dpp.gov.bd inject dynamic tokens causing raw SHA-256 changes on identical legal content. Substantive-text diffing should suppress token noise."],
        ["Periodic vs Real-Time Polling", "Monitoring is scheduled via the worker queue or manual 'Sync Now' / 'Check Now' triggers -- never claim real-time streaming surveillance."],
        ["Deep Link Discovery Expansion", "Extend automated discovery for bdcode.gov.bd individual enactments and gazettes.dpp.gov.bd monthly/daily PDF gazettes."],
        ["Headless Browser Automation", "Playwright is currently optional and not installed; JavaScript-heavy portals require either API/HTML endpoints or adding Playwright if permitted."],
    ]
    story.append(styled_table(["Area / Limitation", "Current Status &amp; Recommended Next Step"], lim_rows, [145, CONTENT_W - 145], st))
    story.append(Spacer(1, 14))
    story.append(
        callout_box(
            "END OF DOCUMENTATION",
            "This PDF was generated programmatically from the verified LexGOV AI repository (Schema V13 / Phase 14) "
            "using ReportLab 5.2.0. To regenerate after future schema or architecture changes, run: "
            "<font name='Courier'>backend\\.venv\\Scripts\\python.exe backend\\scripts\\generate_project_docs_pdf.py</font>.",
            st,
        )
    )
    return story


def main() -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    styles = build_styles()
    doc = SimpleDocTemplate(
        str(OUTPUT_PATH),
        pagesize=A4,
        leftMargin=MARGIN_X,
        rightMargin=MARGIN_X,
        topMargin=MARGIN_TOP,
        bottomMargin=MARGIN_BOTTOM,
        title="LexGOV AI — Full Technical & Product Documentation",
        author="LexGOV AI Engineering",
        subject="Architecture, Schema V13, Gov Connectors, Phase 14 Verified Legal Intelligence, API & Operations",
    )
    endpoints = collect_all_endpoints()
    story = build_story(styles, endpoints)
    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"Generated: {OUTPUT_PATH} ({OUTPUT_PATH.stat().st_size} bytes, {len(endpoints)} endpoints)")


if __name__ == "__main__":
    main()
