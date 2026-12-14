"""Hardware detection and automatic model selection.

Licence notes (recorded from the model publishers' pages as known when this was written; the
installer UI shows them so a user can check): Qwen3 dense models are released under Apache-2.0.
These are *open-weight* models; "open-weight" is not the same as "open-source" (training data and
code are not fully released). Gemma models use Google's Gemma Terms of Use (not an OSI licence).
"""
from __future__ import annotations
import platform, shutil, subprocess
from dataclasses import dataclass, asdict
from pathlib import Path

try:
    import psutil
except ImportError:  # pragma: no cover
    psutil = None


@dataclass
class Hardware:
    os: str
    cpu: str
    cpu_cores: int
    ram_gb: float
    gpu_name: str | None
    gpu_vram_gb: float | None
    disk_free_gb: float
    ollama_installed: bool

    def to_dict(self): return asdict(self)


@dataclass(frozen=True)
class ModelProfile:
    tier: str
    tag: str
    approx_download_gb: float
    min_ram_gb: float
    params: str
    quant: str
    licence: str
    context: int
    note: str


# Ordered strongest -> weakest within each tier; each tier's fallback is the next-lower tier.
PROFILES = {
    "high": ModelProfile("high", "qwen3:14b", 9.3, 24, "14B", "Q4_K_M", "Apache-2.0 (open-weight)", 40960,
                         "Best reasoning/tool-calling here; wants >=24 GB RAM or >=12 GB VRAM."),
    "medium": ModelProfile("medium", "qwen3:8b", 5.2, 12, "8B", "Q4_K_M", "Apache-2.0 (open-weight)", 40960,
                           "Strong structured output and tool calling at laptop-class RAM."),
    "low": ModelProfile("low", "qwen3:4b", 2.6, 6, "4B", "Q4_K_M", "Apache-2.0 (open-weight)", 40960,
                        "Smallest tier that still handles JSON + tools reasonably."),
    "minimal": ModelProfile("minimal", "qwen3:1.7b", 1.4, 3.5, "1.7B", "Q4_K_M", "Apache-2.0 (open-weight)", 40960,
                            "Last-resort fallback; weaker research quality."),
}
ORDER = ["high", "medium", "low", "minimal"]


def _run(cmd: list[str], timeout=6) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout.strip()
    except Exception:
        return ""


def detect_hardware(path: str | Path = ".") -> Hardware:
    ram = (psutil.virtual_memory().total / 1024**3) if psutil else 0.0
    if not ram:
        try:
            import os
            ram = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024**3
        except (ValueError, OSError, AttributeError):
            ram = 0.0
    cpu = platform.processor() or platform.machine()
    gpu_name = vram = None
    if shutil.which("nvidia-smi"):
        out = _run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"])
        if out:
            name, _, mem = out.splitlines()[0].partition(",")
            gpu_name = name.strip()
            try: vram = float(mem.strip()) / 1024
            except ValueError: vram = None
    import os
    return Hardware(platform.system(), cpu, os.cpu_count() or 1, round(ram, 1), gpu_name,
                    round(vram, 1) if vram else None, round(shutil.disk_usage(path).free / 1024**3, 1),
                    shutil.which("ollama") is not None)


def choose_tier(hw: Hardware) -> str:
    """Pick the strongest tier that fits comfortably (leaves headroom for OS + embeddings)."""
    vram = hw.gpu_vram_gb or 0
    if (hw.ram_gb >= 24 or vram >= 12) and hw.disk_free_gb >= 20:
        return "high"
    if (hw.ram_gb >= 12 or vram >= 8) and hw.disk_free_gb >= 12:
        return "medium"
    if hw.ram_gb >= 6 and hw.disk_free_gb >= 8:
        return "low"
    return "minimal"


def select_model(hw: Hardware) -> ModelProfile:
    return PROFILES[choose_tier(hw)]


def fallback_chain(profile: ModelProfile) -> list[ModelProfile]:
    i = ORDER.index(profile.tier)
    return [PROFILES[t] for t in ORDER[i + 1:]]
