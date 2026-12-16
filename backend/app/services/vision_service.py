"""
ANVAYA NOVA — Computer Vision Inference Service
Production pipeline integrating YOLO11n detector, EfficientNet-B0 Freshness Classifier,
and EfficientNet-B0 AGMARK Quality Grading Classifier.
"""
from __future__ import annotations

import io
import math
import hashlib
import threading
import warnings
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
import torch
import torch.nn as nn
from PIL import Image
from torchvision import models, transforms
from ultralytics import YOLO

from backend.app.config import settings

# Project root and weights paths
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
WEIGHTS_DIR = BACKEND_DIR / "app" / "models" / "weights"

DETECTOR_WEIGHTS = WEIGHTS_DIR / "best.pt"
QUALITY_WEIGHTS = WEIGHTS_DIR / "tomato_quality_model.pth"
GRADING_WEIGHTS = WEIGHTS_DIR / "tomato_grading_model.pth"

# Model classes
QUALITY_CLASSES = ("fresh", "rotten")
GRADE_CLASSES = ("A", "B", "C")

# Preprocessing Constants
IMAGE_MEAN = (0.485, 0.456, 0.406)
IMAGE_STD = (0.229, 0.224, 0.225)
# Single configured upload limit, shared with the ASGI middleware and quality service.
MAX_IMAGE_BYTES = settings.MAX_UPLOAD_BYTES
MAX_IMAGE_PIXELS = 50_000_000       # 50 Megapixels max (DecompressionBomb guard)
MIN_CROP_DIMENSION = 20             # Minimum crop edge length in pixels
ALLOWED_IMAGE_FORMATS = {"JPEG", "JPG", "PNG", "WEBP"}


def compute_file_sha256(path: Path) -> str:
    """Calculates SHA-256 hash of a file safely."""
    if not path.is_file():
        return "NOT_FOUND"
    hasher = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


