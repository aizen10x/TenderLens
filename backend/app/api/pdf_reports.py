
from io import BytesIO
from uuid import UUID
from xml.sax.saxutils import escape

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    KeepTogether,
)

from backend.app.db import SessionLocal
from backend.app.models import (
    AnalysisRecord,
    AnalysisResultRecord,
    AuditEvent,
)


router = APIRouter(
    prefix="/api/analyses",
    tags=["PDF Comparative Reports"],
)


def safe_text(value):
    if value is None:
        return "Not provided"

    if isinstance(value, bool):
        return "Yes" if value else "No"

    return escape(str(value))


def money(value):
    if value is None:
        return "Not available"

    try:
        return f"INR {float(value):,.2f}"
    except (ValueError, TypeError):
        return safe_text(value)


def make_paragraph(value, style):
    return Paragraph(safe_text(value), style)


def section_heading(title, styles):
    return Paragraph(title, styles["SectionHeading"])


def make_table(rows, widths=None, header=True):
    table = Table(
        rows,
        colWidths=widths,
        repeatRows=1 if header else 0,
        hAlign="LEFT",
    )

    commands = [
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D5DCE5")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]

    if header:
        commands.extend([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#183153")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ])

    if len(rows) > 1:
        commands.append(
            ("ROWBACKGROUNDS", (0, 1), (-1, -1),
             [colors.white, colors.HexColor("#F3F6FA")])
        )

    table.setStyle(TableStyle(commands))
    return table


def build_styles():
    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name="ReportTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=21,
        leading=26,
        textColor=colors.HexColor("#183153"),
        alignment=TA_CENTER,
        spaceAfter=8,
    ))

    styles.add(ParagraphStyle(
        name="Subtitle",
        parent=styles["Normal"],
        fontSize=9,
        leading=13,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#596579"),
        spaceAfter=18,
    ))

    styles.add(ParagraphStyle(
        name="SectionHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#183153"),
        spaceBefore=13,
        spaceAfter=7,
        keepWithNext=True,
    ))

    styles.add(ParagraphStyle(
        name="SmallText",
        parent=styles["BodyText"],
        fontSize=8,
        leading=11,
    ))

    styles.add(ParagraphStyle(
        name="TableText",
        parent=styles["BodyText"],
        fontSize=7.5,
        leading=10,
    ))

    styles.add(ParagraphStyle(
        name="NoteText",
        parent=styles["BodyText"],
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#596579"),
        spaceBefore=5,
        spaceAfter=7,
    ))

    return styles


def add_page_number(canvas, document):
    canvas.saveState()

    canvas.setStrokeColor(colors.HexColor("#D5DCE5"))
    canvas.line(18 * mm, 15 * mm, 192 * mm, 15 * mm)

    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#596579"))
    canvas.drawString(
        18 * mm,
        10 * mm,
        "TenderLens | Comparative Bid Evaluation",
    )
    canvas.drawRightString(
        192 * mm,
        10 * mm,
        f"Page {document.page}",
    )

    canvas.restoreState()


def add_scope_section(story, vendor_name, vendor, styles):
    scope = vendor.get("scope_analysis") or {}
    items = scope.get("items") or []

    story.append(section_heading(
        f"Scope Analysis — {vendor_name}",
        styles,
    ))

    story.append(Paragraph(
        f"BOQ items: {safe_text(scope.get('total_boq_items'))} "
        f"| Analyzed: {safe_text(scope.get('total_analyzed_items'))}",
        styles["SmallText"],
    ))

    rows = [[
        "BOQ Item",
        "Status",
        "BOQ Qty",
        "Vendor Qty",
        "Unit",
        "Issue",
    ]]

    for item in items:
        rows.append([
            make_paragraph(item.get("item"), styles["TableText"]),
            make_paragraph(
                "EXCLUDED" if item.get("status") == "EXPLICITLY_EXCLUDED"
                else item.get("status"),
                styles["TableText"],
            ),
            make_paragraph(item.get("boq_quantity"), styles["TableText"]),
            make_paragraph(item.get("vendor_quantity"), styles["TableText"]),
            make_paragraph(item.get("unit"), styles["TableText"]),
            make_paragraph(item.get("issue"), styles["TableText"]),
        ])

    if len(rows) > 1:
        story.append(make_table(
            rows,
            [35 * mm, 29 * mm, 19 * mm, 21 * mm, 18 * mm, 52 * mm],
        ))
    else:
        story.append(Paragraph(
            "No scope item details are available.",
            styles["NoteText"],
        ))


