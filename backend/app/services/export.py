"""STIX 2.1 / CSV / PDF export."""

import csv
import io
import json
from datetime import UTC, datetime
from pathlib import Path

from app.models.indicators import Indicator

REPORTS_DIR = Path("reports")


def _pattern(indicator: Indicator) -> str | None:
    value = indicator.value.replace("\\", "\\\\").replace("'", "\\'")
    if indicator.type == "ip":
        return f"[ipv4-addr:value = '{value}']"
    if indicator.type == "domain":
        return f"[domain-name:value = '{value}']"
    if indicator.type == "url":
        return f"[url:value = '{value}']"
    if indicator.type == "email":
        return f"[email-addr:value = '{value}']"
    if indicator.type == "hash":
        algorithm = "SHA-256" if len(value) == 64 else "SHA-1" if len(value) == 40 else "MD5"
        return f"[file:hashes.'{algorithm}' = '{value}']"
    return None


def indicators_to_stix(indicators: list[Indicator]) -> dict:
    import stix2

    objects = []
    for indicator in indicators[:500]:
        if indicator.type == "cve":
            objects.append(stix2.Vulnerability(name=indicator.value))
            continue
        pattern = _pattern(indicator)
        if not pattern:
            continue
        objects.append(
            stix2.Indicator(
                name=f"ThreatLens: {indicator.type} {indicator.value}"[:200],
                pattern=pattern,
                pattern_type="stix",
                valid_from=indicator.first_seen or datetime.now(UTC),
                confidence=int(indicator.confidence or 0),
                labels=[indicator.type],
                description=indicator.description or "",
            )
        )
    return json.loads(stix2.Bundle(*objects).serialize())


def indicators_to_csv(indicators: list[Indicator]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "id",
            "value",
            "type",
            "severity_score",
            "confidence",
            "first_seen",
            "last_seen",
            "tags",
            "sources",
            "description",
        ]
    )
    for indicator in indicators:
        writer.writerow(
            [
                indicator.id,
                indicator.value,
                indicator.type,
                indicator.severity_score,
                indicator.confidence,
                indicator.first_seen,
                indicator.last_seen,
                ";".join(t.name for t in indicator.tags),
                ";".join(s.source_name for s in indicator.sources),
                indicator.description or "",
            ]
        )
    return buffer.getvalue()


def generate_pdf(
    path: str | Path,
    title: str,
    rows: list[list[str]],
    summary: list[str] | None = None,
) -> str:
    """Render a simple paginated PDF report with reportlab."""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    page_width, page_height = A4
    pdf = canvas.Canvas(str(path), pagesize=A4)

    def new_page() -> float:
        y = page_height - 40
        pdf.setFont("Helvetica-Bold", 16)
        pdf.drawString(40, y, title[:80])
        y -= 18
        pdf.setFont("Helvetica", 8)
        pdf.drawString(40, y, f"Generated {datetime.now(UTC):%Y-%m-%d %H:%M UTC} · ThreatLens")
        return y - 20

    y = new_page()
    if summary:
        pdf.setFont("Helvetica", 10)
        for line in summary:
            pdf.drawString(40, y, line[:110])
            y -= 13
        y -= 8

    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawString(40, y, "Indicator")
    pdf.drawString(360, y, "Type")
    pdf.drawString(410, y, "Score")
    pdf.drawString(460, y, "Confidence")
    y -= 12
    pdf.setFont("Helvetica", 8)
    for row in rows:
        if y < 60:
            pdf.showPage()
            y = new_page()
            pdf.setFont("Helvetica", 8)
        cells = [str(c)[:60] for c in row]
        for x, cell in zip((40, 360, 410, 460), cells, strict=False):
            pdf.drawString(x, y, cell)
        y -= 12
    pdf.save()
    return str(path)


def report_path(name: str) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in name)[:60]
    return REPORTS_DIR / f"{safe}-{datetime.now(UTC):%Y%m%d%H%M%S}.pdf"
