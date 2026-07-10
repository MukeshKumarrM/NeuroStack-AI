"""
Reports — generate real PDF reports for models, datasets, deployments, experiments.
Uses reportlab for PDF generation.
"""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from database import get_db
from models.models import ModelVersion, Dataset, Deployment, Experiment, User
from services.auth import get_current_user
from pydantic import BaseModel
from typing import Optional
import uuid
import io
from datetime import datetime

router = APIRouter()

_REPORT_STORE: dict = {}  # In-memory store; replace with DB in production


class ReportRequest(BaseModel):
    type: str   # model | dataset | deployment | experiment
    resource_id: str
    title: Optional[str] = None


def _generate_pdf(title: str, sections: list) -> bytes:
    """Generate a PDF report using reportlab."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.lib import colors
    from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                    TableStyle, HRFlowable)
    from reportlab.lib.enums import TA_LEFT, TA_CENTER

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4,
                            leftMargin=0.8*inch, rightMargin=0.8*inch,
                            topMargin=0.8*inch, bottomMargin=0.8*inch)
    styles = getSampleStyleSheet()

    brand = colors.HexColor("#6366f1")
    dark = colors.HexColor("#1a1a2e")
    gray = colors.HexColor("#6b7280")

    title_style = ParagraphStyle("Title", parent=styles["Title"],
                                  fontSize=20, textColor=brand, spaceAfter=6)
    h2_style = ParagraphStyle("H2", parent=styles["Heading2"],
                               fontSize=13, textColor=dark, spaceBefore=12, spaceAfter=4)
    body_style = ParagraphStyle("Body", parent=styles["Normal"],
                                 fontSize=10, textColor=dark, leading=14)
    meta_style = ParagraphStyle("Meta", parent=styles["Normal"],
                                 fontSize=9, textColor=gray)

    story = []
    story.append(Paragraph(title, title_style))
    story.append(Paragraph(f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}", meta_style))
    story.append(HRFlowable(width="100%", color=brand, thickness=1, spaceAfter=12))

    for section in sections:
        if section["type"] == "heading":
            story.append(Paragraph(section["text"], h2_style))
        elif section["type"] == "text":
            story.append(Paragraph(section["text"], body_style))
            story.append(Spacer(1, 6))
        elif section["type"] == "table":
            data = section["data"]
            if data:
                t = Table(data, colWidths=[2.5*inch, 3.5*inch])
                t.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), brand),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8f8ff")]),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e5e7eb")),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ]))
                story.append(t)
                story.append(Spacer(1, 8))

    doc.build(story)
    return buf.getvalue()


def _model_report(model: ModelVersion) -> bytes:
    metrics = model.metrics or {}
    hp = model.hyperparameters or {}

    metric_table = [["Metric", "Value"]] + [
        [k.replace("_", " ").title(), f"{v:.4f}" if isinstance(v, float) else str(v)]
        for k, v in metrics.items()
        if isinstance(v, (int, float))
    ]
    hp_table = [["Hyperparameter", "Value"]] + [
        [k, str(v)] for k, v in hp.items()
    ] if hp else None

    sections = [
        {"type": "heading", "text": "Model Overview"},
        {"type": "table", "data": [
            ["Field", "Value"],
            ["Name", model.name],
            ["Version", model.version],
            ["Algorithm", model.algorithm],
            ["Framework", model.framework],
            ["Champion", "Yes" if model.is_champion else "No"],
            ["Created", str(model.created_at)[:19]],
        ]},
        {"type": "heading", "text": "Performance Metrics"},
        {"type": "table", "data": metric_table if len(metric_table) > 1 else [["Metric", "Value"], ["No metrics", "—"]]},
    ]
    if hp_table:
        sections += [{"type": "heading", "text": "Hyperparameters"},
                     {"type": "table", "data": hp_table}]

    return _generate_pdf(f"Model Report: {model.name} v{model.version}", sections)


def _dataset_report(dataset: Dataset) -> bytes:
    analysis = dataset.analysis_result or {}
    columns = analysis.get("columns", {})

    col_table = [["Column", "Type", "Missing %", "Unique"]] + [
        [col, info.get("type", "?"), f"{info.get('missing_pct', 0):.1f}%", str(info.get("unique_count", "?"))]
        for col, info in list(columns.items())[:20]
    ]

    sections = [
        {"type": "heading", "text": "Dataset Overview"},
        {"type": "table", "data": [
            ["Field", "Value"],
            ["Name", dataset.name],
            ["File Type", dataset.file_type.value if dataset.file_type else "?"],
            ["Rows", str(analysis.get("row_count", "?"))],
            ["Columns", str(analysis.get("column_count", "?"))],
            ["Quality Score", f"{analysis.get('quality_score', 0):.1f}%"],
            ["File Size", f"{dataset.file_size / 1024:.1f} KB"],
        ]},
    ]
    if len(col_table) > 1:
        sections += [{"type": "heading", "text": "Column Analysis"},
                     {"type": "table", "data": col_table}]

    return _generate_pdf(f"Dataset Report: {dataset.name}", sections)


def _experiment_report(exp: Experiment) -> bytes:
    metrics = exp.metrics or {}

    sections = [
        {"type": "heading", "text": "Experiment Overview"},
        {"type": "table", "data": [
            ["Field", "Value"],
            ["Name", exp.name],
            ["Algorithm", exp.algorithm],
            ["Status", exp.status.value],
            ["Started", str(exp.started_at)[:19] if exp.started_at else "—"],
            ["Completed", str(exp.completed_at)[:19] if exp.completed_at else "—"],
        ]},
        {"type": "heading", "text": "Metrics"},
        {"type": "table", "data": [["Metric", "Value"]] + [
            [k.replace("_", " ").title(), f"{v:.4f}" if isinstance(v, float) else str(v)]
            for k, v in metrics.items() if isinstance(v, (int, float))
        ] or [["No metrics", "—"]]},
    ]
    return _generate_pdf(f"Experiment Report: {exp.name}", sections)


@router.post("/generate")
def generate_report(data: ReportRequest, db: Session = Depends(get_db),
                    current_user: User = Depends(get_current_user)):
    report_id = str(uuid.uuid4())
    resource = None
    report_type = data.type

    if report_type == "model":
        resource = db.query(ModelVersion).filter(ModelVersion.id == data.resource_id).first()
    elif report_type == "dataset":
        resource = db.query(Dataset).filter(Dataset.id == data.resource_id).first()
    elif report_type == "deployment":
        resource = db.query(Deployment).filter(Deployment.id == data.resource_id).first()
    elif report_type == "experiment":
        resource = db.query(Experiment).filter(Experiment.id == data.resource_id).first()

    if not resource:
        raise HTTPException(status_code=404, detail=f"{report_type.capitalize()} not found")

    # Generate PDF bytes
    try:
        if report_type == "model":
            pdf_bytes = _model_report(resource)
        elif report_type == "dataset":
            pdf_bytes = _dataset_report(resource)
        elif report_type == "experiment":
            pdf_bytes = _experiment_report(resource)
        else:
            # Generic report for deployment
            pdf_bytes = _generate_pdf(
                data.title or f"{report_type.capitalize()} Report",
                [{"type": "text", "text": f"Report for {report_type} resource: {data.resource_id}"}]
            )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {str(e)}")

    _REPORT_STORE[report_id] = pdf_bytes
    title = data.title or f"{report_type.capitalize()} Report"

    return {
        "id": report_id,
        "type": report_type,
        "title": title,
        "resource_id": data.resource_id,
        "status": "generated",
        "download_url": f"/api/reports/{report_id}/download",
        "created_at": datetime.utcnow().isoformat(),
        "size_bytes": len(pdf_bytes),
    }


@router.get("/{report_id}/download")
def download_report(report_id: str, current_user: User = Depends(get_current_user)):
    pdf_bytes = _REPORT_STORE.get(report_id)
    if not pdf_bytes:
        raise HTTPException(status_code=404, detail="Report not found or expired. Please regenerate.")
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="neurostack_report_{report_id[:8]}.pdf"'},
    )


@router.get("/")
def list_reports(current_user: User = Depends(get_current_user)):
    return [
        {"id": rid, "size_bytes": len(pdf), "download_url": f"/api/reports/{rid}/download"}
        for rid, pdf in list(_REPORT_STORE.items())
    ]