def add_specification_section(story, vendor_name, vendor, styles):
    analysis = vendor.get("specification_analysis") or {}
    items = analysis.get("items") or []

    story.append(section_heading(
        f"Technical Evaluation — {vendor_name}",
        styles,
    ))

    story.append(Paragraph(
        f"Eligibility: <b>{safe_text(analysis.get('eligibility'))}</b>",
        styles["SmallText"],
    ))

    rows = [[
        "Item",
        "Required",
        "Offered",
        "Classification",
        "Reason",
    ]]

    for item in items:
        rows.append([
            make_paragraph(item.get("item"), styles["TableText"]),
            make_paragraph(item.get("required_spec"), styles["TableText"]),
            make_paragraph(item.get("offered_spec"), styles["TableText"]),
            make_paragraph(item.get("classification"), styles["TableText"]),
            make_paragraph(item.get("reason"), styles["TableText"]),
        ])

    if len(rows) > 1:
        story.append(make_table(
            rows,
            [27 * mm, 30 * mm, 30 * mm, 35 * mm, 52 * mm],
        ))
    else:
        story.append(Paragraph(
            "No specification details are available.",
            styles["NoteText"],
        ))


def add_risk_section(story, vendor_name, vendor, styles):
    risk = vendor.get("risk_adjusted_true_cost") or {}
    scenario = risk.get("risk_adjusted_true_cost") or {}
    probability = risk.get("probability_analysis") or {}

    story.append(section_heading(
        f"Risk-Adjusted Cost — {vendor_name}",
        styles,
    ))

    rows = [
        ["Measure", "Value"],
        ["Cost Status", safe_text(risk.get("cost_status"))],
        ["Low Scenario", money(scenario.get("low"))],
        ["Base Scenario", money(scenario.get("base"))],
        ["High Scenario", money(scenario.get("high"))],
        ["P50", money(probability.get("p50"))],
        ["P90", money(probability.get("p90"))],
        ["Probability Analysis Available",
         safe_text(probability.get("available"))],
    ]

    story.append(make_table(rows, [65 * mm, 139 * mm]))

    reason = probability.get("reason")
    if reason:
        story.append(Paragraph(
            f"Probability note: {safe_text(reason)}",
            styles["NoteText"],
        ))

    for assumption in risk.get("assumptions") or []:
        story.append(Paragraph(
            "Estimated assumption: "
            f"{safe_text(assumption.get('item'))} — "
            f"{safe_text(assumption.get('source'))}",
            styles["NoteText"],
        ))

    for item in risk.get("unresolved_items") or []:
        story.append(Paragraph(
            f"Unresolved item: {safe_text(item)}",
            styles["NoteText"],
        ))


def add_fix_to_win_section(story, result, styles):
    fix = result.get("fix_to_win") or {}
    vendors = fix.get("vendors") or {}

    story.append(section_heading(
        "Fix-to-Win Advisory",
        styles,
    ))

    story.append(Paragraph(
        f"Primary vendor: <b>{safe_text(fix.get('primary_vendor'))}</b>",
        styles["SmallText"],
    ))

    for vendor_name, details in vendors.items():
        content = [
            Paragraph(
                f"<b>{safe_text(vendor_name)}</b> — "
                f"{safe_text(details.get('contender_status'))}",
                styles["SmallText"],
            )
        ]

        budget = details.get("break_even_budget") or {}
        content.append(Paragraph(
            "Break-even budget: "
            f"Low {money(budget.get('low'))} | "
            f"Base {money(budget.get('base'))} | "
            f"High {money(budget.get('high'))}",
            styles["SmallText"],
        ))

        for blocker in details.get("blockers") or []:
            content.append(Paragraph(
                f"Blocker: {safe_text(blocker.get('item'))} — "
                f"{safe_text(blocker.get('reason') or blocker.get('issue'))}",
                styles["SmallText"],
            ))

        for unresolved in details.get("unresolved_items") or []:
            content.append(Paragraph(
                f"Unresolved: {safe_text(unresolved.get('item'))} — "
                f"{safe_text(unresolved.get('reason'))}",
                styles["SmallText"],
            ))

        draft = details.get("clarification_draft")
        if draft:
            content.append(Paragraph(
                f"Clarification draft: {safe_text(draft)}",
                styles["SmallText"],
            ))

        warning = details.get("warning")
        if warning:
            content.append(Paragraph(
                f"Advisory: {safe_text(warning)}",
                styles["NoteText"],
            ))

        story.append(KeepTogether(content))
        story.append(Spacer(1, 5))


