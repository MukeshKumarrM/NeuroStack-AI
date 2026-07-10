"""
Computer Vision route — real inference using torchvision, ultralytics (YOLO),
pytesseract (OCR), and PIL. Falls back gracefully when GPU or model weights
are unavailable.
"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session
from database import get_db
from models.models import User
from services.auth import get_current_user
from typing import Optional
import time
import io
import logging

router = APIRouter()
logger = logging.getLogger(__name__)


def _pil_image(content: bytes):
    from PIL import Image
    return Image.open(io.BytesIO(content)).convert("RGB")


def _run_object_detection(img_bytes: bytes) -> dict:
    """YOLO-based object detection."""
    try:
        from ultralytics import YOLO
        import numpy as np
        model = YOLO("yolov8n.pt")  # auto-downloads on first use
        from PIL import Image
        img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        results = model(img, verbose=False)
        objects = []
        for r in results:
            for box in r.boxes:
                label = model.names[int(box.cls[0])]
                conf = float(box.conf[0])
                x1, y1, x2, y2 = [round(float(v), 1) for v in box.xyxy[0]]
                objects.append({"label": label, "confidence": round(conf, 3),
                                 "box": [x1, y1, x2, y2]})
        objects.sort(key=lambda x: x["confidence"], reverse=True)
        return {"objects": objects[:20]}
    except Exception as e:
        logger.warning(f"Object detection failed: {e}")
        return {"objects": [], "error": str(e)}


def _run_classification(img_bytes: bytes) -> dict:
    """ResNet-50 ImageNet classification."""
    try:
        import torch
        import torchvision.transforms as T
        from torchvision.models import resnet50, ResNet50_Weights
        from PIL import Image
        import json

        weights = ResNet50_Weights.IMAGENET1K_V2
        model = resnet50(weights=weights)
        model.eval()

        transform = T.Compose([T.Resize(256), T.CenterCrop(224), T.ToTensor(),
                                T.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])])
        img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        inp = transform(img).unsqueeze(0)

        with torch.no_grad():
            out = model(inp)
        probs = torch.nn.functional.softmax(out[0], dim=0)
        top5_probs, top5_idx = torch.topk(probs, 5)

        categories = weights.meta["categories"]
        top5 = [{"label": categories[idx.item()], "prob": round(p.item(), 4)}
                for p, idx in zip(top5_probs, top5_idx)]
        return {"top5": top5, "predicted_class": top5[0]["label"],
                "confidence": top5[0]["prob"]}
    except Exception as e:
        logger.warning(f"Classification failed: {e}")
        return {"top5": [], "error": str(e)}


def _run_ocr(img_bytes: bytes) -> dict:
    """Tesseract OCR text extraction."""
    try:
        import pytesseract
        from PIL import Image
        img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
        words = [(data["text"][i], data["conf"][i])
                 for i in range(len(data["text"]))
                 if data["text"][i].strip() and int(data["conf"][i]) > 0]
        text = pytesseract.image_to_string(img).strip()
        avg_conf = sum(c for _, c in words) / len(words) / 100 if words else 0.0
        return {"text": text, "confidence": round(avg_conf, 3), "word_count": len(words)}
    except Exception as e:
        logger.warning(f"OCR failed: {e}")
        # Fallback: try easyocr if available
        try:
            import easyocr
            reader = easyocr.Reader(["en"])
            from PIL import Image
            img = Image.open(io.BytesIO(img_bytes))
            results = reader.readtext(img_bytes)
            text = " ".join([r[1] for r in results])
            avg_conf = sum(r[2] for r in results) / len(results) if results else 0.0
            return {"text": text, "confidence": round(avg_conf, 3), "word_count": len(results)}
        except Exception as e2:
            return {"text": "", "confidence": 0.0, "error": str(e)}


def _run_emotion_detection(img_bytes: bytes) -> dict:
    """Emotion detection via a lightweight face-emotion model or DeepFace."""
    try:
        from deepface import DeepFace
        import numpy as np
        from PIL import Image
        img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        import tempfile, os
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as f:
            img.save(f.name, "JPEG")
            tmp_path = f.name
        result = DeepFace.analyze(tmp_path, actions=["emotion"], enforce_detection=False)
        os.unlink(tmp_path)
        if isinstance(result, list):
            result = result[0]
        emotions = {k: round(v / 100, 4) for k, v in result["emotion"].items()}
        return {"emotions": emotions, "dominant": result["dominant_emotion"]}
    except Exception as e:
        logger.warning(f"Emotion detection failed: {e}")
        return {"emotions": {}, "error": str(e)}


def _run_segmentation(img_bytes: bytes) -> dict:
    """Semantic segmentation using YOLO segmentation model."""
    try:
        from ultralytics import YOLO
        from PIL import Image
        model = YOLO("yolov8n-seg.pt")
        img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        results = model(img, verbose=False)
        segments = []
        for r in results:
            if r.masks is not None:
                for i, mask in enumerate(r.masks.xy):
                    cls = int(r.boxes.cls[i])
                    label = model.names[cls]
                    conf = float(r.boxes.conf[i])
                    segments.append({"label": label, "confidence": round(conf, 3),
                                     "points_count": len(mask)})
        return {"segments": segments[:10]}
    except Exception as e:
        logger.warning(f"Segmentation failed: {e}")
        return {"segments": [], "error": str(e)}


TASK_HANDLERS = {
    "object_detection": _run_object_detection,
    "image_classification": _run_classification,
    "ocr": _run_ocr,
    "emotion_detection": _run_emotion_detection,
    "segmentation": _run_segmentation,
    "helmet_detection": _run_object_detection,  # reuse OD, filter for person/helmet
}


@router.post("/analyze")
async def analyze_image(
    task: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Empty file")

    start = time.time()

    handler = TASK_HANDLERS.get(task)
    if not handler:
        raise HTTPException(status_code=400, detail=f"Unknown task: {task}. Valid: {list(TASK_HANDLERS)}")

    result = handler(content)

    # Post-process helmet_detection: filter OD results for PPE-relevant classes
    if task == "helmet_detection" and "objects" in result:
        ppe_classes = {"person", "helmet", "hard hat", "safety helmet", "hat"}
        workers = [o for o in result["objects"] if "person" in o["label"].lower()]
        helmets = [o for o in result["objects"] if any(h in o["label"].lower() for h in ["helmet", "hat", "hard"])]
        total = max(len(workers), 1)
        with_helmet = min(len(helmets), total)
        result = {
            "objects": result["objects"],
            "workers_total": total,
            "with_helmet": with_helmet,
            "without_helmet": total - with_helmet,
            "compliance_rate": round(with_helmet / total, 2),
        }

    result["processing_ms"] = round((time.time() - start) * 1000, 1)
    result["task"] = task
    result["filename"] = file.filename
    return result
