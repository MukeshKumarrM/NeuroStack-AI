"""
LLM Fine-tuning — manages fine-tuning jobs via OpenAI API.
For local models, queues a HuggingFace PEFT/LoRA training job.
"""
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from sqlalchemy import Column, String, JSON, DateTime, Text, Float
from pydantic import BaseModel
from typing import Optional, List
from database import get_db, Base, engine
from models.models import User, Dataset
from services.auth import get_current_user
from sqlalchemy.sql import func
import uuid, logging, os, io
from datetime import datetime

router = APIRouter()
logger = logging.getLogger(__name__)


# ─── Inline FineTuneJob model ─────────────────────────────────────────────────

class FineTuneJob(Base):
    __tablename__ = "finetune_jobs"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, nullable=False)
    provider = Column(String, default="openai")   # openai | local
    base_model = Column(String, nullable=False)    # gpt-3.5-turbo, llama-2-7b, etc.
    dataset_id = Column(String, nullable=True)
    status = Column(String, default="pending")     # pending|running|completed|failed|cancelled
    provider_job_id = Column(String, nullable=True)  # OpenAI fine-tune ID
    hyperparameters = Column(JSON, default=dict)
    metrics = Column(JSON, default=dict)
    fine_tuned_model = Column(String, nullable=True)  # resulting model name/path
    error_message = Column(Text, nullable=True)
    owner_id = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)

try:
    FineTuneJob.__table__.create(bind=engine, checkfirst=True)
except Exception:
    pass


class FineTuneRequest(BaseModel):
    name: str
    provider: str = "openai"       # openai | local
    base_model: str = "gpt-3.5-turbo"
    dataset_id: Optional[str] = None
    training_data: Optional[List[dict]] = None  # [{prompt, completion}] for quick jobs
    hyperparameters: dict = {}
    # OpenAI-specific
    n_epochs: int = 3
    # Local (HuggingFace) specific
    learning_rate: float = 2e-4
    lora_r: int = 8
    lora_alpha: int = 32
    max_steps: int = 100


def _job_dict(j: FineTuneJob) -> dict:
    return {
        "id": j.id,
        "name": j.name,
        "provider": j.provider,
        "base_model": j.base_model,
        "status": j.status,
        "provider_job_id": j.provider_job_id,
        "metrics": j.metrics or {},
        "fine_tuned_model": j.fine_tuned_model,
        "error_message": j.error_message,
        "created_at": str(j.created_at),
        "completed_at": str(j.completed_at) if j.completed_at else None,
    }


def _run_openai_finetune(job_id: str, training_data: list, config: dict, db: Session):
    """Submit fine-tuning job to OpenAI."""
    from config import settings
    job = db.query(FineTuneJob).filter(FineTuneJob.id == job_id).first()
    if not job:
        return

    try:
        if not settings.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY not configured")

        import openai, json, tempfile
        client = openai.OpenAI(api_key=settings.OPENAI_API_KEY)

        # Convert training data to JSONL format
        jsonl_lines = [json.dumps({"messages": [
            {"role": "user", "content": row.get("prompt", row.get("input", ""))},
            {"role": "assistant", "content": row.get("completion", row.get("output", ""))}
        ]}) for row in training_data if row.get("prompt") or row.get("input")]

        if not jsonl_lines:
            raise ValueError("No valid training pairs found. Provide {prompt, completion} pairs.")

        # Upload training file
        jsonl_bytes = "\n".join(jsonl_lines).encode()
        file_resp = client.files.create(
            file=("training.jsonl", io.BytesIO(jsonl_bytes), "application/json"),
            purpose="fine-tune"
        )

        # Create fine-tune job
        hp = config.get("hyperparameters", {})
        ft_resp = client.fine_tuning.jobs.create(
            training_file=file_resp.id,
            model=job.base_model,
            hyperparameters={"n_epochs": config.get("n_epochs", 3)},
        )

        job.status = "running"
        job.provider_job_id = ft_resp.id
        db.commit()

        # Poll for completion (up to 30 min)
        import time
        for _ in range(180):
            time.sleep(10)
            status_resp = client.fine_tuning.jobs.retrieve(ft_resp.id)
            if status_resp.status == "succeeded":
                job.status = "completed"
                job.fine_tuned_model = status_resp.fine_tuned_model
                job.metrics = {
                    "trained_tokens": status_resp.trained_tokens,
                    "fine_tuned_model": status_resp.fine_tuned_model,
                }
                job.completed_at = datetime.utcnow()
                db.commit()
                return
            elif status_resp.status in ("failed", "cancelled"):
                raise ValueError(f"OpenAI fine-tune {status_resp.status}: {status_resp.error}")

        raise ValueError("Fine-tuning timed out after 30 minutes")

    except Exception as e:
        logger.error(f"Fine-tuning failed: {e}", exc_info=True)
        job_err = db.query(FineTuneJob).filter(FineTuneJob.id == job_id).first()
        if job_err:
            job_err.status = "failed"
            job_err.error_message = str(e)
            job_err.completed_at = datetime.utcnow()
            db.commit()


