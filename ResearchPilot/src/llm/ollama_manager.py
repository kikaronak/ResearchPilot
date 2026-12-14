"""LLM clients. OllamaLLM talks to a local Ollama server only (never a cloud API)."""
from __future__ import annotations
import json, re, time
import requests
from src.security.prompt_protection import GUARD_SYSTEM_NOTE


class LLMError(RuntimeError):
    pass


def extract_json(text: str) -> dict:
    """Parse JSON from model output, tolerating <think> blocks and code fences."""
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S).strip()
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    while start != -1:
        depth = 0
        for i in range(start, len(text)):
            depth += (text[i] == "{") - (text[i] == "}")
            if depth == 0:
                try:
                    return json.loads(text[start:i + 1])
                except json.JSONDecodeError:
                    break
        start = text.find("{", start + 1)
    raise LLMError("Model did not return parseable JSON")


class BaseLLM:
    name = "base"
    local = True

    def json(self, task: str, instructions: str, payload: dict, retries: int = 2) -> dict:
        raise NotImplementedError

    def text(self, task: str, instructions: str, payload: dict) -> str:
        raise NotImplementedError


class OllamaLLM(BaseLLM):
    def __init__(self, model: str, host: str = "http://localhost:11434", timeout: int = 600, num_ctx: int = 8192):
        self.model, self.host, self.timeout, self.num_ctx = model, host.rstrip("/"), timeout, num_ctx
        self.name = f"ollama:{model}"

    # ---- low level -----------------------------------------------------------------
    def chat(self, messages, fmt=None, tools=None, temperature=0.1) -> dict:
        body = {"model": self.model, "messages": messages, "stream": False, "think": False,
                "options": {"temperature": temperature, "num_ctx": self.num_ctx}}
        if fmt: body["format"] = fmt
        if tools: body["tools"] = tools
        try:
            r = requests.post(f"{self.host}/api/chat", json=body, timeout=self.timeout)
            r.raise_for_status()
        except requests.RequestException as e:
            raise LLMError(f"Ollama request failed: {e}") from e
        return r.json().get("message", {})

    def _messages(self, instructions, payload):
        sys = f"{GUARD_SYSTEM_NOTE}\n\n{instructions}"
        return [{"role": "system", "content": sys},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}]

    # ---- high level ----------------------------------------------------------------
    def json(self, task, instructions, payload, retries=2):
        msgs = self._messages(instructions + "\nRespond with a single valid JSON object and nothing else.", payload)
        last = None
        for _ in range(retries + 1):
            msg = self.chat(msgs, fmt="json")
            try:
                return extract_json(msg.get("content", ""))
            except LLMError as e:
                last = e
                msgs.append({"role": "assistant", "content": msg.get("content", "")})
                msgs.append({"role": "user", "content": "That was not valid JSON. Return only the JSON object."})
        raise last

    def text(self, task, instructions, payload):
        msg = self.chat(self._messages(instructions, payload), temperature=0.2)
        return re.sub(r"<think>.*?</think>", "", msg.get("content", ""), flags=re.S).strip()


def ollama_running(host="http://localhost:11434") -> bool:
    try:
        return requests.get(f"{host}/api/tags", timeout=2).status_code == 200
    except requests.RequestException:
        return False


def list_local_models(host="http://localhost:11434") -> list[dict]:
    try:
        r = requests.get(f"{host}/api/tags", timeout=3)
        r.raise_for_status()
        return r.json().get("models", [])
    except requests.RequestException:
        return []


def get_llm(cfg: dict) -> BaseLLM:
    """Return the configured local LLM. Falls back to extractive mode ONLY if explicitly allowed."""
    model = cfg.get("llm_model")
    if model and ollama_running(cfg["ollama_host"]):
        return OllamaLLM(model, cfg["ollama_host"])
    if cfg.get("allow_extractive_fallback"):
        from src.llm.extractive_llm import ExtractiveLLM
        return ExtractiveLLM()
    raise LLMError("No local LLM available. Run setup (scripts/setup.py) or start Ollama. "
                   "No cloud API is used as a fallback.")
