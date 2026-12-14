"""Install/detect Ollama, pull the model, validate it (inference, JSON, tool call), save config."""
from __future__ import annotations
import json, platform, shutil, subprocess, sys, time
import requests
import config
from src.llm.model_selector import detect_hardware, select_model, fallback_chain, PROFILES, ModelProfile
from src.llm.ollama_manager import OllamaLLM, ollama_running, list_local_models, extract_json, LLMError

Log = lambda m: print(m, flush=True)


def ollama_install_hint() -> str:
    if platform.system() == "Windows":
        return ("Ollama is not installed. Setup tries `winget install Ollama.Ollama`. If that fails, install it from "
                "https://ollama.com/download (a normal installer, may ask for permission) and re-run setup.bat.")
    return "Install Ollama from https://ollama.com/download (Linux: curl -fsSL https://ollama.com/install.sh | sh), then re-run setup."


def install_ollama(log=Log) -> bool:
    if shutil.which("ollama"):
        log("Ollama already installed - skipping install.")
        return True
    log("Ollama not found. Attempting automatic install...")
    try:
        if platform.system() == "Windows" and shutil.which("winget"):
            subprocess.run(["winget", "install", "-e", "--id", "Ollama.Ollama", "--accept-package-agreements",
                            "--accept-source-agreements"], check=True)
        elif platform.system() in ("Linux", "Darwin") and shutil.which("curl"):
            subprocess.run("curl -fsSL https://ollama.com/install.sh | sh", shell=True, check=True)
        else:
            log(ollama_install_hint()); return False
    except (subprocess.CalledProcessError, OSError) as e:
        log(f"Automatic install failed ({e}).\n{ollama_install_hint()}")
        return False
    return shutil.which("ollama") is not None or platform.system() == "Windows"  # PATH may need a new shell on Windows


def ensure_server(host: str, log=Log, wait_s: int = 40) -> bool:
    if ollama_running(host):
        return True
    exe = shutil.which("ollama")
    if not exe:
        return False
    log("Starting Ollama service...")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen([exe, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
    for _ in range(wait_s):
        if ollama_running(host): return True
        time.sleep(1)
    return False


def model_present(tag: str, host: str) -> bool:
    names = {m.get("name") for m in list_local_models(host)}
    return tag in names or f"{tag}:latest" in names


def pull_model(tag: str, host: str, log=Log) -> bool:
    """Pull via Ollama's API (resumable; Ollama skips layers it already has - no duplicate downloads)."""
    if model_present(tag, host):
        log(f"Model {tag} already downloaded - skipping."); return True
    log(f"Downloading {tag} ...")
    try:
        with requests.post(f"{host}/api/pull", json={"model": tag, "stream": True}, stream=True, timeout=(10, 3600)) as r:
            r.raise_for_status()
            last = -1
            for line in r.iter_lines():
                if not line: continue
                ev = json.loads(line)
                if ev.get("error"): log(f"Pull error: {ev['error']}"); return False
                if ev.get("total") and ev.get("completed"):
                    pct = int(100 * ev["completed"] / ev["total"])
                    if pct != last and pct % 5 == 0: log(f"  {ev.get('status','')} {pct}%"); last = pct
    except requests.RequestException as e:
        log(f"Download failed: {e}"); return False
    return model_present(tag, host)


TOOL = [{"type": "function", "function": {"name": "record_answer", "description": "Record a numeric answer",
         "parameters": {"type": "object", "properties": {"value": {"type": "integer"}}, "required": ["value"]}}}]


def validate_model(tag: str, host: str, log=Log) -> dict:
    """Run three real checks: plain inference, structured JSON, tool calling."""
    llm = OllamaLLM(tag, host, timeout=300)
    res = {"inference": False, "json": False, "tools": False, "error": None}
    try:
        m = llm.chat([{"role": "user", "content": "Reply with the single word: ready"}])
        res["inference"] = "ready" in m.get("content", "").lower()
        out = llm.json("t", "Return JSON with key 'sum' equal to the sum of the numbers.", {"numbers": [2, 3, 4]})
        res["json"] = int(out.get("sum", -1)) == 9
        m = llm.chat([{"role": "user", "content": "Use the record_answer tool to record the value 7."}], tools=TOOL)
        calls = m.get("tool_calls") or []
        res["tools"] = bool(calls) and calls[0]["function"]["name"] == "record_answer"
    except LLMError as e:
        res["error"] = str(e)
    log(f"Validation for {tag}: {res}")
    return res


def setup_model(log=Log, force_tag: str | None = None) -> dict:
    """Full automatic flow. Returns the saved model status dict."""
    cfg = config.load_config()
    host = cfg["ollama_host"]
    hw = detect_hardware(config.DATA)
    log(f"Hardware: {hw.os}, {hw.ram_gb} GB RAM, GPU={hw.gpu_name or 'none'} "
        f"({hw.gpu_vram_gb or 0} GB VRAM), {hw.disk_free_gb} GB free disk")
    status = {"hardware": hw.to_dict(), "installed": False, "model": None, "validation": None, "tried": []}
    if not install_ollama(log):
        status["error"] = ollama_install_hint(); config.save_config({"model_status": status}); return status
    if not ensure_server(host, log):
        status["error"] = "Ollama is installed but the service did not start. Open the Ollama app, then re-run setup."
        config.save_config({"model_status": status}); return status
    status["installed"] = True
    prof = PROFILES_BY_TAG.get(force_tag) if force_tag else select_model(hw)
    candidates = ([prof] if prof else []) + (fallback_chain(prof) if prof else [])
    if force_tag and not prof:
        candidates = [ModelProfile("custom", force_tag, 0, 0, "?", "?", "check model card", 0, "user chosen")]
    for p in candidates:
        status["tried"].append(p.tag)
        if not pull_model(p.tag, host, log): continue
        v = validate_model(p.tag, host, log)
        if v["inference"] and v["json"]:       # tools are desirable; JSON+inference are required
            status.update(model=p.tag, validation=v, profile=p.__dict__)
            config.save_config({"llm_model": p.tag, "model_status": status,
                                "model_selection": "manual" if force_tag else "auto"})
            log(f"Selected model: {p.tag} (tool calling: {'yes' if v['tools'] else 'NO - agents use JSON mode only'})")
            return status
        log(f"{p.tag} failed validation; trying a smaller fallback.")
    status["error"] = "No candidate model passed validation."
    config.save_config({"model_status": status})
    return status


PROFILES_BY_TAG = {p.tag: p for p in PROFILES.values()}

if __name__ == "__main__":
    s = setup_model()
    sys.exit(0 if s.get("model") else 1)
