"""Patram 1.5 on vLLM 0.30.0 (BharatGen's patch), served on one Modal GPU, scaled to zero when idle."""
import os, subprocess
import modal

APP = "patram-serve"
app = modal.App(APP)
vol = modal.Volume.from_name("patram-weights", create_if_missing=True)
MODEL_DIR = "/vol/Patram1.5-7B"
SITE = "/usr/local/lib/python3.12/dist-packages/vllm"
HERE = os.path.dirname(os.path.abspath(__file__))

def _envfile(name):
    # Read the secret from a gitignored local file at deploy time; inside the container the object is hydrated by id.
    p = os.path.join(HERE, name)
    if modal.is_local() and os.path.exists(p):
        return [modal.Secret.from_dict(dict(l.strip().split("=", 1) for l in open(p) if "=" in l))]
    return [modal.Secret.from_dict({})]

image = (
    modal.Image.from_registry("vllm/vllm-openai:v0.30.0", add_python=None)
    .entrypoint([])
    .run_commands("ln -sf $(which python3) /usr/local/bin/python")
    .run_commands("python3 -m pip install 'huggingface_hub[hf_transfer]'")
    .env({"HF_HUB_ENABLE_HF_TRANSFER": "1"})
    .add_local_dir(os.path.join(HERE, "vllm_patch"), "/patram_patch", copy=True)
    .run_commands(
        f"cp /patram_patch/patram15_vllm0.30.0_patched.py {SITE}/model_executor/models/patram15.py",
        f"VLLM_SITE={SITE} python3 /patram_patch/register_arch.py",
    )
)

@app.function(image=image, volumes={"/vol": vol}, timeout=3600, secrets=_envfile(".hf.env"))
def download():
    from huggingface_hub import snapshot_download
    snapshot_download("bharatgenai/Patram1.5-7B", local_dir=MODEL_DIR, token=os.environ["HF_TOKEN"])
    vol.commit()
    return sorted(os.listdir(MODEL_DIR))

GPU = os.environ.get("PATRAM_GPU", "L40S")

@app.function(image=image, gpu=GPU, volumes={"/vol": vol}, timeout=3600, scaledown_window=180,
              max_containers=1, secrets=_envfile(".api.env"))
@modal.concurrent(max_inputs=32)
@modal.web_server(8000, startup_timeout=900)
def serve():
    cmd = [
        "vllm", "serve", MODEL_DIR, "--served-model-name", "patram", "--port", "8000",
        "--dtype", "bfloat16", "--max-model-len", os.environ.get("MAX_LEN", "16384"),
        "--gpu-memory-utilization", "0.92", "--max-num-batched-tokens", os.environ.get("MAX_BATCHED", "8192"),
        "--limit-mm-per-prompt", '{"image": 3, "video": 0}',
        "--chat-template", "/patram_patch/chat_template_trained.jinja",
        "--trust-remote-code", "--max-logprobs", "20",
    ]
    if os.environ.get("VLLM_API_KEY"):
        cmd += ["--api-key", os.environ["VLLM_API_KEY"]]
    subprocess.Popen(cmd)
