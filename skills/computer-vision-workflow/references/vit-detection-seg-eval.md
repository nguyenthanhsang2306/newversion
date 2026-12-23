# ViT, CLIP, SAM & Detection/Segmentation Evaluation Standards

## 1. Metric Precision & Threshold Hygiene

| Task | Primary Metrics | Hidden Trap to Prevent |
|---|---|---|
| **Object Detection** | `mAP@[0.5:0.95]`, `mAP@0.5`, per-size AP (`S/M/L`), Precision-Recall curve | Comparing models at mismatched NMS IoU threshold or confidence cutoff (`0.001` COCO eval vs `0.25` deployment demo); small-object loss from aggressive downsampling |
| **Semantic Segmentation** | Mean IoU (`mIoU`), Dice (`F1`), Boundary IoU | Reporting pixel accuracy on class-imbalanced scenes (95% background hides 0% target class detection!) |
| **Instance / Promptable (`SAM`)** | Mask AP / Box-or-Point prompt IoU | Mixing automatic all-mask mode metrics with ground-truth box/center-point prompt evaluations |
| **Zero-Shot / Linear Probe (`CLIP/ViT`)** | Top-1/Top-5 balanced accuracy, prompt template ensemble disclosure | Tuning prompt templates on test split or claiming zero-shot after observing dataset leaks in pretraining |

## 2. ViT / CLIP / SAM Architecture Pitfalls
1. **Positional Embedding Interpolation (`ViT`):** Changing resolution (`224 -> 384`) requires bicubic interpolation of patch positional embeddings while excluding `[CLS]` / distillation tokens cleanly.
2. **CLIP Zero-Shot Normalization:** L2-normalize BOTH image features and class text features **before** cosine temperature scaling (`logits = temp * img_feat @ txt_feat.T`).
3. **SAM Embedding Reuse:** Run the heavy `image_encoder` **once** per image/frame and execute lightweight `prompt_encoder` + `mask_decoder` iteratively for multiple prompts (`sim-to-real` latency separation).
4. **Qualitative Error Audits:** Report failure slices explicitly (tiny objects, motion blur, extreme illumination, occlusion, domain shift) alongside latency (`ms/frame` excluding vs including I/O + NMS).
