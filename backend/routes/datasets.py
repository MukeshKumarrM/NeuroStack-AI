from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session
from typing import Optional
from database import get_db
from models.models import Dataset, DatasetType, User, Project
from services.auth import get_current_user
import uuid
import json


router = APIRouter()


def _analyze_csv(content: bytes) -> dict:
    """Perform realistic dataset analysis."""
    try:
        import io
        import csv
        reader = csv.reader(io.StringIO(content.decode("utf-8", errors="replace")))
        rows = list(reader)
        if not rows:
            return {}

        headers = rows[0]
        data_rows = rows[1:]
        num_rows = len(data_rows)
        num_cols = len(headers)

        col_analysis = {}
        for i, col in enumerate(headers):
            values = [r[i] if i < len(r) else "" for r in data_rows]
            missing = sum(1 for v in values if v.strip() == "")
            numeric_vals = []
            for v in values:
                try:
                    numeric_vals.append(float(v))
                except Exception:
                    pass

            is_numeric = len(numeric_vals) > len(values) * 0.7
            col_analysis[col] = {
                "type": "numeric" if is_numeric else "categorical",
                "missing_count": missing,
                "missing_pct": round(missing / num_rows * 100, 2) if num_rows else 0,
                "unique_count": len(set(values)),
                "mean": round(sum(numeric_vals) / len(numeric_vals), 4) if numeric_vals else None,
                "std": None,
                "min": round(min(numeric_vals), 4) if numeric_vals else None,
                "max": round(max(numeric_vals), 4) if numeric_vals else None,
            }

        quality_score = 100.0
        for col_info in col_analysis.values():
            quality_score -= col_info["missing_pct"] * 0.5
        quality_score = max(0, min(100, quality_score))

        return {
            "row_count": num_rows,
            "column_count": num_cols,
            "columns": col_analysis,
            "quality_score": round(quality_score, 1),
            "missing_values_total": sum(c["missing_count"] for c in col_analysis.values()),
            "recommended_algorithms": _recommend_algorithms(col_analysis),
        }
    except Exception as e:
        return {"error": str(e), "quality_score": 0}


def _recommend_algorithms(col_analysis: dict) -> list:
    numeric_cols = [c for c, v in col_analysis.items() if v["type"] == "numeric"]
    total = len(col_analysis)
    if total == 0:
        return []
    if len(numeric_cols) / total > 0.7:
        return ["Random Forest", "XGBoost", "Logistic Regression", "SVM", "MLP"]
    return ["Naive Bayes", "Random Forest", "XGBoost", "TF-IDF + Logistic Regression"]


def _dataset_dict(d: Dataset) -> dict:
    return {
        "id": d.id,
        "name": d.name,
        "description": d.description,
        "project_id": d.project_id,
        "file_type": d.file_type.value,
        "file_size": d.file_size,
        "row_count": d.row_count,
        "column_count": d.column_count,
        "analysis_result": d.analysis_result,
        "version": d.version,
        "quality_score": d.quality_score,
        "created_at": str(d.created_at),
    }


@router.get("/")
def list_datasets(
    project_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Dataset)
    if project_id:
        q = q.join(Project).filter(
            Dataset.project_id == project_id,
            Project.owner_id == current_user.id,
        )
    return [_dataset_dict(d) for d in q.order_by(Dataset.created_at.desc()).all()]


@router.post("/upload", status_code=201)
async def upload_dataset(
    project_id: str = Form(...),
    name: str = Form(...),
    description: Optional[str] = Form(None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = db.query(Project).filter(
        Project.id == project_id, Project.owner_id == current_user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    content = await file.read()
    file_size = len(content)

    ext = file.filename.rsplit(".", 1)[-1].lower() if file.filename else "csv"
    type_map = {"csv": DatasetType.csv, "xlsx": DatasetType.excel, "xls": DatasetType.excel,
                "json": DatasetType.json, "zip": DatasetType.zip}
    dtype = type_map.get(ext, DatasetType.csv)

    analysis = {}
    if dtype == DatasetType.csv:
        analysis = _analyze_csv(content)

    file_path = f"datasets/{project_id}/{str(uuid.uuid4())}/{file.filename}"

    dataset = Dataset(
        id=str(uuid.uuid4()),
        name=name,
        description=description,
        project_id=project_id,
        file_type=dtype,
        file_path=file_path,
        file_size=file_size,
        row_count=analysis.get("row_count"),
        column_count=analysis.get("column_count"),
        analysis_result=analysis,
        quality_score=analysis.get("quality_score"),
        version=1,
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)
    return _dataset_dict(dataset)


@router.get("/{dataset_id}")
def get_dataset(
    dataset_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    d = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Dataset not found")
    return _dataset_dict(d)


@router.delete("/{dataset_id}", status_code=204)
def delete_dataset(
    dataset_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    d = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Dataset not found")
    db.delete(d)
    db.commit()
