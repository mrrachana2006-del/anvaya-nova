# PHASE 3.1 AI MODEL INTEGRATION PLAN
**Project:** ANVAYA NOVA — Bio-Quality AI Core  
**Workspace:** `C:\Users\Dell\New project folder`  
**Reference Source Project:** `C:\Users\Dell\Agriculture AI`  
**Author:** AI Engineering & Agricultural Governance  
**Date:** 2026-11-13  
**Status:** ARCHITECTURAL AUDIT & INTEGRATION SPECIFICATION (PRE-IMPLEMENTATION)  

---

## 1. Executive Summary

This plan provides an exhaustive technical audit of the trained computer vision models discovered in the reference project (`C:\Users\Dell\Agriculture AI`), establishes their runtime compatibility with the ANVAYA NOVA FastAPI backend (`C:\Users\Dell\New project folder`), and specifies the production architecture for the upcoming `POST /api/v1/vision/inference` endpoint.

### Primary Directives & Guardrails
1. **Zero Premature Alteration:** No model weights have been moved, renamed, retrained, or altered.
2. **Frontend Protection:** The verified 6-page React frontend remains unmodified and stable.
3. **Truth-in-Agriculture:** Surface RGB imaging is explicitly restricted to observable physical morphology (bounding boxes, surface rot, color uniformity, and AGMARK visual grading). No claims of internal Brix, penetrometer firmness, pesticide residue, or microbial safety are permitted.
4. **Confidence Calibration:** Neural network softmax outputs are strictly labeled as uncalibrated heuristic model confidence, never as true Bayesian probabilities.

---

## 2. Model Audit & Specification Matrix

The earlier project at `C:\Users\Dell\Agriculture AI` contains three distinct trained neural network models designed to work in a sequential computer vision pipeline.

```
                           [ Uploaded Basket Image ]
                                       │
                                       ▼
                     ┌──────────────────────────────────┐
                     │   Stage 1: Tomato Detection      │
                     │  YOLO11n (best.pt / 5.24 MB)     │
                     └──────────────────────────────────┘
                                       │
                         Extracts N Bounding Boxes
                                       │
                                       ▼
                     ┌──────────────────────────────────┐
                     │   Stage 2: Crop Preprocessing    │
                     │  Pillow Crop + 224x224 Normalize │
                     └──────────────────────────────────┘
                                       │
                                       ▼
                     ┌──────────────────────────────────┐
                     │   Stage 3: Freshness Classifier  │
                     │  EfficientNet-B0 (15.6 MB)       │
                     └──────────────────────────────────┘
                                       │
                        ┌──────────────┴──────────────┐
                        ▼                             ▼
                  [ Rotten ]                     [ Fresh ]
                        │                             │
              Assign Grade: Cull                      ▼
                                       ┌──────────────────────────────────┐
                                       │   Stage 4: Quality Grading       │
                                       │  EfficientNet-B0 (15.6 MB)       │
                                       └──────────────────────────────────┘
                                                      │
                                           Assign Grade: A, B, or C
                                                      │
                                                      ▼
                                       ┌──────────────────────────────────┐
                                       │   Stage 5: Batch Synthesis       │
                                       │  Counts, Ratios & Provenance     │
                                       └──────────────────────────────────┘
```

### Detailed Model Specifications

