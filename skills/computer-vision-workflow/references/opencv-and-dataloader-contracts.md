# OpenCV, Preprocessing & Vision DataLoader Contracts

Distilled under Apache-2.0 (`REPO-18:computer-vision-opencv`) and MIT (`REPO-06:clip`, `segment-anything`).

## 1. High-Frequency Vision Bugs to Check Every Time

| Bug Class | Silent Failure Symptom | Required Guard / Fix |
|---|---|---|
| **BGR vs RGB Swap** | Model trained on RGB `timm`/`CLIP` weights degrades silently when fed raw `cv2.imread` arrays | Explicitly call `cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)` right at load time; add shape/channel assert `(H, W, 3)` |
| **Mask Interpolation Blur** | `cv2.resize(mask, ..., INTER_LINEAR)` creates invalid intermediate class indices `1.4` -> casts to wrong class `1` | Always pass `interpolation=cv2.INTER_NEAREST` for integer/binary segmentation masks |
| **Pretrain Mean/Std Mismatch** | Feeding ImageNet `(0.485, 0.456, 0.406)` stats into CLIP `(0.48145, ...)` or `[-1, 1]` `(0.5, 0.5, 0.5)` models | Read `timm.data.resolve_model_data_config(model)` or `CLIPImageProcessor` exact normalization constants |
| **Bbox Coordinate Drift** | Mixing `xyxy`, `xywh`, YOLO normalized `cxcywh` or forgetting horizontal-flip coordinate mirroring (`1 - cx`) | Standardize one internal tensor contract (`xyxy` pixel + explicit unit test on 180°/H-flip overlay) |
| **Uint8 vs Float32 Wrapping** | Adding brightness delta to `uint8` array wraps `250 + 20 -> 14` | Cast to `float32` / use `np.clip` or OpenCV saturating arithmetic (`cv2.add`) |
| **Spatial / Video Frame Leakage** | Near-identical sequential video frames leak between train & val/test | Group split via `GroupKFold` / folder/sequence ID before extracting frames |

## 2. Deterministic Transform & Camera Edge Contract
- Visually overlay >= 8 augmented image + bbox/mask pairs before training (`train` vs `val`) to verify zero flipped masks or clipped boxes.
- When deploying to **OV2640 / OV5640 / edge cameras** (`sim-to-real-edge-ai`), lock JPEG compression quality, color conversion (`RGB565 -> RGB888` byte order), and resize interpolation identically between training eval and firmware preprocessing.
- Wrap `cv2.VideoCapture` / `VideoWriter` in context-safe `try ... finally: cap.release()`.