class VisionImageValidator:
    """Decodes, validates, and measures biometric visual properties of uploaded images."""

    @staticmethod
    def validate_and_decode(data: bytes) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Validates raw payload bytes and decodes to RGB PIL Image.
        Computes brightness and blur scores via OpenCV.
        """
        if not data or len(data) == 0:
            raise ValueError("Uploaded file is empty (0 bytes).")

        if len(data) > MAX_IMAGE_BYTES:
            limit_mb = MAX_IMAGE_BYTES / (1024 * 1024)
            raise ValueError(
                f"Image file size ({len(data) / (1024 * 1024):.2f} MB) exceeds "
                f"maximum allowed limit of {limit_mb:g} MB."
            )

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(io.BytesIO(data)) as decoded:
                    img_format = (decoded.format or "JPEG").upper()
                    if img_format not in ALLOWED_IMAGE_FORMATS:
                        raise ValueError(
                            f"Unsupported image format '{img_format}'. Supported formats: JPEG, PNG, WebP."
                        )

                    width, height = decoded.size
                    if width < 1 or height < 1:
                        raise ValueError("The uploaded image has zero dimensions.")

                    if width < 224 or height < 224:
                        raise ValueError(
                            f"Image resolution ({width}x{height}) is too low for optical inspection. Minimum required: 224x224."
                        )

                    if width * height > MAX_IMAGE_PIXELS:
                        raise ValueError(
                            f"Image pixel count ({width * height:,}) exceeds maximum allowed limit of {MAX_IMAGE_PIXELS:,} pixels."
                        )

                    image_rgb = decoded.convert("RGB")
                    image_rgb.load()
        except Image.DecompressionBombError as error:
            raise ValueError("Image exceeds maximum permitted pixel bounds.") from error
        except (Image.UnidentifiedImageError, OSError, ModuleNotFoundError) as error:
            raise ValueError("Uploaded file is not a valid or readable image.") from error

        # Compute optical diagnostic metrics using OpenCV
        np_img = np.array(image_rgb)
        bgr = cv2.cvtColor(np_img, cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)

        brightness_mean = float(gray.mean())
        sharpness_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())

        metadata = {
            "original_width": width,
            "original_height": height,
            "format": img_format,
            "file_size_kb": round(len(data) / 1024),
            "brightness_mean": round(brightness_mean, 2),
            "sharpness_score": round(sharpness_score, 2),
        }

        return image_rgb, metadata


class EfficientNetClassifier:
    """Wrapper for PyTorch EfficientNet-B0 classifiers with CPU inference."""

    def __init__(
        self,
        checkpoint_path: Path,
        class_names: Tuple[str, ...],
        device: torch.device,
    ) -> None:
        self.checkpoint_path = checkpoint_path
        self.class_names = class_names
        self.device = device

        if not self.checkpoint_path.is_file():
            raise FileNotFoundError(f"Model checkpoint not found at: {self.checkpoint_path}")

        # Initialize base model without preloaded ImageNet head
        self.model = models.efficientnet_b0(weights=None)
        classifier_seq: Any = self.model.classifier
        in_features: int = classifier_seq[1].in_features
        classifier_seq[1] = nn.Linear(in_features, len(class_names))

        checkpoint = torch.load(self.checkpoint_path, map_location=device, weights_only=True)
        if isinstance(checkpoint, dict) and "state_dict" in checkpoint:
            checkpoint = checkpoint["state_dict"]

        self.model.load_state_dict(checkpoint, strict=True)
        self.model.to(device)
        self.model.eval()

        self.transform = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(IMAGE_MEAN, IMAGE_STD),
        ])

    def predict(self, crop: Image.Image) -> Tuple[str, float, Dict[str, float]]:
        """Inference on single cropped tomato image."""
        tensor = self.transform(crop.convert("RGB")).unsqueeze(0).to(self.device)
        with torch.inference_mode():
            logits = self.model(tensor)
            probs = torch.softmax(logits, dim=1)[0]
            conf, idx = torch.max(probs, dim=0)

        distribution = {
            self.class_names[i]: round(float(probs[i].item()), 4)
            for i in range(len(self.class_names))
        }
        pred_idx: int = int(idx.item())
        return self.class_names[pred_idx], round(float(conf.item()), 4), distribution  # type: ignore[index,bad-index]


class TomatoDetectorWrapper:
    """Wrapper for Ultralytics YOLO11 single-class tomato detector."""

    def __init__(self, model_path: Path) -> None:
        self.model_path = model_path
        if not self.model_path.is_file():
            raise FileNotFoundError(f"Detector checkpoint not found at: {self.model_path}")

        self.model = YOLO(str(self.model_path))

    def detect(
        self,
        image: Image.Image,
        confidence_threshold: float = 0.40,
        imgsz: int = 1280,
    ) -> List[Dict[str, Any]]:
        """Returns detected tomato bounding boxes and confidences."""
        clamped_conf = max(0.05, min(0.95, confidence_threshold))

        # Ensure local project runs directory so Ultralytics does not access external dirs
        local_runs_dir = BACKEND_DIR / "runs"
        local_runs_dir.mkdir(parents=True, exist_ok=True)

        predictions: Any = self.model.predict(
            source=image.convert("RGB"),
            conf=clamped_conf,
            imgsz=imgsz,
            iou=0.50,
            max_det=500,
            verbose=False,
            device="cpu",
            save=False,
            save_txt=False,
            project=str(local_runs_dir),
            name="detect",
            exist_ok=True,
        )

        detections: List[Dict[str, Any]] = []
        for pred in predictions:
            boxes_obj: Any = getattr(pred, "boxes", None)
            if boxes_obj is None:
                continue

            xyxy: Any = getattr(boxes_obj, "xyxy", None)
            confs: Any = getattr(boxes_obj, "conf", None)
            classes: Any = getattr(boxes_obj, "cls", None)
            if xyxy is None or confs is None or classes is None:
                continue

            boxes: List[List[float]] = xyxy.detach().cpu().tolist()
            confidences: List[float] = confs.detach().cpu().tolist()
            cls_ids: List[float] = classes.detach().cpu().tolist()

            names: Any = getattr(pred, "names", {})
            for coords, conf, cls_id in zip(boxes, confidences, cls_ids):
                cls_idx = int(cls_id)
                cls_name = names.get(cls_idx, str(cls_idx)) if isinstance(names, dict) else names[cls_idx]
                if str(cls_name).strip().lower() not in {"tomato", "tomatoes"}:
                    continue

                x1, y1, x2, y2 = (float(c) for c in coords)
                detections.append({
                    "bbox": [round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1)],
                    "confidence": round(float(conf), 4),
                    "class_name": str(cls_name),
                })

        return detections


class BulkTomatoVisionPipeline:
    """
    End-to-End Tomato Quality & Grading Inference Pipeline.
    Manages detection, cropping, freshness inspection, and AGMARK grading.
    """

    def __init__(self) -> None:
        self.device = torch.device("cpu")

        # Load weights
        self.detector = TomatoDetectorWrapper(DETECTOR_WEIGHTS)
        self.quality_classifier = EfficientNetClassifier(
            QUALITY_WEIGHTS, QUALITY_CLASSES, self.device
        )
        self.grading_classifier = EfficientNetClassifier(
            GRADING_WEIGHTS, GRADE_CLASSES, self.device
        )

        # Cache SHA-256 hashes for provenance
        self.hashes = {
            "detector_sha256": compute_file_sha256(DETECTOR_WEIGHTS),
            "quality_sha256": compute_file_sha256(QUALITY_WEIGHTS),
            "grading_sha256": compute_file_sha256(GRADING_WEIGHTS),
        }

    def analyze_image(
        self,
        image_bytes: bytes,
        crop_id: str = "crop_tomato",
        grading_standard_id: str = "agmark_tomato_2008",
        confidence_threshold: float = 0.40,
    ) -> Dict[str, Any]:
        """Runs the complete inference pipeline on uploaded image bytes."""
        # Step 1: Decode and validate
        image, image_metadata = VisionImageValidator.validate_and_decode(image_bytes)
        img_width, img_height = image.size

        # Step 2: Detect tomatoes
        raw_detections = self.detector.detect(
            image, confidence_threshold=confidence_threshold, imgsz=1280
        )

        specimens: List[Dict[str, Any]] = []
        specimen_counter = 1

        # Step 3: Crop and Classify Each Specimen
        for det in raw_detections:
            x1, y1, x2, y2 = det["bbox"]

            # Clamp coordinates to image boundaries
            left = max(0, min(img_width, math.floor(x1)))
            top = max(0, min(img_height, math.floor(y1)))
            right = max(0, min(img_width, math.ceil(x2)))
            bottom = max(0, min(img_height, math.ceil(y2)))

            crop_w = right - left
            crop_h = bottom - top

            if crop_w < MIN_CROP_DIMENSION or crop_h < MIN_CROP_DIMENSION:
                continue

            crop = image.crop((left, top, right, bottom))

            # Step 4: Freshness Classification
            freshness_label, freshness_conf, _ = self.quality_classifier.predict(crop)

            # Step 5: Commercial Grading
            if freshness_label == "fresh":
                grade_label, grade_conf, grade_dist = self.grading_classifier.predict(crop)
                defect_type = "none"
            else:
                grade_label = "Reject"
                grade_conf = freshness_conf
                grade_dist = {"A": 0.0, "B": 0.0, "C": 0.0}
                defect_type = "surface_rot"

            specimens.append({
                "specimen_id": specimen_counter,
                "bbox": [float(left), float(top), float(right), float(bottom)],
                "detection_confidence": det["confidence"],
                "freshness": freshness_label,
                "freshness_confidence": freshness_conf,
                "grade": grade_label,
                "grade_confidence": grade_conf,
                "grade_distribution": grade_dist,
                "defect_type": defect_type,
            })
            specimen_counter += 1

        # Step 6: Batch Summary Synthesis
        total_detected = len(specimens)
        fresh_count = sum(1 for s in specimens if s["freshness"] == "fresh")
        rotten_count = sum(1 for s in specimens if s["freshness"] == "rotten")
        grade_a_count = sum(1 for s in specimens if s["grade"] == "A")
        grade_b_count = sum(1 for s in specimens if s["grade"] == "B")
        grade_c_count = sum(1 for s in specimens if s["grade"] == "C")
        reject_count = sum(1 for s in specimens if s["grade"] == "Reject")

        if total_detected > 0:
            marketable_recovery = round(((grade_a_count + grade_b_count + grade_c_count) / total_detected) * 100, 1)
            cull_pct = round((reject_count / total_detected) * 100, 1)
        else:
            marketable_recovery = 0.0
            cull_pct = 0.0

        batch_summary = {
            "total_detected": total_detected,
            "fresh_count": fresh_count,
            "rotten_count": rotten_count,
            "grade_a_count": grade_a_count,
            "grade_b_count": grade_b_count,
            "grade_c_count": grade_c_count,
            "reject_count": reject_count,
            "marketable_recovery_percentage": marketable_recovery,
            "cull_percentage": cull_pct,
        }

        # Step 7: Provenance & Governance Metadata
        provenance = {
            "detector_model": "YOLO11n-SingleClass",
            "detector_weights_sha256": self.hashes["detector_sha256"],
            "freshness_model": "EfficientNet-B0-Binary",
            "freshness_weights_sha256": self.hashes["quality_sha256"],
            "grading_model": "EfficientNet-B0-AGMARK",
            "grading_weights_sha256": self.hashes["grading_sha256"],
            "crop_id": crop_id,
            "grading_standard_id": grading_standard_id,
            "device_used": "cpu",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "provenance_type": "AI_PREDICTION",
            "verification_status": "EXPERIMENTAL_PROTOTYPE",
        }

        disclaimers = {
            "physical_limitations": (
                "Surface visual analysis only. RGB imaging cannot determine internal Brix, "
                "mechanical firmness (penetrometer resistance), chemical/pesticide residues, "
                "or microbiological safety."
            ),
            "confidence_notice": (
                "Confidence values reflect uncalibrated neural network output activations, "
                "not frequentist or Bayesian probabilities."
            ),
            "statutory_notice": (
                "AI-predicted Grade A/B/C (experimental classification). "
                "Does not constitute statutory AGMARK certification."
            ),
        }

        return {
            "status": "success",
            "pipeline_version": "1.0.0",
            "provenance": provenance,
            "image_metadata": image_metadata,
            "batch_summary": batch_summary,
            "specimens": specimens,
            "disclaimers": disclaimers,
        }


# Thread-Safe Singleton
_pipeline_lock = threading.Lock()
_pipeline_instance: Optional[BulkTomatoVisionPipeline] = None


def get_vision_pipeline() -> BulkTomatoVisionPipeline:
    """Lazy thread-safe initialization of the BulkTomatoVisionPipeline singleton."""
    global _pipeline_instance
    if _pipeline_instance is None:
        with _pipeline_lock:
            if _pipeline_instance is None:
                _pipeline_instance = BulkTomatoVisionPipeline()
    return _pipeline_instance


def reset_vision_pipeline() -> None:
    """Resets the singleton instance (useful for unit tests)."""
    global _pipeline_instance
    with _pipeline_lock:
        _pipeline_instance = None
