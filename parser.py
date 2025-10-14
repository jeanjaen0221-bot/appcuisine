import re
from dataclasses import dataclass, field
from typing import List, Optional, Tuple
from datetime import datetime


@dataclass
class Item:
    qty: int
    name: str


@dataclass
class Reservation:
    name: str = "Non précisé"
    people_total: Optional[int] = None
    people_breakdown: Optional[str] = None  # e.g. "(60 enfants + 8 adultes)"
    arrival_time: Optional[str] = None      # formatted as "HHhMM" or "HHh"
    entries: List[Item] = field(default_factory=list)
    mains: List[Item] = field(default_factory=list)
    desserts: List[Item] = field(default_factory=list)
    drinks: Optional[str] = None
    sandwiches_brought: bool = False
    softs_only_count: Optional[int] = None  # computed if "1 soft par personne" or similar
    comment: Optional[str] = None


# --- Helpers ---
RE_BLOCK_SPLIT = re.compile(r"(?:\n\s*\n|^\s*---\s*$)", re.MULTILINE)
RE_PRICE = re.compile(r"\b\d+[\.,]?\d*\s*€")
RE_COUNT = re.compile(r"(\d+)[x×]", re.IGNORECASE)
RE_ITEM = re.compile(r"\s*(\d+)\s*[x×]\s*(.+?)\s*$", re.IGNORECASE)
RE_TIME = re.compile(r"(\b\d{1,2})\s*[hH:\.]\s*(\d{2})?\b")
RE_PERSONNES = re.compile(r"(\d+)\s*personne", re.IGNORECASE)
RE_CHILD_ADULT = re.compile(r"(\d+)\s*enfants?\s*\+\s*(\d+)\s*adultes?", re.IGNORECASE)
RE_SOFT_PAR_PERSONNE = re.compile(r"(\d+)\s*soft\s*par\s*personne", re.IGNORECASE)
RE_COMMENT = re.compile(r"Note sur la réservation:\s*(.*)", re.IGNORECASE)
RE_PAX = re.compile(r"(\d+)\s*Pax", re.IGNORECASE)


def _clean_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = RE_PRICE.sub("", text)
    return text.strip()


def _split_blocks(text: str) -> List[str]:
    # Split by blank lines or lines with only ---
    parts: List[str] = []
    current: List[str] = []
    for line in text.splitlines():
        if line.strip() == "---" or line.strip() == "":
            if current:
                parts.append("\n".join(current).strip())
                current = []
        else:
            current.append(line)
    if current:
        parts.append("\n".join(current).strip())
    return [p for p in parts if p]


def _parse_people(line: str) -> Tuple[Optional[int], Optional[str]]:
    # Try children + adults first
    m = RE_CHILD_ADULT.search(line)
    if m:
        enfants = int(m.group(1))
        adultes = int(m.group(2))
        total = enfants + adultes
        return total, f"({enfants} enfants + {adultes} adultes)"
    # Try total personnes
    m = RE_PERSONNES.search(line)
    if m:
        return int(m.group(1)), None
    return None, None


def _parse_arrival(line: str) -> Optional[str]:
    # Look for a time like 19h30 or 19:30
    m = RE_TIME.search(line)
    if not m:
        return None
    hh = int(m.group(1))
    mm = m.group(2)
    if mm is None:
        return f"{hh:02d}h"
    try:
        mm_int = int(mm)
    except ValueError:
        mm_int = 0
    return f"{hh:02d}h{mm_int:02d}"


def _parse_items(line: str) -> List[Item]:
    # Split by commas and parse each like '14x soupe du jour'
    items: List[Item] = []
    for part in re.split(r",|;", line):
        m = RE_ITEM.match(part.strip())
        if m:
            qty = int(m.group(1))
            name = m.group(2).strip()
            # Normalize spacing like 'potiron / radicchio'
            name = re.sub(r"\s*/\s*", " / ", name)
            # Capitalize first letter of each word minimally
            if name:
                name = name[0].upper() + name[1:]
            items.append(Item(qty=qty, name=name))
    return items


def _line_starts_with(line: str, keywords: List[str]) -> Optional[str]:
    for k in keywords:
        if line.lower().startswith(k):
            return k
    return None


