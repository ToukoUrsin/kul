"""Make vLLM 0.30.0 aware of the `patram15` architecture by patching two of its files.

launch_vllm.sh runs this inside the vLLM image on COPIES of the two files (VLLM_SITE points at the copy) and mounts the
copies over the originals, so the container never needs write access to site-packages (works for root and non-root).
Without VLLM_SITE it patches the installed vLLM in place, which needs a root container.
"""
import os
import re
import pathlib

SITE = pathlib.Path(os.environ.get("VLLM_SITE", "/usr/local/lib/python3.12/dist-packages/vllm"))

# 1) Register the architecture (the model file itself is mounted as models/patram15.py).
registry = SITE / "model_executor/models/registry.py"
text = registry.read_text()
if "Patram15ForConditionalGeneration" not in text:
    # Insert next to the existing entry of the architecture this one derives from.
    text, n = re.subn(
        r'^(\s*)("Mo[l]mo2ForConditionalGeneration":.*\n)',
        lambda m: m.group(0)
        + f'{m.group(1)}"Patram15ForConditionalGeneration": ("patram15", "Patram15ForConditionalGeneration"),\n',
        text,
        flags=re.M,
    )
    assert n == 1, "registry anchor not found"
    registry.write_text(text)

# 2) Image tokens attend to each other bidirectionally for this model type.
convertor = SITE / "transformers_utils/model_arch_config_convertor.py"
text = convertor.read_text()
if '"patram15"' not in text:
    assert '            "gemma3",\n' in text, "convertor anchor not found"
    convertor.write_text(text.replace('            "gemma3",\n', '            "gemma3",\n            "patram15",\n', 1))
print("patram15 registered")