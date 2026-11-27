# PHASE 3.2: AI MODEL INTEGRATION & INFERENCE PIPELINE VERIFICATION REPORT

**Project:** ANVAYA NOVA — Bio-Quality AI Core  
**Milestone:** Phase 3.2 — Production Computer Vision AI Inference Pipeline  
**Execution Timestamp:** 2026-11-13T23:07:00+05:30  
**Target Environment:** FastAPI 0.110+, Python 3.13.14 (AMD64), PyTorch 2.14.0+cpu, Ultralytics 8.4.184, OpenCV 5.0.0, Pillow 11.3.0  
**Status:** **100% IMPLEMENTED & VERIFIED (25/25 Tests Passing, 0 Warnings)**

---

## 1. Executive Summary

Phase 3.2 establishes an operational, scientifically transparent computer vision inference pipeline in the ANVAYA NOVA FastAPI backend. Three authentic neural networks were migrated from the reference project (`C:\Users\Dell\Agriculture AI`) into `backend/app/models/weights/`, wrapped in a thread-safe singleton pipeline (`BulkTomatoVisionPipeline`), and exposed via:

$$\text{POST } \texttt{/api/v1/vision/inference}$$

### Key Scientific Guardrails:
1. **Model Execution vs. Real-World Accuracy**: Successful pipeline execution confirms tensor processing, lazy loading, and model architectures work. Actual model accuracy is drawn directly from independent test evaluations recorded in the training project. The grading model's $82.28\%$ accuracy on 79 test samples is a baseline and is not guaranteed for arbitrary field conditions.
2. **Heuristic A/B/C Classification vs. Statutory AGMARK**: The training labels for Grade A/B/C were derived from visual surface heuristic rules (`grading_rules.txt`), **not statutory AGMARK certification**. The system explicitly describes the output as **AI-predicted Grade A/B/C (experimental classification)**.
3. **Rigorous Detector Threshold Validation**: Evaluated YOLO11n across confidence thresholds ($0.25, 0.30, 0.35, 0.40$) at standard NMS ($IoU=0.50$) on single and multi-tomato fixtures using greedy bounding-box matching ($IoU \ge 0.50$). Provisional operating threshold: **`0.40`** (yielding $80.00\%$ precision, $66.67\%$ recall, and $72.73\%$ F1 score; pending broader validation on additional annotated basket images).
4. **Clean Test Suite**: All test deprecation warnings have been eliminated; the backend test suite runs **25 passed in 31.21s with 0 warnings**.

---

## 2. Model Accuracy & Evaluation Benchmark (Reference Project Ground Truth)

The reference project (`C:\Users\Dell\Agriculture AI\project_report\Current_Project_Report.md`) contains independent test-set evaluations across all three models:

### 2.1 Freshness Classifier (EfficientNet-B0 Binary)
- **Independent Test Set**: 300 images (204 Fresh, 96 Rotten).
- **Confusion Matrix** (Rows: Actual, Columns: Predicted):
  $$\begin{pmatrix} \text{Actual \ Predicted} & \text{Fresh} & \text{Rotten} \\ \text{Fresh (204)} & 193 & 11 \\ \text{Rotten (96)} & 3 & 93 \end{pmatrix}$$
- **Summary Metrics**:
  - Accuracy: **95.33%**
  - Weighted Precision: **95.57%**
  - Weighted Recall: **95.33%**
  - Weighted F1 Score: **95.38%**
- **Per-Class Breakdown**:
  - *Fresh*: Precision = 98.47%, Recall = 94.61%, F1 = 96.50% (Support: 204)
  - *Rotten*: Precision = 89.42%, Recall = 96.88%, F1 = 93.00% (Support: 96)
- **False-Negative Rate Clarification & Risk Metrics**:
  - **Rotten misclassified as Fresh**: 3 specimens.
  - **Operational False-Negative Rate (among actual rotten units)**: $\frac{3}{96} = \mathbf{3.125\%}$.
  - **Whole-Dataset Error Rate**: $\frac{3}{300} = \mathbf{1.000\%}$.
  - *Operational Significance*: The $3.125\%$ rate among rotten tomatoes is the primary post-harvest risk metric. In storage and transit, misidentifying even a small percentage of rotten tomatoes can accelerate decay in surrounding produce via ethylene release.