def parse_block(block: str) -> Reservation:
    res = Reservation()
    lines = [l.strip() for l in block.splitlines() if l.strip()]

    # Heuristics: first line often contains client name if it looks like a name
    if lines:
        first = lines[0]
        if re.search(r"[a-zA-ZÀ-ÖØ-öø-ÿ]", first) and not RE_PERSONNES.search(first.lower()):
            # Remove leading 'client :'
            name = re.sub(r"^client\s*:\s*", "", first, flags=re.IGNORECASE).strip()
            res.name = name if name else res.name

    # Scan lines for information
    for ln in lines:
        low = ln.lower()
        # People
        total, breakdown = _parse_people(ln)
        if total is not None:
            res.people_total = total
            res.people_breakdown = breakdown
        # Pax
        m_pax = RE_PAX.search(ln)
        if m_pax:
            res.people_total = int(m_pax.group(1))
        # Arrival
        if any(w in low for w in ["arrivée", "arrivee", "heure", "rdv", "rendez-vous", "arrival"]):
            at = _parse_arrival(ln)
            if at:
                res.arrival_time = at
        # Comments
        m_comment = RE_COMMENT.search(ln)
        if m_comment:
            res.comment = m_comment.group(1).strip()
        # Sandwiches brought
        if "apportent leurs sandwich" in low or "apportent son sandwich" in low or "apporte son sandwich" in low:
            res.sandwiches_brought = True
        # Softs only
        msoft = RE_SOFT_PAR_PERSONNE.search(low)
        if msoft and res.people_total:
            per = int(msoft.group(1))
            res.softs_only_count = per * res.people_total

        # Courses headers
        header = _line_starts_with(low, ["entrées", "entrees", "plats", "desserts", "boissons"])
        if header:
            # Extract the rest after ':'
            parts = ln.split(":", 1)
            content = parts[1] if len(parts) > 1 else ""
            items = _parse_items(content)
            if header in ("entrées", "entrees"):
                res.entries.extend(items)
            elif header == "plats":
                res.mains.extend(items)
            elif header == "desserts":
                res.desserts.extend(items)
            elif header == "boissons":
                res.drinks = content.strip() if content.strip() else res.drinks

        # Name fallback
        if res.name == "Non précisé":
            if ln.lower().startswith("client"):
                res.name = re.sub(r"^client\s*:\s*", "", ln, flags=re.IGNORECASE).strip()
            elif re.match(r"^[A-ZÀ-ÖØ-Þ][^:]+$", ln) and not RE_PERSONNES.search(ln):
                res.name = ln.strip()

    # Derive drinks from keywords
    if not res.drinks:
        if "soft uniquement" in block.lower():
            res.drinks = "Soft uniquement"
        elif "sans alcool" in block.lower():
            res.drinks = "Formule sans alcool"

    # If sandwiches brought, clear courses
    if res.sandwiches_brought:
        res.entries.clear()
        res.mains.clear()
        res.desserts.clear()

    return res


def parse_raw_input(raw_text: str):
    text = _clean_text(raw_text)
    print("Cleaned Text:", text)
    # Try to detect a date on top like 2025-10-14 or 14/10/2025
    header_date: Optional[str] = None
    date_patterns = [
        re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b"),
        re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b"),
    ]
    head_lines = text.splitlines()[:3]
    for l in head_lines:
        for pat in date_patterns:
            m = pat.search(l)
            if m:
                try:
                    if pat.pattern.startswith("\\b(\\d{4})-"):
                        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
                    else:
                        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
                    dt = datetime(y, mo, d)
                    header_date = dt.strftime("%d/%m/%Y")
                    break
                except Exception:
                    pass
        if header_date:
            break

    blocks = _split_blocks(text)
    reservations: List[Reservation] = [parse_block(b) for b in blocks]
    # Remove empty ones (no name and no people and no items)
    filtered = []
    for r in reservations:
        if r.name != "Non précisé" or r.people_total or r.entries or r.mains or r.desserts or r.drinks:
            filtered.append(r)
    if not filtered and text:
        # Single block fallback
        filtered = [parse_block(text)]
    return filtered, header_date


def _format_items(items: List[Item], use_times_symbol: bool = True) -> List[str]:
    lines: List[str] = []
    times = "×" if use_times_symbol else "x"
    for it in items:
        lines.append(f"  - {it.qty}{times} {it.name}")
    return lines


def parse_reservations_to_text(reservations: List[Reservation], header_date: Optional[str]) -> str:
    date_str = header_date if header_date else "NON PRÉCISÉE"
    out: List[str] = []
    out.append(f"## FICHE CUISINE – {date_str}")
    out.append("")
    out.append("---")
    out.append("")
    for r in reservations:
        people_part = f"{r.people_total} personnes" if r.people_total else "Nombre non précisé"
        if r.people_breakdown:
            people_part = f"{r.people_total} personnes {r.people_breakdown}"
        out.append(f"### {r.name} – {people_part}")
        if r.arrival_time:
            out.append(f"[Heure d’arrivée : {r.arrival_time}]")
        if r.comment:
            out.append(f"[Note : {r.comment}]")
        # Sandwiches brought
        if r.sandwiches_brought:
            out.append("- Aucun plat à préparer (sandwichs apportés)")
        # Entries
        out.append("- **Entrées :**  ")
        if r.entries:
            out.extend(_format_items(r.entries))
        else:
            out.append("  - Menu non précisé")
        # Mains
        out.append("- **Plats :**  ")
        if r.mains:
            out.extend(_format_items(r.mains))
        else:
            out.append("  - Menu non précisé")
        # Desserts
        out.append("- **Desserts :**  ")
        if r.desserts:
            out.extend(_format_items(r.desserts))
        else:
            out.append("  - Menu non précisé")
        # Drinks
        drinks_line = r.drinks if r.drinks else "Menu non précisé"
        if r.softs_only_count:
            drinks_line = f"{drinks_line} | {r.softs_only_count} softs" if r.drinks else f"{r.softs_only_count} softs"
        out.append(f"- **Boissons :** {drinks_line}")
        out.append("")
        out.append("---")
        out.append("")

    # Follow-up table
    out.append("### Cases de suivi (par service)")
    out.append("| Groupe | Entrée prête | Plat prêt | Service terminé |")
    out.append("|---------|---------------|------------|-----------------|")
    for r in reservations:
        out.append(f"| {r.name} | ☐ | ☐ | ☐ |")

    return "\n".join(out)
