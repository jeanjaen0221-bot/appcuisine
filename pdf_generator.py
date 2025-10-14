def _safe_cell(pdf: FPDF, w, h, txt, *args, **kwargs):
    try:
        pdf.cell(w, h, _safe_text(txt), *args, **kwargs)
    except Exception:
        # fallback: hard truncate and try ascii only
        cleaned = _safe_text(txt)[:100]
        cleaned = cleaned.encode('ascii', 'ignore').decode('ascii')
        pdf.cell(w, h, cleaned, *args, **kwargs)


def _safe_multi_cell(pdf: FPDF, w, h, txt, *args, **kwargs):
    try:
        pdf.multi_cell(w, h, _safe_text(txt), *args, **kwargs)
    except Exception:
        cleaned = _safe_text(txt)
        # aggressive split every 8 chars for safety
        parts = [cleaned[i:i+8] for i in range(0, len(cleaned), 8)]
        for i, part in enumerate(parts):
            pdf.multi_cell(w, h, part, *args, **kwargs)
from fpdf import FPDF, HTMLMixin
from typing import List, Optional
from parser import Reservation, Item


class CuisinePDF(FPDF, HTMLMixin):
    def header(self):
        # Custom header can be left empty for clean output
        pass


def load_fonts(pdf: FPDF):
    pdf.add_font('DejaVu', '', 'fonts/DejaVuSans.ttf', uni=True)
    pdf.add_font('DejaVu', 'B', 'fonts/DejaVuSans-Bold.ttf', uni=True)


def _sanitize(text: str) -> str:
    if not text:
        return ""
    t = str(text)
    # normalize odd characters from OCR
    t = t.replace("\u00A0", " ")  # nbsp -> space
    t = t.replace("—", " - ").replace("–", " - ")
    t = t.replace("|", " | ").replace("_", "_")
    return " ".join(t.split())


def _safe_text(text: str, max_token_len: int = 10) -> str:
    """Prevent fpdf2 error 'Not enough horizontal space to render a single character'
    by inserting soft breaks (spaces) into extremely long tokens and normalizing whitespace.
    """
    if not text:
        return ""
    # Sanitize and normalize whitespace
    t = _sanitize(text)
    parts = t.split(" ")
    fixed: list[str] = []
    for p in parts:
        if len(p) > max_token_len:
            # insert spaces every 30 chars to allow wrapping
            chunks = [p[i:i+30] for i in range(0, len(p), 30)]
            fixed.append(" ".join(chunks))
        else:
            fixed.append(p)
    return " ".join(fixed)


def _write_title(pdf: CuisinePDF, title: str):
    pdf.set_font("DejaVu", "B", 16)  # Using DejaVu Sans
    # Use multi_cell to allow wrapping even for long titles
    _safe_multi_cell(pdf, 0, 10, title)


def _write_separator(pdf: CuisinePDF):
    pdf.set_draw_color(180, 180, 180)
    pdf.ln(2)
    pdf.cell(0, 0, "", ln=True)
    y = pdf.get_y()
    x1 = pdf.l_margin
    x2 = pdf.w - pdf.r_margin
    pdf.line(x1, y, x2, y)
    pdf.ln(4)


def _write_h3(pdf: CuisinePDF, text: str):
    pdf.set_font("DejaVu", "B", 13)
    _safe_multi_cell(pdf, 0, 7, text)


def _write_small(pdf: CuisinePDF, text: str):
    pdf.set_font("DejaVu", "", 10)
    _safe_multi_cell(pdf, 0, 6, text)


def _write_bullet_items(pdf: CuisinePDF, label: str, items: List[Item]):
    pdf.set_font("DejaVu", "B", 12)
    _safe_cell(pdf, 0, 7, f"- {label}", ln=True)
    pdf.set_font("DejaVu", "", 12)
    if items:
        for it in items:
            # Use 'x' instead of '×' for core font compatibility
            line = f"  - {it.qty}x {_safe_text(it.name)}"
            _safe_multi_cell(pdf, 0, 6, line)
    else:
        _safe_multi_cell(pdf, 0, 6, "  - Menu non précisé")


def build_pdf(reservations: List[Reservation], header_date: Optional[str]) -> bytes:
    print("Generating PDF for reservations:", reservations)
    pdf = CuisinePDF(orientation="P", unit="mm", format="A4")
    load_fonts(pdf)
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_margins(15, 15, 15)

    date_str = header_date if header_date else "NON PRÉCISÉE"

    # Title
    _write_title(pdf, f"FICHE CUISINE – {date_str}")
    _write_separator(pdf)

    for r in reservations:
        people_part = f"{r.people_total} personnes" if r.people_total else "Nombre non précisé"
        if r.people_breakdown:
            people_part = f"{r.people_total} personnes {r.people_breakdown}"
        title = f"{_safe_text(r.name)} – {people_part}"
        _write_h3(pdf, title)
        if r.arrival_time:
            _write_small(pdf, f"[Heure d’arrivée : {r.arrival_time}]")
        if getattr(r, "comment", None):
            _write_small(pdf, f"[Note : {r.comment}]")

        if r.sandwiches_brought:
            pdf.set_font("DejaVu", "", 12)
            pdf.multi_cell(0, 6, "- Aucun plat à préparer (sandwichs apportés)")

        _write_bullet_items(pdf, "Entrées :", r.entries)
        _write_bullet_items(pdf, "Plats :", r.mains)
        _write_bullet_items(pdf, "Desserts :", r.desserts)

        drinks_line = r.drinks if r.drinks else "Menu non précisé"
        if r.softs_only_count:
            drinks_line = f"{drinks_line} | {r.softs_only_count} softs" if r.drinks else f"{r.softs_only_count} softs"
        pdf.set_font("DejaVu", "B", 12)
        _safe_cell(pdf, 0, 7, "- Boissons :", ln=True)
        pdf.set_font("DejaVu", "", 12)
        _safe_multi_cell(pdf, 0, 6, f"  - {drinks_line}")

        _write_separator(pdf)

    # Follow-up table
    pdf.set_font("DejaVu", "B", 12)
    pdf.cell(0, 7, "Cases de suivi (par service)", ln=True)
    pdf.set_font("DejaVu", "", 11)

    # Simple table
    col_titles = ["Groupe", "Entrée prête", "Plat prêt", "Service terminé"]
    col_widths = [70, 35, 35, 40]

    # Header row (safe text) — use multi_cell for the first column if needed
    for i, title in enumerate(col_titles):
        _safe_cell(pdf, col_widths[i], 8, title, border=1, align="C")
    pdf.ln()

    for r in reservations:
        name_cell = _safe_text(r.name)[:70]
        # Always use ASCII checkbox to avoid glyph width issues
        checkbox = "[ ]"
        _safe_cell(pdf, col_widths[0], 8, name_cell, border=1)
        _safe_cell(pdf, col_widths[1], 8, checkbox, border=1, align="C")
        _safe_cell(pdf, col_widths[2], 8, checkbox, border=1, align="C")
        _safe_cell(pdf, col_widths[3], 8, checkbox, border=1, align="C")
        pdf.ln()

    return bytes(pdf.output(dest="S"))
