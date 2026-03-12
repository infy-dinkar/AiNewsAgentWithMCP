"""
core/llm_client.py
──────────────────
Uniform LLM client supporting Groq, OpenRouter, and Ollama.

Usage:
    from core.llm_client import ask_llm
    reply = ask_llm(system_prompt="...", user_prompt="...")
"""

import json
from typing import Optional

import requests
from tenacity import retry, stop_after_attempt, wait_exponential

import core.config as cfg
from core.logger import get_logger

log = get_logger("llm_client")


# ── Helpers ───────────────────────────────────────────────────────────────────

def _clean_response(text: str) -> str:
    """Strip markdown fences and extra whitespace from LLM output."""
    text = text.strip()
    # Remove markdown code fences
    text = text.strip("`").strip()
    return text


# ── Groq ──────────────────────────────────────────────────────────────────────

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def _call_groq(system_prompt: str, user_prompt: str, max_tokens: int) -> str:
    try:
        from groq import Groq  # type: ignore

        client = Groq(api_key=cfg.GROQ_API_KEY)
        response = client.chat.completions.create(
            model=cfg.GROQ_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=max_tokens,
            temperature=0.4,
        )
        return _clean_response(response.choices[0].message.content or "")
    except Exception as e:
        log.warning(f"Groq call failed: {e}")
        raise


# ── OpenRouter ────────────────────────────────────────────────────────────────

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def _call_openrouter(system_prompt: str, user_prompt: str, max_tokens: int) -> str:
    try:
        from openai import OpenAI  # type: ignore

        client = OpenAI(
            api_key=cfg.OPENROUTER_API_KEY,
            base_url=cfg.OPENROUTER_BASE_URL,
        )
        response = client.chat.completions.create(
            model=cfg.OPENROUTER_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=max_tokens,
            temperature=0.4,
        )
        return _clean_response(response.choices[0].message.content or "")
    except Exception as e:
        log.warning(f"OpenRouter call failed: {e}")
        raise


# ── Ollama ────────────────────────────────────────────────────────────────────

@retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=1, min=2, max=8))
def _call_ollama(system_prompt: str, user_prompt: str, max_tokens: int) -> str:
    try:
        payload = {
            "model": cfg.OLLAMA_MODEL,
            "prompt": f"{system_prompt}\n\n{user_prompt}",
            "stream": False,
            "options": {"num_predict": max_tokens},
        }
        resp = requests.post(
            f"{cfg.OLLAMA_BASE_URL}/api/generate",
            json=payload,
            timeout=60,
        )
        resp.raise_for_status()
        return _clean_response(resp.json().get("response", ""))
    except Exception as e:
        log.warning(f"Ollama call failed: {e}")
        raise


# ── Public API ────────────────────────────────────────────────────────────────

def ask_llm(
    user_prompt: str,
    system_prompt: str = "You are a professional financial news assistant.",
    max_tokens: int = 512,
    provider: Optional[str] = None,
) -> str:
    """
    Call the configured LLM provider and return the text response.

    Falls back through chain: configured provider → groq → openrouter → ollama
    until one succeeds or all fail.
    """
    provider = provider or cfg.LLM_PROVIDER
    log.info(f"Calling LLM [{provider}] | prompt_len={len(user_prompt)}")

    providers = {
        "groq": _call_groq,
        "openrouter": _call_openrouter,
        "ollama": _call_ollama,
    }

    # Build fallback order starting with configured provider
    order = [provider] + [p for p in providers if p != provider]

    last_error: Exception | None = None
    for p in order:
        fn = providers.get(p)
        if fn is None:
            continue
        # Skip if no API key configured
        if p == "groq" and not cfg.GROQ_API_KEY:
            continue
        if p == "openrouter" and not cfg.OPENROUTER_API_KEY:
            continue
        try:
            result = fn(system_prompt, user_prompt, max_tokens)
            if result:
                log.info(f"LLM [{p}] responded successfully")
                return result
        except Exception as e:
            last_error = e
            log.warning(f"LLM [{p}] failed, trying next provider")
            continue

    raise RuntimeError(
        f"All LLM providers failed. Last error: {last_error}"
    )