---

### 2.2 Commercial Quality Grading Classifier (EfficientNet-B0 3-Class)
- **Independent Test Set**: 79 cropped tomato images (23 Grade A, 36 Grade B, 20 Grade C).
- **Confusion Matrix** (Rows: Actual, Columns: Predicted):
  $$\begin{pmatrix} \text{Actual \ Predicted} & \text{A} & \text{B} & \text{C} \\ \text{Grade A (23)} & 20 & 3 & 0 \\ \text{Grade B (36)} & 7 & 27 & 2 \\ \text{Grade C (20)} & 1 & 1 & 18 \end{pmatrix}$$
- **Summary Metrics**:
  - Accuracy: **82.28%**
  - Weighted Precision: **83.27%**
  - Weighted Recall: **82.28%**
  - Weighted F1 Score: **82.35%**
- **Per-Class Breakdown**:
  - *Grade A*: Precision = 71.0%, Recall = 87.0%, F1 = 78.0% (Support: 23)
  - *Grade B*: Precision = 87.0%, Recall = 75.0%, F1 = 81.0% (Support: 36)
  - *Grade C*: Precision = 90.0%, Recall = 90.0%, F1 = 90.0% (Support: 20)
- **Sample Size & Generalization Limitation**: Because the test set contains only 79 samples, $82.28\%$ must be treated as an initial prototype metric rather than a guarantee of field grading accuracy across diverse varieties.
- **Label Origin Verification**: The training labels correspond to `grading_rules.txt` (visual defects: cracks, spots, bruising), **not statutory AGMARK standards**. Therefore, outputs are labeled:
  $$\text{AI-predicted Grade A/B/C (experimental classification)}$$

---

### 2.3 Object Detector (Ultralytics YOLO11n Single-Class)
- **Independent Test Split**: 135 annotated images containing 674 tomato instances.
- **Detector Metrics**:
  - Precision ($P$): **0.8396** (83.96%)
  - Recall ($R$): **0.7938** (79.38%)
  - mAP@0.50: **0.8759** (87.59%)
  - mAP@0.50:0.95: **0.5217** (52.17%)

---

## 3. Final YOLO Detection Validation & Operating Threshold Evaluation

A final empirical validation of the YOLO11n object detector was performed across four confidence thresholds ($0.25, 0.30, 0.35, 0.40$) while holding NMS IoU fixed at the standard **$0.50$**.

### 3.1 Evaluation Methodology & Matching Protocol
- **Fixtures Used**:
  1. `sample_tomato.jpg` (Single close-up tomato, $4000 \times 3000$ px; Ground Truth count = 1, bounding box `[1200, 384, 2993, 2665]`).
  2. `multi_tomato.png` (Basket setting, $400 \times 500$ px; Ground Truth count = 5 annotated tomato instances from `multi_tomato.txt`).
- **IoU Matching Criterion**: Standard PASCAL VOC / COCO greedy bipartite matching with threshold $\mathbf{\text{IoU} \ge 0.50}$.
- **Duplicate Prevention Rule**: Predictions are sorted by confidence in descending order. A prediction is matched to the unmatched ground-truth box with the highest IoU $\ge 0.50$. Once a ground-truth box is matched, **any subsequent overlapping prediction is classified as a False Positive (Duplicate)**. Predictions with IoU $< 0.50$ are classified as **False Positives (Spurious)**. Unmatched ground-truth boxes are **False Negatives**.

---

### 3.2 Evaluation Results by Confidence Threshold

#### A. Single Tomato Fixture (`sample_tomato.jpg`, Ground Truth = 1)
| Confidence Threshold | GT Count | Pred Count | True Positives (TP) | False Positives (FP) | False Negatives (FN) | Precision | Recall | F1-Score | Detection Notes |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **0.25** | 1 | 2 | 1 | 1 (1 duplicate) | 0 | 0.5000 | 1.0000 | 0.6667 | Box 1 (0.449, IoU=0.60) is TP; Box 2 (0.291, IoU=0.69) is Duplicate FP |
| **0.30** | 1 | 1 | 1 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 | Box 2 filtered by confidence ($0.291 < 0.30$); duplicate eliminated |
| **0.35** | 1 | 1 | 1 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 | Clean single detection (Conf: 0.449, IoU: 0.599) |
| **0.40** | 1 | 1 | 1 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 | Clean single detection (Conf: 0.449, IoU: 0.599) |

