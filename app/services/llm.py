"""LLM backends. All expose generate(messages) -> str, where messages use the chat format
[{"role": "system"|"user"|"assistant", "content": "..."}].

  local      - Hugging Face model running on your PC with transformers (default Qwen2.5-1.5B-Instruct)
  hf_api     - Hugging Face Inference API (needs HF_TOKEN in .env)
  extractive - no model: returns the best document passage (quick checks and tests)
"""
import logging
import re
import threading
from functools import lru_cache

from app import config

logger = logging.getLogger("support_agent")


class LLMError(RuntimeError):
    pass


class LocalLLM:
    def __init__(self, model_name: str):
        try:
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer
        except ImportError as exc:
            raise LLMError("transformers/torch are not installed. Run: pip install -r requirements.txt") from exc
        logger.info("Loading LLM %s (first run downloads it; this can take a few minutes)...", model_name)
        self._torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForCausalLM.from_pretrained(model_name, torch_dtype="auto")
        self.model.eval()
        self._lock = threading.Lock()  # one generation at a time on CPU

    def generate(self, messages: list[dict]) -> str:
        prompt = self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = self.tokenizer(prompt, return_tensors="pt").to(self.model.device)
        with self._lock, self._torch.no_grad():
            out = self.model.generate(
                **inputs,
                max_new_tokens=config.MAX_NEW_TOKENS,
                do_sample=False,
                repetition_penalty=1.05,
                pad_token_id=self.tokenizer.eos_token_id,
            )
        new_tokens = out[0][inputs["input_ids"].shape[1]:]
        return self.tokenizer.decode(new_tokens, skip_special_tokens=True).strip()


class HFApiLLM:
    def __init__(self, model_name: str, token: str):
        if not token:
            raise LLMError("LLM_BACKEND=hf_api needs HF_TOKEN in your .env file.")
        from huggingface_hub import InferenceClient

        self.client = InferenceClient(model=model_name, token=token, timeout=120)

    def generate(self, messages: list[dict]) -> str:
        try:
            res = self.client.chat_completion(messages=messages, max_tokens=config.MAX_NEW_TOKENS, temperature=0.1)
            return res.choices[0].message.content.strip()
        except Exception as exc:
            raise LLMError(f"Hugging Face API error: {type(exc).__name__}: {exc}") from exc


class ExtractiveLLM:
    """No-model fallback. Reads the task marker in the system prompt and quotes the first context chunk."""

    def generate(self, messages: list[dict]) -> str:
        system = messages[0]["content"]
        if "TASK:NO_INFO" in system:
            return ("I'm sorry, I don't have that information in our knowledge base. "
                    "I've passed your question to a human support agent who will follow up.")
        if "TASK:HANDOFF" in system:
            return "Of course. I've created a ticket and a human support agent will contact you soon."
        user = messages[-1]["content"]
        acct = re.search(r"ACCOUNT DATA:\n(.+?)\n\nCUSTOMER QUESTION:", user, re.S)
        if acct and acct.group(1).strip() != "(none)":  # account facts (orders) win over documents
            return acct.group(1).strip()
        m = re.search(r"\[1\][^\n]*\n(.+?)(?:\n\n\[2\]|\n\nACCOUNT DATA:|\n\nCUSTOMER QUESTION:)", user, re.S)
        if m:
            return f"{m.group(1).strip()} [1]"
        m = re.search(r"ACCOUNT DATA:\n(.+?)\n\nCUSTOMER QUESTION:", user, re.S)
        return m.group(1).strip() if m else "NO_ANSWER"


@lru_cache(maxsize=1)
def get_llm():
    backend = config.LLM_BACKEND
    if backend == "extractive":
        return ExtractiveLLM()
    if backend == "hf_api":
        return HFApiLLM(config.HF_API_MODEL, config.HF_TOKEN)
    if backend == "local":
        return LocalLLM(config.LLM_MODEL)
    raise LLMError(f"Unknown LLM_BACKEND '{backend}'. Use local, hf_api or extractive.")
