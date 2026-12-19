"""Comparison Synthesis Engine and Report Export Service (US 05, US 07, US 09, NFR 06).

Produces side by side tradeoff matrices, curated stack mappings, visual component
topologies, advisory notices, Markdown downloads, and pure Python valid PDF exports.
All output text strictly avoids hyphens.
"""

from typing import Any, Dict, List

from backend.config import ADVISORY_NOTICE
from backend.grounding import strip_hyphens


class ComparisonSynthesisEngine:
    """Single exit point that builds comparison matrices and stamps the advisory notice."""

    def __init__(self, advisory_text: str = ADVISORY_NOTICE) -> None:
        self.advisory_text = strip_hyphens(advisory_text)

    def build_tradeoff_matrix(self, candidates: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Construct uniform side by side comparison rows across all candidate options (US 05)."""
        criteria = [
            ("matchScore", "Predicted Fit Score"),
            ("scalability", "Scalability Profile"),
            ("latency", "Latency and Performance"),
            ("cost", "Infrastructure Cost"),
            ("operations", "Operational Overhead"),
            ("consistency", "Data Consistency Model"),
            ("primaryRisk", "Primary Architectural Risk"),
            ("citation", "Knowledge Base Citation"),
        ]
        rows: List[Dict[str, Any]] = []
        for key, label in criteria:
            values: List[str] = []
            for opt in candidates:
                if key == "matchScore":
                    values.append(f"{opt['matchScore']}% ({opt['confidence']} Confidence)")
                elif key == "citation":
                    c = opt["citation"]
                    values.append(f"{c['literatureSource']} (Reviewed {c['reviewDate']})")
                else:
                    values.append(opt["tradeoffs"].get(key, "Not specified"))
            rows.append({"criterion": label, "values": [strip_hyphens(v) for v in values]})

        return {
            "columns": [opt["styleName"] for opt in candidates],
            "rows": rows,
        }

    def synthesize_report(
        self,
        req: Dict[str, Any],
        llm_result: Dict[str, Any],
        follow_up_note: str = "",
    ) -> Dict[str, Any]:
        candidates = llm_result["candidates"]
        tradeoff_matrix = self.build_tradeoff_matrix(candidates)
        report = {
            "systemName": strip_hyphens(req["systemName"]),
            "domain": strip_hyphens(req["domain"]),
            "constraintsSummary": {
                "teamSize": req["teamSize"],
                "budget": req["budget"],
                "teamSkill": req["teamSkill"],
                "trafficPattern": req["trafficPattern"].replace("_", " "),
            },
            "qualityAttributes": req["qualityAttributes"],
            "functionalNeeds": strip_hyphens(req["functionalNeeds"]),
            "technicalConstraints": strip_hyphens(req.get("technicalConstraints", "")),
            "followUpHistory": [strip_hyphens(x) for x in req.get("followUpHistory", [])],
            "followUpNote": strip_hyphens(follow_up_note),
            "advisoryNotice": self.advisory_text,
            "candidates": candidates,
            "allRanked": llm_result["allRanked"],
            "tradeoffMatrix": tradeoff_matrix,
            "telemetry": {
                "providerUsed": strip_hyphens(llm_result["providerUsed"]),
                "promptVersion": strip_hyphens(llm_result["promptVersion"]),
                "cacheHit": llm_result["cacheHit"],
                "latencyMs": llm_result["latencyMs"],
                "fallbackMessage": strip_hyphens(llm_result.get("fallbackMessage", "")),
            },
        }
        return report


class ReportExportService:
    """Exports synthesized recommendation reports to Markdown (.md) and valid PDF (.pdf) without hyphens."""

    def export_markdown(self, rec_id: str, report: Dict[str, Any]) -> str:
        lines: List[str] = [
            f"# Architecture Recommendation Report: {report['systemName']}",
            "",
            f"**Report ID:** {rec_id.replace('-', '_')}",
            f"**Domain:** {report['domain']}",
            f"**Prompt Version:** {report['telemetry']['promptVersion']}",
            "",
            f"> **Advisory Notice:** {report['advisoryNotice']}",
            "",
            "## System Requirements and Constraints",
            f"* **Team Size:** {report['constraintsSummary']['teamSize']}",
            f"* **Budget Tier:** {report['constraintsSummary']['budget']}",
            f"* **Team Skill:** {report['constraintsSummary']['teamSkill']}",
            f"* **Traffic Pattern:** {report['constraintsSummary']['trafficPattern']}",
            f"* **Functional Needs:** {report['functionalNeeds']}",
        ]
        if report.get("technicalConstraints"):
            lines.append(f"* **Technical Constraints:** {report['technicalConstraints']}")
        if report.get("followUpHistory"):
            lines.append("* **Follow Up Refinements:** " + " | ".join(report["followUpHistory"]))

        lines.extend(["", "## Top Recommended Architectural Styles"])
        for idx, opt in enumerate(report["candidates"], start=1):
            lines.extend(
                [
                    "",
                    f"### Option {idx}: {opt['styleName']} ({opt['matchScore']}% Fit)",
                    f"* **Confidence:** {opt['confidence']}",
                    f"* **Rationale:** {opt['rationale']}",
                    f"* **Citation:** {opt['citation']['literatureSource']} (Reviewed {opt['citation']['reviewDate']})",
                    "* **Strengths:**",
                ]
            )
            for s in opt["strengths"]:
                lines.append(f"  * {s}")
            lines.append("* **Weaknesses:**")
            for w in opt["weaknesses"]:
                lines.append(f"  * {w}")
            lines.append("* **Curated Technology Stacks:**")
            for st in opt["curatedStacks"]:
                lines.append(
                    f"  * **{st['name']}:** Frontend {st['frontend']} | Backend {st['backend']} | "
                    f"Database {st['database']} | Infra {st['infra']} ({st['rationale']})"
                )

        lines.extend(["", "## Side by Side Tradeoff Matrix"])
        cols = report["tradeoffMatrix"]["columns"]
        for row in report["tradeoffMatrix"]["rows"]:
            lines.append(f"### {row['criterion']}")
            for col_name, val in zip(cols, row["values"]):
                lines.append(f"* **{col_name}:** {val}")

        return strip_hyphens("\n".join(lines))

    def _pdf_escape(self, text: str) -> str:
        safe = text.encode("latin-1", "replace").decode("latin-1")
        return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    def _wrap_lines(self, text: str, max_chars: int = 88) -> List[str]:
        wrapped: List[str] = []
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line:
                wrapped.append("")
                continue
            words = line.split()
            current = ""
            for word in words:
                candidate = f"{current} {word}".strip()
                if len(candidate) <= max_chars:
                    current = candidate
                else:
                    if current:
                        wrapped.append(current)
                    current = word
            if current:
                wrapped.append(current)
        return wrapped

    def export_pdf(self, rec_id: str, report: Dict[str, Any]) -> bytes:
        """Generate a clean multi page PDF 1.4 document using pure Python."""
        md_plain = self.export_markdown(rec_id, report)
        # Convert markdown markers to clean plain headings and bullet dots (no hyphens)
        clean_lines: List[str] = []
        for line in md_plain.splitlines():
            stripped = line.strip()
            if stripped.startswith("# "):
                clean_lines.append(stripped[2:].upper())
                clean_lines.append("")
            elif stripped.startswith("## "):
                clean_lines.append("")
                clean_lines.append(stripped[3:].upper())
            elif stripped.startswith("### "):
                clean_lines.append("")
                clean_lines.append(stripped[4:])
            elif stripped.startswith("> "):
                clean_lines.append(stripped[2:].replace("**", ""))
            elif stripped.startswith("* "):
                clean_lines.append("  * " + stripped[2:].replace("**", ""))
            else:
                clean_lines.append(stripped.replace("**", ""))

        wrapped_lines = self._wrap_lines("\n".join(clean_lines), max_chars=86)
        lines_per_page = 46
        pages = [
            wrapped_lines[i : i + lines_per_page]
            for i in range(0, max(1, len(wrapped_lines)), lines_per_page)
        ]

        # Build valid PDF 1.4 objects
        objects: List[bytes] = []
        # 1: Catalog, 2: Pages, 3: Font Helvetica
        objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
        page_obj_nums = [4 + i * 2 for i in range(len(pages))]
        kids_str = " ".join(f"{num} 0 R" for num in page_obj_nums)
        objects.append(f"<< /Type /Pages /Kids [{kids_str}] /Count {len(pages)} >>".encode("latin-1"))
        objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

        for idx, page_lines in enumerate(pages):
            page_num = 4 + idx * 2
            content_num = page_num + 1
            stream_cmds = ["BT", "/F1 10 Tf", "50 755 Td", "14 TL"]
            for line in page_lines:
                escaped = self._pdf_escape(strip_hyphens(line))
                stream_cmds.append(f"({escaped}) Tj T*")
            stream_cmds.append(f"0 -10 Td (Page {idx + 1} of {len(pages)}) Tj")
            stream_cmds.append("ET")
            stream_bytes = "\n".join(stream_cmds).encode("latin-1")

            objects.append(
                (
                    f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                    f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_num} 0 R >>"
                ).encode("latin-1")
            )
            objects.append(
                f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("latin-1")
                + stream_bytes
                + b"\nendstream"
            )

        pdf_chunks: List[bytes] = [b"%PDF-1.4\n"]
        offsets: List[int] = [0]
        for obj_idx, obj_body in enumerate(objects, start=1):
            offsets.append(sum(len(c) for c in pdf_chunks))
            pdf_chunks.append(f"{obj_idx} 0 obj\n".encode("latin-1") + obj_body + b"\nendobj\n")

        xref_offset = sum(len(c) for c in pdf_chunks)
        xref_lines = [f"xref\n0 {len(objects) + 1}\n", "0000000000 65535 f \n"]
        for off in offsets[1:]:
            xref_lines.append(f"{off:010d} 00000 n \n")

        trailer = (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        )
        pdf_chunks.append("".join(xref_lines).encode("latin-1"))
        pdf_chunks.append(trailer.encode("latin-1"))
        return b"".join(pdf_chunks)