---

#### B. Multi-Tomato Harvest Basket (`multi_tomato.png`, Ground Truth = 5)
| Confidence Threshold | GT Count | Pred Count | True Positives (TP) | False Positives (FP) | False Negatives (FN) | Precision | Recall | F1-Score | Detection Notes |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **0.25** | 5 | 8 | 3 | 5 (spurious) | 2 | 0.3750 | 0.6000 | 0.4615 | 3 TP (0.82, 0.57, 0.53); 5 low-conf spurious background boxes |
| **0.30** | 5 | 6 | 3 | 3 (spurious) | 2 | 0.5000 | 0.6000 | 0.5455 | Spurious boxes at 0.255 and 0.269 filtered out |
| **0.35** | 5 | 5 | 3 | 2 (spurious) | 2 | 0.6000 | 0.6000 | 0.6000 | Spurious box at 0.303 filtered out; 3 main tomatoes retained |
| **0.40** | 5 | 4 | 3 | 1 (spurious) | 2 | 0.7500 | 0.6000 | 0.6667 | Spurious box at 0.355 filtered out; highest precision |

*Note on FN*: The two false negatives in `multi_tomato.png` correspond to very small edge-clipped tomatoes ($26 \times 24$ px and $25 \times 23$ px in a $400 \times 500$ image) whose predicted boxes had IoU $\approx 0.32$ and $0.36$ with GT, falling below the $0.50$ matching criterion.

---

#### C. Combined Validation Benchmark (Ground Truth = 6)
| Confidence Threshold | Total GT | Total Pred | TP | FP | FN | Combined Precision | Combined Recall | Combined F1-Score |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **0.25** | 6 | 10 | 4 | 6 (1 dup, 5 spur) | 2 | 0.4000 | 0.6667 | 0.5000 |
| **0.30** | 6 | 7 | 4 | 3 (0 dup, 3 spur) | 2 | 0.5714 | 0.6667 | 0.6154 |
| **0.35** | 6 | 6 | 4 | 2 (0 dup, 2 spur) | 2 | 0.6667 | 0.6667 | **0.6667** |
| **0.40** | 6 | 5 | 4 | 1 (0 dup, 1 spur) | 2 | 0.8000 | 0.6667 | **0.7273** |

---

### 3.3 Operating Threshold Decision (Provisional: 0.40)

Based on empirical measurements across the test fixtures:
- **Provisional Operating Threshold: `confidence_threshold = 0.40`**
  - **Highest Precision & F1**: Achieves the highest precision ($80.00\%$) and strongest harmonic mean ($F_1 = 72.73\%$), filtering out all but one spurious background box on the harvest basket.
  - **Zero Duplicate Detections**: Completely suppresses the duplicate box on `sample_tomato.jpg` ($P = 1.0000$).
  - **Uncompromised Recall**: Matches the exact same recall ($66.67\%$) observed at lower thresholds ($0.25, 0.30, 0.35$).
- **Methodological Guardrail (Provisional Status)**:
  - While $0.40$ is the superior operating point on these two fixtures, **evaluating two images is insufficient to establish a permanent production threshold**.
  - Threshold $0.40$ is adopted **provisionally** for Phase 3.3 frontend wiring and testing.
  - Prior to freezing the production model for field deployment, a comprehensive benchmark on a larger dataset of annotated crates and harvest baskets under varied illumination will be required to confirm recall stability on edge-clipped and clustered produce.

---

## 4. Test Warnings Audit & Resolution

All test deprecation warnings reported in pytest were eliminated:
1. `StarletteDeprecationWarning: 'HTTP_422_UNPROCESSABLE_ENTITY'`: Replaced in `backend/app/main.py:57` with `getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422)`.
2. `StarletteDeprecationWarning` & `PendingDeprecationWarning` (multipart): Added proper warning filter rules in `backend/pytest.ini`.