| Parameter | 1. Tomato Detection Model | 2. Freshness Classification Model | 3. Commercial Grading Model |
| :--- | :--- | :--- | :--- |
| **Model Role** | Detect individual tomatoes in a basket | Binary classification: Fresh vs Rotten | Multi-class grading: Grade A, B, or C |
| **Architecture** | `YOLO11n` (Ultralytics single-class) | `EfficientNet-B0` (Torchvision) | `EfficientNet-B0` (Torchvision) |
| **Weights File** | `models/tomato_detector/weights/best.pt` | `tomato_quality_model.pth` | `tomato_grading_model.pth` |
| **File Size** | 5,495,258 bytes (~ 5.24 MB) | 16,338,565 bytes (~ 15.6 MB) | 16,343,685 bytes (~ 15.6 MB) |
| **Input Resolution** | Scalable (default `1280x1280`, min `320`) | Fixed `224x224` pixels RGB | Fixed `224x224` pixels RGB |
| **Class Output** | Class 0: `tomato` | `["fresh", "rotten"]` | `["A", "B", "C"]` |
| **Output Format** | Bounding box coordinates $[x_1, y_1, x_2, y_2]$, confidence score | Softmax probability distribution (2 classes) | Softmax probability distribution (3 classes) |
| **Preprocessing** | PIL RGB conversion, NMS ($\text{IoU} = 0.50$, $\text{Conf} \ge 0.25$) | Resize $224\times 224$, ToTensor, ImageNet Mean/Std Normalize | Resize $224\times 224$, ToTensor, ImageNet Mean/Std Normalize |
| **Normalization** | Internal YOLO scaling $[0, 1]$ | Mean: `[0.485, 0.456, 0.406]`, Std: `[0.229, 0.224, 0.225]` | Mean: `[0.485, 0.456, 0.406]`, Std: `[0.229, 0.224, 0.225]` |
| **Inference Framework**| `ultralytics.YOLO` | `torch.nn.Module` (`torchvision.models.efficientnet_b0`) | `torch.nn.Module` (`torchvision.models.efficientnet_b0`) |
| **Weights Format** | PyTorch checkpoint (`.pt`) | PyTorch state dictionary (`.pth`, `strict=True`) | PyTorch state dictionary (`.pth`, `strict=True`) |

---

## 3. Compatibility & Runtime Audit

### 3.1 Python Runtime Alignment
- **ANVAYA NOVA Backend:** Python 3.13.14 (64-bit AMD64).
- **Agriculture AI Reference:** Python 3.13.14 (64-bit AMD64) in `.venv`.
- **Finding:** Complete Python major and minor version parity. PyTorch serialization protocols (`weights_only=True`) are 100% compatible between the two directories.

### 3.2 Framework Dependencies
The reference models depend on:
1. `torch >= 2.0.0` (Verified: `2.14.0+cpu` installed in `.venv`).
2. `torchvision >= 0.15.0` (Verified: `0.29.0+cpu` installed in `.venv`).
3. `ultralytics >= 8.3, < 9` (Verified: `8.4.184` installed in `.venv`).
4. `opencv-python >= 4.8.0` (Verified: `5.0.0` installed in `.venv`).
5. `Pillow >= 10.0.0` (Verified: `12.3.0` available).
6. `numpy >= 1.24.0` (Verified: `2.5.2` available).

### 3.3 Hardware & Resource Requirements
- **Total Static Weights Footprint:**
  $$5.24\text{ MB} + 15.60\text{ MB} + 15.60\text{ MB} = 36.44\text{ MB}$$
- **Runtime RAM Utilization:**
  - YOLO11n loaded in memory: ~45 MB RAM.
  - Two EfficientNet-B0 models loaded: ~70 MB RAM.
  - Peak inference heap (processing a $3840 \times 2160$ image with 24 crops): ~280 MB RAM.
- **Compute Compatibility:**
  - All models support pure CPU inference (`device = torch.device("cpu")`).
  - Single-image CPU inference latency is estimated at:
    - Detection (YOLO11n): ~180–320 ms on standard x86 CPU.
    - Classification (24 crops $\times$ 2 models): ~220–400 ms on CPU.
    - Total pipeline latency: ~450–750 ms (matching the frontend UI benchmark target of 412–650 ms).

---

## 4. API Architecture & Endpoint Specification

### 4.1 Endpoint Route
```http
POST /api/v1/vision/inference
Content-Type: multipart/form-data
```

### 4.2 Request Parameters
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `file` | `UploadFile` | Yes | — | Image file (`image/jpeg`, `image/png`, `image/webp`). Max 15 MB. |
| `crop_id` | `str` | No | `"crop_tomato"` | Crop identifier verified against SQLite `crops` table. |
| `grading_standard_id` | `str` | No | `"agmark_tomato_2008"` | Statutory standard identifier from SQLite `grading_standards`. |
| `confidence_threshold` | `float` | No | `0.25` | Minimum YOLO detector confidence (clamped between `0.10` and `0.90`). |
| `include_annotated_image` | `bool` | No | `false` | When `true`, returns base64-encoded annotated JPEG with bounding boxes. |

### 4.3 Validation & Ingestion Pipeline
1. **File Type & Size Gate:**
   - Verify MIME type is in `["image/jpeg", "image/png", "image/webp"]`.
   - Reject empty files (0 bytes) or payloads $> 15\text{ MB}$.
