"""Generate the episode's AI art on CPU: SSD-1B (Apache-2.0) + LCM-LoRA (OpenRAIL++).

    python3 tools/gen_art.py episode/art.yaml [--only A1,A2] [--steps 6]

Every image uses the episode's fixed STYLE prompt plus the slot's subject.
Outputs PNG + a JSON sidecar (prompt, seed, model, licence) for the ledger.
"""
import argparse, json, os, sys, time
from pathlib import Path
import yaml, torch
from diffusers import DiffusionPipeline, LCMScheduler

ROOT = Path(__file__).resolve().parent.parent
MODEL, LORA = "segmind/SSD-1B", "latent-consistency/lcm-lora-ssd-1b"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec"); ap.add_argument("--only"); ap.add_argument("--steps", type=int, default=6)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    spec = yaml.safe_load(open(ROOT / a.spec))
    style, neg = spec["style"].strip(), spec["negative"].strip()
    out_dir = ROOT / spec["out_dir"]; out_dir.mkdir(parents=True, exist_ok=True)
    sel = set(a.only.split(",")) if a.only else None
    todo = [s for s in spec["slots"] if (sel is None or s["id"] in sel) and (a.force or not (out_dir / f"{s['id']}.png").exists())]
    if not todo:
        print("nothing to do"); return
    torch.set_num_threads(os.cpu_count() or 4)
    pipe = DiffusionPipeline.from_pretrained(MODEL, torch_dtype=torch.float32)
    pipe.scheduler = LCMScheduler.from_config(pipe.scheduler.config)
    pipe.load_lora_weights(LORA); pipe.fuse_lora()
    pipe.set_progress_bar_config(disable=True)
    for s in todo:
        w, h = s.get("size", spec.get("size", [1024, 576]))
        st = s.get("style") or (spec.get(s["style_key"], style).strip() if s.get("style_key") else style)
        # Style FIRST by default: CLIP truncates at 77 tokens. `subject_first`
        # keeps a long, specific subject intact instead (used for C01).
        prompt = f"{s['subject'].strip()}, {st}" if s.get("subject_first") else f"{st}, {s['subject'].strip()}"
        t0 = time.time()
        g = torch.Generator().manual_seed(s.get("seed", 1234))
        img = pipe(prompt=prompt, negative_prompt=s.get("negative", neg), width=w, height=h,
                   num_inference_steps=s.get("steps", spec.get("steps", a.steps)), guidance_scale=s.get("cfg", 1.5), generator=g).images[0]
        img.save(out_dir / f"{s['id']}.png")
        json.dump({"id": s["id"], "prompt": prompt, "negative": s.get("negative", neg), "seed": s.get("seed", 1234),
                   "size": [w, h], "steps": s.get("steps", spec.get("steps", a.steps)), "model": MODEL, "model_licence": "Apache-2.0",
                   "lora": LORA, "lora_licence": "OpenRAIL++-M"}, open(out_dir / f"{s['id']}.json", "w"), indent=1)
        print(f"{s['id']}: {time.time()-t0:.0f}s", flush=True)

if __name__ == "__main__":
    main()