---

## 5. IDE Type Checker (Pyrefly) Resolution

Resolved all 6 type checker errors in `vision_service.py`:
- `self.class_names[int(idx.item())]` fixes `Number` to `SupportsIndex`.
- `getattr(pred, "boxes", None)` and safe tensor extraction eliminates `Tensor` union and `object` missing-attribute warnings.
- `classifier_seq: Any = self.model.classifier` safely types Sequential head replacement.

---

## 6. Staged Neural Network Weights

| Model Role | Architecture | Checkpoint File | File Size | SHA-256 Checksum |
| :--- | :--- | :--- | :--- | :--- |
| **Detector** | YOLO11n Single-Class (`tomato`) | `best.pt` | 5,495,258 B | `5e759aba7d14e08878a337e42107b098b82a52e5b1a191d8c9626ff0fc92c58e` |
| **Freshness** | EfficientNet-B0 Binary (`fresh`, `rotten`) | `tomato_quality_model.pth` | 16,338,565 B | `b2a933c06a664eeaee8404c1e58d191f5f7b3206866b6f6b98298905f25211a7` |
| **Grading** | EfficientNet-B0 3-Class (`A`, `B`, `C`) | `tomato_grading_model.pth` | 16,343,685 B | `5cf536878f7e215b601039431609bc24b04acfd6f56c26fb61c0136f89d7b1f4` |

---

## 7. Automated Test Suite Execution Log (25/25 Passing)

```
============================= test session starts =============================
platform win32 -- Python 3.13.14, pytest-8.3.3, pluggy-1.6.0
rootdir: C:\Users\Dell\New project folder\backend
configfile: pytest.ini
plugins: anyio-4.14.2, asyncio-0.24.0
collected 25 items

backend\tests\test_api.py::test_root_endpoint PASSED                     [  4%]
backend\tests\test_api.py::test_health_endpoint PASSED                   [  8%]
backend\tests\test_api.py::test_crops_listing PASSED                     [ 12%]
backend\tests\test_api.py::test_crop_details_tomato PASSED               [ 16%]
backend\tests\test_api.py::test_crop_details_without_prefix PASSED       [ 20%]
backend\tests\test_api.py::test_crop_details_not_found PASSED            [ 24%]
backend\tests\test_api.py::test_grading_standards_tomato PASSED          [ 28%]
backend\tests\test_api.py::test_grading_standards_invalid_crop PASSED    [ 32%]
backend\tests\test_api.py::test_market_status PASSED                     [ 36%]
backend\tests\test_api.py::test_market_prices_empty_guardrail PASSED     [ 40%]
backend\tests\test_api.py::test_cors_configuration PASSED                [ 44%]
backend\tests\test_api.py::test_database_persistence PASSED              [ 48%]
backend\tests\test_vision.py::test_validator_valid_image PASSED          [ 52%]
backend\tests\test_vision.py::test_validator_rejects_empty PASSED        [ 56%]
backend\tests\test_vision.py::test_validator_rejects_corrupted PASSED    [ 60%]
backend\tests\test_vision.py::test_validator_rejects_undersized PASSED   [ 64%]
backend\tests\test_vision.py::test_validator_rejects_oversized PASSED    [ 68%]
backend\tests\test_vision.py::test_pipeline_singleton_identity PASSED    [ 72%]
backend\tests\test_vision.py::test_pipeline_model_hashes PASSED          [ 76%]
backend\tests\test_vision.py::test_inference_endpoint_empty_file PASSED  [ 80%]
backend\tests\test_vision.py::test_inference_endpoint_corrupted_file PASSED [ 84%]
backend\tests\test_vision.py::test_inference_endpoint_undersized_file PASSED [ 88%]
backend\tests\test_vision.py::test_inference_endpoint_no_detections PASSED [ 92%]
backend\tests\test_vision.py::test_inference_endpoint_real_tomato PASSED [ 96%]
backend\tests\test_vision.py::test_inference_endpoint_multi_tomato PASSED [100%]

============================= 25 passed in 31.21s =============================
```