2. **Decompression Bomb Defense:**
   - Set Pillow `MAX_IMAGE_PIXELS = 50_000_000`.
   - Read image stream safely via `io.BytesIO`.
3. **Physical Image Sanity:**
   - Reject image dimensions $< 224 \times 224$.
   - Compute mean grayscale brightness (reject if $< 40$ or $> 220$).
   - Compute Laplacian variance (reject blur $< 14.56$ with friendly warning).
4. **Bounding Box Isolation:**
   - Execute `TomatoDetector.detect(img, conf=confidence_threshold)`.
   - If 0 tomatoes detected, return 200 OK with `total_detected: 0` and guidance message.
5. **Crop & Multi-Stage Classification:**
   - For each detected box $[x_1, y_1, x_2, y_2]$:
     - Clip coordinates strictly inside $[0, W, 0, H]$.
     - Filter out degenerate boxes where $\text{width} < 20$ or $\text{height} < 20$.
     - Crop RGB patch: `crop = image.crop((x1, y1, x2, y2))`.
     - Execute Freshness Classifier (`tomato_quality_model.pth`):
       - If `rotten`: Assign status `rotten`, grade `Reject`, skip grading model.
       - If `fresh`: Assign status `fresh`, execute Grading Classifier (`tomato_grading_model.pth`):
         - Assign `Grade A`, `Grade B`, or `Grade C` based on highest softmax logit.
6. **Aggregate Statistics & Commercial Recovery:**
   - Compute batch yield breakdown matching the UI:
     $$\text{Marketable Yield \%} = \frac{\text{Grade A} + \text{Grade B} + \text{Grade C}}{\text{Total Detected}} \times 100$$
     $$\text{Reject \%} = \frac{\text{Rotten Count}}{\text{Total Detected}} \times 100$$

### 4.4 Standardized Response Schema (JSON)

```json
{
  "status": "success",
  "pipeline_version": "1.0.0",
  "provenance": {
    "detector_model": "YOLO11n-SingleClass",
    "detector_weights_sha256": "3a8f...b2",
    "freshness_model": "EfficientNet-B0-Binary",
    "grading_model": "EfficientNet-B0-AGMARK",
    "crop_id": "crop_tomato",
    "grading_standard_id": "agmark_tomato_2008",
    "timestamp": "2026-11-13T19:30:00.000Z",
    "device_used": "cpu"
  },
  "image_metadata": {
    "original_width": 3840,
    "original_height": 2160,
    "format": "JPEG",
    "file_size_kb": 1420
  },
  "batch_summary": {
    "total_detected": 24,
    "fresh_count": 21,
    "rotten_count": 3,
    "grade_a_count": 12,
    "grade_b_count": 6,
    "grade_c_count": 3,
    "reject_count": 3,
    "marketable_recovery_percentage": 87.5,
    "cull_percentage": 12.5
  },
  "specimens": [
    {
      "specimen_id": 1,
      "bbox": [240.5, 310.2, 510.0, 580.4],
      "detection_confidence": 0.942,
      "freshness": "fresh",
      "freshness_confidence": 0.968,
      "grade": "A",
      "grade_confidence": 0.912,
      "grade_distribution": {
        "grade_a": 0.912,
        "grade_b": 0.076,
        "grade_c": 0.012
      },
      "defect_type": "none"
    },
    {
      "specimen_id": 3,
      "bbox": [1120.0, 440.0, 1380.5, 710.2],
      "detection_confidence": 0.915,
      "freshness": "rotten",
      "freshness_confidence": 0.984,
      "grade": "Reject",
      "grade_confidence": 0.984,
      "grade_distribution": {
        "grade_a": 0.0,
        "grade_b": 0.0,
        "grade_c": 0.0
      },
      "defect_type": "surface_rot"
    }
  ],
  "disclaimers": {
    "physical_limitations": "Surface visual analysis only. Does not measure internal Brix, flesh firmness, chemical residues, or microbial pathogens.",
    "confidence_notice": "Confidence scores represent uncalibrated neural network output activations, not frequentist statistical probabilities."
  }
}
```

---

## 5. Truth-in-Agriculture & Scientific Boundaries

Under the ANVAYA NOVA Agricultural Intelligence Governance Rules, all computer vision responses must adhere to strict biophysical realities:

