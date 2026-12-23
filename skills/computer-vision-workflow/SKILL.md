---
name: computer-vision-workflow
description: Use when implementing or auditing standalone computer vision pipelines (OpenCV BGR/RGB/transforms, ViT/CLIP/SAM, mAP/IoU/Dice, video/spatial leakage splits, camera preprocessing). Supporting only for Continual Learning research experiments (use scientific-dl-experiment-rigor). Not for tabular CSV cleaning.
---

# Computer Vision & OpenCV Workflow (V5)

Build and audit rock-solid image, video, ViT/CLIP/SAM, and edge-camera vision pipelines with explicit color/channel, geometry-aware augmentation, split-leakage, and evaluation-metric invariants.

**Sibling Boundaries:**
- Tabular DataFrames/CSV statistics -> `analytics-data-analysis`.
- Continual Learning metrics ($F_T$/BWT/FWT), multi-seed loops, T4 `fp16` -> `scientific-dl-experiment-rigor`.
- ESP32-CAM hardware DMA/OV2640 register bring-up -> `esp32-firmware` / `sim-to-real-edge-ai`.

## Workflow

### Step 1: Audit Image/Video Contract & Split Leakage FIRST
Before writing preprocessing or training code, inspect and lock:
1. **Color Space & Tensor Convention:** Distinguish OpenCV `cv2.imread` **`BGR uint8 [0..255]`** from PIL/PyTorch/Matplotlib **`RGB`**; convert explicitly at I/O boundaries (`cv2.cvtColor`) and keep `(H, W, C)` NumPy vs `(B, C, H, W)` float32 normalized tensors unambiguous.
2. **Corrupted Frame / Silent `None` Guard:** Always check `img is not None` and `cap.isOpened()` after every file/video read (`cv2.imread` returns `None` silently on bad paths).
3. **Zero Frame/Subject/Scene Leakage:** Split video datasets by **video ID / sequence / camera / patient / physical scene**, NEVER by random individual frames (`frame_001` in train and `frame_002` in test inflates scores artificially).

### Step 2: Geometry & Label Synchronization (Detection / Segmentation / ViT)
Apply rules in [opencv-and-dataloader-contracts.md](./references/opencv-and-dataloader-contracts.md):
- Never resample binary/class **segmentation masks** or **label maps** with bilinear/bicubic interpolation (`cv2.INTER_NEAREST` ONLY for masks; `INTER_AREA` downscale / `INTER_LINEAR` upscale for photos).
- Transform bounding boxes (`xyxy / xywh / cxcywh` pixel vs `[0,1]` normalized) and keypoints **jointly** inside synchronized augmentation transforms; clip boxes strictly to `[0, W] x [0, H]` and prune zero-area targets.
- For **ViT / CLIP / SAM**, match exact pretraining input size (`224/336/518/1024`), aspect-ratio pad vs center-crop policy, and exact channel `mean/std` (CLIP `(0.48145, 0.45782, 0.40821)` vs ImageNet `(0.485, 0.456, 0.406)`!).

### Step 3: Evaluate & Deploy Consistently
Select task-appropriate metrics (`mAP@0.5`, `mAP@[0.5:0.95]`, IoU/Dice macro vs micro, NMS IoU threshold vs confidence sweep) per [vit-detection-seg-eval.md](./references/vit-detection-seg-eval.md), confirm single-image/MCU edge preprocessing parity (`OV2640` YUV422/RGB565/JPEG -> model input), and verify resource cleanup (`cap.release()`).
- **Privacy & missing-evidence guard:** Keep private camera, patient, or proprietary image/video datasets local (never upload externally). Label unmeasured target-device latency or missing annotations explicitly as `NOT MEASURED` / `MISSING`.
