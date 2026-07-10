"""Background data processing tasks."""
import logging
from celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, name="tasks.processing.analyze_dataset")
def analyze_dataset(self, dataset_id: str, file_path: str):
    """
    Analyze an uploaded dataset: row/column counts, dtypes, basic stats.
    Updates Dataset record in DB when complete.
    """
    import pandas as pd
    from database import SessionLocal
    from models.models import Dataset

    db = SessionLocal()
    try:
        dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        if not dataset:
            return

        try:
            df = pd.read_csv(file_path) if file_path.endswith(".csv") else pd.read_excel(file_path)
            analysis = {
                "row_count": len(df),
                "column_count": len(df.columns),
                "columns": list(df.columns),
                "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
                "missing_values": df.isnull().sum().to_dict(),
                "numeric_stats": df.describe().to_dict() if len(df.select_dtypes("number").columns) else {},
            }
            dataset.row_count = analysis["row_count"]
            dataset.column_count = analysis["column_count"]
            dataset.analysis_result = analysis
        except Exception as e:
            dataset.analysis_result = {"error": str(e)}

        db.commit()
        logger.info(f"Dataset {dataset_id} analyzed.")
        return {"status": "done"}
    finally:
        db.close()