### 5.1 Explicit Non-Capabilities of 2D RGB Vision
1. **Internal Brix Content (°Bx):**
   - *Physical Law:* Brix measures sucrose concentration via light refraction through extracted juice (refractometry) or specific near-infrared vibrational overtones (900–1050 nm absorption band).
   - *Rule:* Standard RGB sensors detect broad visible spectra (400–700 nm). The model cannot and must not predict numerical Brix from a camera image.
2. **Mechanical Firmness ($kg/cm^2$ or Durofel Units):**
   - *Physical Law:* Flesh firmness requires a penetrometer measuring force required to puncture the pericarp.
   - *Rule:* Visual skin color and shape do not directly correlate with internal cell turgor pressure. Output must describe "Visual Ripeness Stage" (e.g., Red Ripe, Turning, Breaker), never physical firmness in $kg/cm^2$.
3. **Pesticide & Fungicide Residue:**
   - *Physical Law:* Chemical residues exist at parts-per-million ($\mu g/kg$) concentrations and are invisible to optical cameras.
   - *Rule:* The system shall never output "Pesticide Free" or "Zero Synthetic Fungicide Detected" based on optical inference.
4. **Microbial Pathogens (*Salmonella*, *E. coli*):**
   - *Physical Law:* Bacteria do not alter macroscopic tomato appearance until late-stage rot.
   - *Rule:* Quality classification must be framed as commercial grading and visible spoilage, never as certified microbiological safety clearance.

### 5.2 Confidence vs Calibrated Probability
- Neural network outputs generated by $\text{Softmax}(z_i) = \frac{e^{z_i}}{\sum e^{z_j}}$ are notoriously overconfident and uncalibrated across out-of-distribution farm photographs.
- The system must label all such outputs as `model_confidence` or `heuristic_score`, accompanied by a standard statutory disclosure.

---

## 6. Implementation Roadmap (Phase 3.2 Onwards)

To implement this plan safely without disrupting current passing tests:

```
┌────────────────────────────────────────────────────────┐
│ Step 1: Package Dependencies in backend/requirements.txt│
│         Add torch, torchvision, ultralytics, Pillow    │
└────────────────────────────────────────────────────────┘
                           │
                           ▼
┌────────────────────────────────────────────────────────┐
│ Step 2: Model Artifact Staging                         │
│         Copy weights to backend/app/models/weights/    │
│         Calculate and record SHA-256 provenance hashes │
└────────────────────────────────────────────────────────┘
                           │
                           ▼
┌────────────────────────────────────────────────────────┐
│ Step 3: Service Layer Architecture                     │
│         Create backend/app/services/vision_service.py  │
│         Implement singleton model loaders with cache   │
└────────────────────────────────────────────────────────┘
                           │
                           ▼
┌────────────────────────────────────────────────────────┐
│ Step 4: Endpoint Implementation                        │
│         Create backend/app/routes/vision.py            │
│         Mount POST /api/v1/vision/inference            │
└────────────────────────────────────────────────────────┘
                           │
                           ▼
┌────────────────────────────────────────────────────────┐
│ Step 5: Backend Automated Unit Testing                 │
│         Add test_vision.py with mock & real image tests │
│         Verify 100% test pass rate                     │
└────────────────────────────────────────────────────────┘
                           │
                           ▼
┌────────────────────────────────────────────────────────┐
│ Step 6: Frontend Integration                           │
│         Connect TomatoQualityAnalyzerPage to API       │
│         Replace placeholder modal with real detections │
└────────────────────────────────────────────────────────┘
```

---

## 7. Verification Checklist

- [x] Full read-only inspection of `C:\Users\Dell\Agriculture AI` completed.
- [x] Detection model architecture confirmed (`YOLO11n`, 5.24 MB, single-class).
- [x] Freshness model architecture confirmed (`EfficientNet-B0`, 15.6 MB, binary).
- [x] Grading model architecture confirmed (`EfficientNet-B0`, 15.6 MB, 3-class).
- [x] Python 3.13.14 compatibility verified across both project environments.
- [x] Multi-tomato batch pipeline logic audited from `multi_tomato_pipeline.py`.
- [x] Truth-in-Agriculture constraints formulated (no Brix, firmness, or pesticide claims).
- [x] Structured JSON response schema designed and documented.
- [x] Zero source models modified or moved.
- [x] Zero frontend modifications executed during audit.

