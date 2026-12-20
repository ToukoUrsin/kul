"""Baseline reader: Qwen2.5-VL-7B-Instruct (open weights) on vLLM, same GPU class as Patram, scaled to zero."""
import os, subprocess
import modal

app = modal.App("qwen-baseline")
vol = modal.Volume.from_name("patram-weights", create_if_missing=True)
MODEL_DIR = "/vol/Qwen2.5-VL-7B-Instruct"
HERE = os.path.dirname(os.path.abspath(__file__))


def _envfile(name):
    p = os.path.join(HERE, name)
    if modal.is_local() and os.path.exists(p):
        return [modal.Secret.from_dict(dict(l.strip().split("=", 1) for l in open(p) if "=" in l))]
    return [modal.Secret.from_dict({})]


image = (modal.Image.from_registry("vllm/vllm-openai:v0.30.0", add_python=None).entrypoint([])
         .run_commands("ln -sf $(which python3) /usr/local/bin/python"))


@app.function(image=image, volumes={"/vol": vol}, timeout=3600, secrets=_envfile(".hf.env"))
def download():
    from huggingface_hub import snapshot_download
    snapshot_download("Qwen/Qwen2.5-VL-7B-Instruct", local_dir=MODEL_DIR)
    vol.commit()
    return sorted(os.listdir(MODEL_DIR))


@app.function(image=image, gpu="L40S", volumes={"/vol": vol}, timeout=3600, scaledown_window=180,
              max_containers=1, secrets=_envfile(".api.env"))
@modal.concurrent(max_inputs=32)
@modal.web_server(8000, startup_timeout=900)
def serve():
    cmd = ["vllm", "serve", MODEL_DIR, "--served-model-name", "patram", "--port", "8000", "--dtype", "bfloat16",
           "--max-model-len", "16384", "--gpu-memory-utilization", "0.92", "--max-num-batched-tokens", "8192",
           "--limit-mm-per-prompt", '{"image": 3, "video": 0}', "--max-logprobs", "20",
           "--mm-processor-kwargs", '{"max_pixels": 3211264}']
    if os.environ.get("VLLM_API_KEY"):
        cmd += ["--api-key", os.environ["VLLM_API_KEY"]]
    subprocess.Popen(cmd)