@router.get("/{analysis_id}/report.pdf")
def download_comparative_report(analysis_id: str):
    try:
        analysis_id = str(UUID(analysis_id))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(
            status_code=400,
            detail="Invalid analysis ID. A valid UUID is required.",
        )

    db = SessionLocal()

    try:
        record = (
            db.query(AnalysisRecord)
            .filter(AnalysisRecord.id == analysis_id)
            .first()
        )

        if not record:
            raise HTTPException(
                status_code=404,
                detail="Analysis not found.",
            )

        saved = (
            db.query(AnalysisResultRecord)
            .filter(AnalysisResultRecord.analysis_id == analysis_id)
            .first()
        )

        if not saved:
            raise HTTPException(
                status_code=404,
                detail="Saved analysis result is not available.",
            )

        result = saved.result_json or {}

        
        vendors = result.get("vendors") or {}
        if not vendors:
            raise HTTPException(
                status_code=422,
                detail="This analysis does not contain vendor comparison data.",
            )

        events = (
            db.query(AuditEvent)
            .filter(AuditEvent.analysis_id == analysis_id)
            .order_by(AuditEvent.created_at.asc(), AuditEvent.id.asc())
            .all()
        )

        decisions = events[-1:]  # Latest saved award decision only
        audit_logs = events       # Preserve complete audit history

        output = BytesIO()
        styles = build_styles()

        document = SimpleDocTemplate(
            output,
            pagesize=A4,
            rightMargin=18 * mm,
            leftMargin=18 * mm,
            topMargin=18 * mm,
            bottomMargin=22 * mm,
            title="TenderLens Comparative Bid Evaluation",
            author="TenderLens",
        )

        story = []


        story.append(Paragraph(
            "TENDERLENS",
            styles["ReportTitle"],
        ))

        story.append(Paragraph(
            "Comparative Bid Evaluation & Procurement Decision Report",
            styles["Subtitle"],
        ))

        story.append(section_heading(
            "1. Analysis Overview",
            styles,
        ))

        overview_rows = [
            ["Field", "Details"],
            ["Analysis ID", safe_text(analysis_id)],
            ["BOQ File", safe_text(record.boq_file or result.get("boq_file"))],
            ["Number of Vendors", safe_text(result.get("vendor_count"))],
            ["Report Generated", "At download time"],
        ]

        story.append(make_table(
            overview_rows,
            [55 * mm, 149 * mm],
        ))

        recommendation = result.get("recommendation") or {}
        primary = recommendation.get("primary_pick") or {}

        story.append(section_heading(
            "2. Executive Recommendation",
            styles,
        ))

        recommendation_rows = [
            ["Field", "Result"],
            ["Recommendation Status",
             make_paragraph(recommendation.get("recommendation_status"), styles["TableText"])],
            ["Primary Pick", make_paragraph(primary.get("vendor"), styles["TableText"])],
            ["Primary Leveled Base Price",
             make_paragraph(money(primary.get("leveled_base")), styles["TableText"])],
            ["Lead Margin", make_paragraph(money(recommendation.get("lead_margin")), styles["TableText"])],
            ["Close Call", make_paragraph(recommendation.get("close_call"), styles["TableText"])],
            ["Explanation",
             make_paragraph(recommendation.get("explanation"), styles["TableText"])],
        ]

        story.append(make_table(
            recommendation_rows,
            [45 * mm, 129 * mm],
        ))

        story.append(Paragraph(
            "The recommendation is decision support only. "
            "The final award decision remains with the buyer.",
            styles["NoteText"],
        ))

        story.append(section_heading(
            "3. Vendor Price Comparison",
            styles,
        ))

        price_rows = [[
            "Vendor",
            "Quoted Price",
            "Leveled Low",
            "Leveled Base",
            "Leveled High",
            "Technical Eligibility",
        ]]

        for vendor_name, vendor in vendors.items():
            leveled = vendor.get("leveled_price") or {}
            spec = vendor.get("specification_analysis") or {}

            eligibility = spec.get("eligibility") or "Not available"
            if eligibility == "NON_COMPLIANT_MANDATORY":
                eligibility = "NON-COMPLIANT (MANDATORY)"
            elif eligibility == "COMPLIANT":
                eligibility = "COMPLIANT"

            price_rows.append([
                make_paragraph(vendor_name, styles["TableText"]),
                make_paragraph(money(vendor.get("quoted_total")), styles["TableText"]),
                make_paragraph(money(leveled.get("leveled_low")), styles["TableText"]),
                make_paragraph(money(leveled.get("leveled_base")), styles["TableText"]),
                make_paragraph(money(leveled.get("leveled_high")), styles["TableText"]),
                make_paragraph(eligibility, styles["TableText"]),
            ])

        story.append(make_table(
            price_rows,
            [24 * mm, 28 * mm, 28 * mm, 28 * mm, 28 * mm, 38 * mm],
        ))

        story.append(Paragraph(
            "Estimated or partial leveled prices are indicative and must "
            "not be treated as confirmed vendor quotations.",
            styles["NoteText"],
        ))

        story.append(PageBreak())

        story.append(section_heading(
            "4. Detailed Vendor Evaluation",
            styles,
        ))

        for vendor_name, vendor in vendors.items():
            story.append(Paragraph(
                f"<b>Vendor: {safe_text(vendor_name)}</b>",
                styles["Heading3"],
            ))

            leveled = vendor.get("leveled_price") or {}

            story.append(Paragraph(
                f"Price status: {safe_text(leveled.get('price_status'))}",
                styles["SmallText"],
            ))

            for adjustment in leveled.get("adjustments") or []:
                story.append(Paragraph(
                    f"Adjustment: {safe_text(adjustment.get('description'))} "
                    f"| Low: {money(adjustment.get('low'))} "
                    f"| Base: {money(adjustment.get('base'))} "
                    f"| High: {money(adjustment.get('high'))} "
                    f"| Source: {safe_text(adjustment.get('source'))}",
                    styles["NoteText"],
                ))

            for error in vendor.get("validation_errors") or []:
                story.append(Paragraph(
                    f"Validation issue: {safe_text(error)}",
                    styles["NoteText"],
                ))

            add_scope_section(story, vendor_name, vendor, styles)
            add_specification_section(story, vendor_name, vendor, styles)
            add_risk_section(story, vendor_name, vendor, styles)

        story.append(PageBreak())

        story.append(section_heading(
            "5. Fix-to-Win Recommendations",
            styles,
        ))

        add_fix_to_win_section(story, result, styles)

        similarity = result.get("bid_similarity_analysis") or {}

        story.append(section_heading(
            "6. Bid Similarity Indicators",
            styles,
        ))

        if not similarity:
            story.append(Paragraph(
                "Bid similarity analysis data is not available.",
                styles["NoteText"],
            ))
        else:
            vendors_analyzed = similarity.get("vendors_analyzed", 0)
            pairs_compared = similarity.get("vendor_pairs_compared", 0)
            flagged_pairs = similarity.get("flagged_pairs") or []
            all_comparisons = similarity.get("all_comparisons") or []
            flagged_count = similarity.get(
                "flagged_pairs_count", len(flagged_pairs)
            )

            story.append(Paragraph(
                f"Vendors analyzed: {safe_text(vendors_analyzed)}",
                styles["SmallText"],
            ))
            story.append(Paragraph(
                f"Vendor pairs compared: {safe_text(pairs_compared)}",
                styles["SmallText"],
            ))
            story.append(Paragraph(
                f"Flagged pairs: {safe_text(flagged_count)}",
                styles["SmallText"],
            ))

            if flagged_count:
                story.append(Paragraph(
                    "Review required: Unusual similarity indicators "
                    "were found. Human review is required.",
                    styles["NoteText"],
                ))
            else:
                story.append(Paragraph(
                    "No suspicious similarity patterns were flagged "
                    "by the current screening checks.",
                    styles["NoteText"],
                ))

            for comparison in all_comparisons:
                story.append(Paragraph(
                    f"<b>{safe_text(comparison.get('vendor_a'))} vs "
                    f"{safe_text(comparison.get('vendor_b'))}</b>",
                    styles["SmallText"],
                ))

                for label, key in [
                    ("Common BOQ items", "common_items_count"),
                    ("Average price difference (%)",
                     "average_price_difference_percent"),
                    ("Price difference spread (%)",
                     "price_difference_spread_percent"),
                    ("Item order similarity (%)",
                     "item_order_similarity_percent"),
                ]:
                    value = comparison.get(key)
                    story.append(Paragraph(
                        f"{label}: "
                        f"{safe_text(value) if value is not None else 'Not available'}",
                        styles["SmallText"],
                    ))

                indicators = comparison.get("indicators") or []
                if indicators:
                    story.append(Paragraph(
                        "<b>Screening indicators:</b>",
                        styles["SmallText"],
                    ))
                    for indicator in indicators:
                        story.append(Paragraph(
                            "- " + safe_text(indicator.get("description"))
                            + " (Evidence count: "
                            + safe_text(indicator.get("evidence_count"))
                            + ")",
                            styles["SmallText"],
                        ))
                else:
                    story.append(Paragraph(
                        "No suspicious indicators found for this pair.",
                        styles["SmallText"],
                    ))

                for observation in comparison.get("observations") or []:
                    story.append(Paragraph(
                        "Observation: "
                        + safe_text(observation.get("description")),
                        styles["SmallText"],
                    ))

                story.append(Spacer(1, 5))

            story.append(Paragraph(
                safe_text(similarity.get(
                    "disclaimer",
                    "Similarity indicators are screening signals only. "
                    "They do not establish collusion or wrongdoing. "
                    "Flagged patterns require human review.",
                )),
                styles["NoteText"],
            ))

        story.append(section_heading(
            "7. Saved Award Decisions",
            styles,
        ))

        if decisions:
            decision_rows = [[
                "Status",
                "Suggested",
                "Chosen",
                "Decision Maker",
                "Date",
                "Reason",
            ]]

            for decision in decisions:
                decision_rows.append([
                    make_paragraph(decision.status, styles["TableText"]),
                    make_paragraph(decision.suggested_vendor, styles["TableText"]),
                    make_paragraph(decision.chosen_vendor, styles["TableText"]),
                    make_paragraph(decision.decision_maker, styles["TableText"]),
                    make_paragraph(decision.created_at, styles["TableText"]),
                    make_paragraph(decision.reason, styles["TableText"]),
                ])

            story.append(make_table(
                decision_rows,
                [18 * mm, 23 * mm, 23 * mm, 27 * mm, 31 * mm, 52 * mm],
            ))
        else:
            story.append(Paragraph(
                "No award decision has been recorded for this analysis.",
                styles["NoteText"],
            ))

        story.append(section_heading(
            "8. Audit Trail",
            styles,
        ))

        if audit_logs:
            header_style = ParagraphStyle(
                "AuditHeaderText",
                parent=styles["TableText"],
                textColor=colors.white,
                fontName="Helvetica-Bold",
                fontSize=7,
                leading=8,
            )

            audit_rows = [[
                make_paragraph("Status", header_style),
                make_paragraph("Suggested Vendor", header_style),
                make_paragraph("Chosen Vendor", header_style),
                make_paragraph("Decision Maker", header_style),
                make_paragraph("Date", header_style),
                make_paragraph("Reason", header_style),
            ]]

            for entry in audit_logs:
                audit_rows.append([
                    make_paragraph(entry.status, styles["TableText"]),
                    make_paragraph(entry.suggested_vendor, styles["TableText"]),
                    make_paragraph(entry.chosen_vendor, styles["TableText"]),
                    make_paragraph(entry.decision_maker, styles["TableText"]),
                    make_paragraph(entry.created_at, styles["TableText"]),
                    make_paragraph(entry.reason, styles["TableText"]),
                ])

            story.append(make_table(
                audit_rows,
                [18 * mm, 25 * mm, 25 * mm, 27 * mm, 31 * mm, 48 * mm],
            ))
        else:
            story.append(Paragraph(
                "No audit entries have been recorded for this analysis.",
                styles["NoteText"],
            ))

        story.append(Spacer(1, 12))

        story.append(Paragraph(
            "<b>Important:</b> This report contains system-generated "
            "analysis and advisory estimates based on the submitted "
            "quotation data. Missing information remains unresolved. "
            "Estimated values are identified as estimates and must be "
            "confirmed before procurement decisions. AI recommendations "
            "are not substitutes for authorized human approval.",
            styles["NoteText"],
        ))

        document.build(
            story,
            onFirstPage=add_page_number,
            onLaterPages=add_page_number,
        )

        output.seek(0)

        filename = f"TenderLens_Comparative_Report_{analysis_id[:8]}.pdf"

        return StreamingResponse(
            output,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"'
            },
        )

    finally:
        db.close()