def _run_local_finetune(job_id: str, training_data: list, config: dict, db: Session):
    """Run LoRA fine-tuning locally using HuggingFace PEFT."""
    job = db.query(FineTuneJob).filter(FineTuneJob.id == job_id).first()
    if not job:
        return

    try:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer, TrainingArguments, Trainer
        from peft import LoraConfig, get_peft_model, TaskType
        import pandas as pd

        job.status = "running"
        db.commit()

        # Prepare dataset
        texts = [
            f"### Instruction:\n{row.get('prompt', row.get('input', ''))}\n\n### Response:\n{row.get('completion', row.get('output', ''))}"
            for row in training_data
        ]
        if not texts:
            raise ValueError("No training data provided")

        model_name = job.base_model
        tokenizer = AutoTokenizer.from_pretrained(model_name, trust_remote_code=True)
        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token

        model = AutoModelForCausalLM.from_pretrained(
            model_name,
            torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
            trust_remote_code=True,
            device_map="auto" if torch.cuda.is_available() else None,
        )

        # Apply LoRA
        lora_config = LoraConfig(
            task_type=TaskType.CAUSAL_LM,
            r=config.get("lora_r", 8),
            lora_alpha=config.get("lora_alpha", 32),
            lora_dropout=0.05,
            target_modules=["q_proj", "v_proj"],
        )
        model = get_peft_model(model, lora_config)

        # Tokenize
        def tokenize(texts):
            return tokenizer(
                texts, padding=True, truncation=True,
                max_length=512, return_tensors="pt"
            )

        encodings = tokenize(texts)
        from torch.utils.data import TensorDataset
        dataset = TensorDataset(encodings["input_ids"], encodings["attention_mask"])

        # Save output model
        output_dir = f"/app/models/finetune_{job_id}"
        os.makedirs(output_dir, exist_ok=True)

        training_args = TrainingArguments(
            output_dir=output_dir,
            num_train_epochs=1,
            max_steps=config.get("max_steps", 100),
            per_device_train_batch_size=1,
            gradient_accumulation_steps=4,
            learning_rate=config.get("learning_rate", 2e-4),
            logging_steps=10,
            save_strategy="no",
            report_to="none",
        )

        trainer = Trainer(
            model=model,
            args=training_args,
            train_dataset=dataset,
        )
        trainer.train()
        model.save_pretrained(output_dir)
        tokenizer.save_pretrained(output_dir)

        job.status = "completed"
        job.fine_tuned_model = output_dir
        job.metrics = {
            "max_steps": config.get("max_steps", 100),
            "lora_r": config.get("lora_r", 8),
            "output_dir": output_dir,
        }
        job.completed_at = datetime.utcnow()
        db.commit()

    except ImportError as e:
        job_err = db.query(FineTuneJob).filter(FineTuneJob.id == job_id).first()
        if job_err:
            job_err.status = "failed"
            job_err.error_message = f"Missing dependency: {e}. Install transformers, peft, torch."
            job_err.completed_at = datetime.utcnow()
            db.commit()
    except Exception as e:
        logger.error(f"Local fine-tuning failed: {e}", exc_info=True)
        job_err = db.query(FineTuneJob).filter(FineTuneJob.id == job_id).first()
        if job_err:
            job_err.status = "failed"
            job_err.error_message = str(e)
            job_err.completed_at = datetime.utcnow()
            db.commit()


