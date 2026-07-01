import json
import urllib.error
import urllib.request

from app.core.config import get_settings


class LLMError(RuntimeError):
    pass


def chat_completion(messages: list[dict[str, str]], fallback: str, max_tokens: int = 900) -> str:
    settings = get_settings()
    if not settings.llm_api_key:
        return fallback

    payload = {
        "model": settings.llm_model,
        "messages": messages,
        "temperature": settings.llm_temperature,
        "max_tokens": max_tokens,
    }
    request = urllib.request.Request(
        url=f"{settings.llm_base_url.rstrip('/')}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {settings.llm_api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=35) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise LLMError(str(exc)) from exc

    try:
        content = data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMError(f"Unexpected LLM response: {data}") from exc
    return content or fallback


def safe_chat_completion(messages: list[dict[str, str]], fallback: str, max_tokens: int = 900) -> str:
    try:
        return chat_completion(messages, fallback=fallback, max_tokens=max_tokens)
    except LLMError:
        return fallback


def stream_chat_completion(messages: list[dict[str, str]], fallback: str, max_tokens: int = 900):
    settings = get_settings()
    if not settings.llm_api_key:
        yield fallback
        return

    payload = {
        "model": settings.llm_model,
        "messages": messages,
        "temperature": settings.llm_temperature,
        "max_tokens": max_tokens,
        "stream": True,
    }
    request = urllib.request.Request(
        url=f"{settings.llm_base_url.rstrip('/')}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {settings.llm_api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            for raw_line in response:
                line = raw_line.decode("utf-8").strip()
                if not line or not line.startswith("data:"):
                    continue
                data = line.removeprefix("data:").strip()
                if data == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                    delta = chunk["choices"][0].get("delta", {})
                    content = delta.get("content")
                except (json.JSONDecodeError, KeyError, IndexError, TypeError):
                    continue
                if content:
                    yield content
    except (urllib.error.URLError, TimeoutError):
        yield fallback