@router.post("/", status_code=201)
def create_finetune_job(
    req: FineTuneRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    training_data = req.training_data or []

    # Load from dataset if provided
    if req.dataset_id and not training_data:
        dataset = db.query(Dataset).filter(Dataset.id == req.dataset_id).first()
        if not dataset:
            raise HTTPException(status_code=404, detail="Dataset not found")
        try:
            from ml.trainer import load_csv
            if os.path.exists(dataset.file_path):
                df = load_csv(dataset.file_path)
            else:
                from storage.minio_client import get_minio_client
                from config import settings
                mc = get_minio_client()
                resp = mc.get_object(settings.MINIO_BUCKET, dataset.file_path)
                df = load_csv(resp.read())

            # Auto-detect prompt/completion columns
            col_lower = {c.lower(): c for c in df.columns}
            prompt_col = col_lower.get("prompt") or col_lower.get("input") or col_lower.get("question") or df.columns[0]
            completion_col = col_lower.get("completion") or col_lower.get("output") or col_lower.get("answer") or df.columns[-1]

            training_data = [
                {"prompt": str(row[prompt_col]), "completion": str(row[completion_col])}
                for _, row in df.iterrows()
                if str(row[prompt_col]).strip() and str(row[completion_col]).strip()
            ]
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Could not load dataset: {e}")

    if not training_data:
        raise HTTPException(
            status_code=400,
            detail="Provide training_data ([{prompt, completion}]) or a dataset_id with prompt/completion columns"
        )

    job = FineTuneJob(
        name=req.name,
        provider=req.provider,
        base_model=req.base_model,
        dataset_id=req.dataset_id,
        status="pending",
        hyperparameters=req.hyperparameters,
        owner_id=current_user.id,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    config = {
        "n_epochs": req.n_epochs,
        "learning_rate": req.learning_rate,
        "lora_r": req.lora_r,
        "lora_alpha": req.lora_alpha,
        "max_steps": req.max_steps,
        "hyperparameters": req.hyperparameters,
    }

    if req.provider == "openai":
        background_tasks.add_task(_run_openai_finetune, job.id, training_data, config, db)
    else:
        background_tasks.add_task(_run_local_finetune, job.id, training_data, config, db)

    return {**_job_dict(job), "n_training_pairs": len(training_data)}


@router.get("/")
def list_finetune_jobs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    jobs = db.query(FineTuneJob).filter(
        FineTuneJob.owner_id == current_user.id
    ).order_by(FineTuneJob.created_at.desc()).all()
    return [_job_dict(j) for j in jobs]


@router.get("/{job_id}")
def get_finetune_job(
    job_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = db.query(FineTuneJob).filter(
        FineTuneJob.id == job_id,
        FineTuneJob.owner_id == current_user.id
    ).first()
    if not job:
        raise HTTPException(status_code=404, detail="Fine-tuning job not found")

    # Sync status from OpenAI if running
    if job.status == "running" and job.provider == "openai" and job.provider_job_id:
        try:
            from config import settings
            import openai
            client = openai.OpenAI(api_key=settings.OPENAI_API_KEY)
            ft = client.fine_tuning.jobs.retrieve(job.provider_job_id)
            if ft.status == "succeeded":
                job.status = "completed"
                job.fine_tuned_model = ft.fine_tuned_model
                job.completed_at = datetime.utcnow()
                db.commit()
            elif ft.status in ("failed", "cancelled"):
                job.status = ft.status
                job.completed_at = datetime.utcnow()
                db.commit()
        except Exception:
            pass

    return _job_dict(job)


@router.delete("/{job_id}", status_code=204)
def cancel_finetune_job(
    job_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = db.query(FineTuneJob).filter(
        FineTuneJob.id == job_id,
        FineTuneJob.owner_id == current_user.id
    ).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if job.status == "running" and job.provider == "openai" and job.provider_job_id:
        try:
            from config import settings
            import openai
            client = openai.OpenAI(api_key=settings.OPENAI_API_KEY)
            client.fine_tuning.jobs.cancel(job.provider_job_id)
        except Exception:
            pass

    job.status = "cancelled"
    job.completed_at = datetime.utcnow()
    db.commit()


@router.get("/models/supported")
def supported_models():
    """Return list of supported base models for fine-tuning."""
    return {
        "openai": [
            {"id": "gpt-3.5-turbo", "label": "GPT-3.5 Turbo", "context": 16385},
            {"id": "gpt-4o-mini", "label": "GPT-4o Mini", "context": 128000},
        ],
        "local": [
            {"id": "microsoft/phi-2", "label": "Phi-2 (2.7B)", "vram_gb": 6},
            {"id": "mistralai/Mistral-7B-v0.1", "label": "Mistral 7B", "vram_gb": 14},
            {"id": "meta-llama/Llama-2-7b-hf", "label": "Llama 2 7B", "vram_gb": 14},
            {"id": "TinyLlama/TinyLlama-1.1B-Chat-v1.0", "label": "TinyLlama 1.1B", "vram_gb": 3},
        ],
    }
