"""Local-only inference adapter with bounded concurrency and validated JSON output."""

import ipaddress
import json
import logging
import re
import threading
import time
from typing import Any, Protocol, TypeVar
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel, ValidationError

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)
MAX_LLM_RESPONSE_BYTES = 2 * 1024 * 1024


class LLMError(ValueError):
    """Inference is unavailable or failed its structured output contract."""


class LLMProvider(Protocol):
    def health(self) -> dict[str, Any]: ...

    def generate_json(self, system: str, prompt: str, schema: type[T]) -> T: ...


def validate_local_url(value: str) -> str:
    if any(character.isspace() or ord(character) < 32 for character in value):
        raise ValueError("LLM_BASE_URL must not contain whitespace or control characters")
    parsed = urlparse(value)
    if parsed.scheme != "http" or parsed.username or parsed.password:
        raise ValueError("LLM_BASE_URL must be an uncredentialed local HTTP URL")
    hostname = parsed.hostname or ""
    if hostname != "localhost":
        try:
            if not ipaddress.ip_address(hostname).is_loopback:
                raise ValueError("Only loopback inference servers are allowed")
        except ValueError as exc:
            raise ValueError("LLM_BASE_URL must use localhost or a loopback IP") from exc
    if parsed.query or parsed.fragment:
        raise ValueError("Unexpected query or fragment in LLM_BASE_URL")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Invalid local inference port") from exc
    if port is not None and not 1 <= port <= 65535:
        raise ValueError("Invalid local inference port")
    return value.rstrip("/")


class LocalLLMProvider:
    def __init__(
        self,
        provider: str = "llama_cpp",
        base_url: str = "http://127.0.0.1:8080/v1",
        model: str = "orgdiff-qwen",
        context_size: int = 4096,
        timeout: float = 180,
        max_output_tokens: int = 1800,
        max_concurrency: int = 1,
        api_key: str = "",
        transport: httpx.BaseTransport | None = None,
    ):
        aliases = {"llamacpp": "llama_cpp", "openai_compatible": "lmstudio"}
        self.provider = aliases.get(provider, provider)
        if self.provider not in {"llama_cpp", "lmstudio", "ollama"}:
            raise ValueError("Unknown local LLM provider")
        self.base_url = validate_local_url(base_url)
        self.model = model
        if context_size < 1024 or max_output_tokens < 1 or context_size - max_output_tokens < 512:
            raise ValueError("Reserve at least 512 context tokens beyond the output budget")
        if timeout <= 0 or not 1 <= max_concurrency <= 2:
            raise ValueError("Invalid local inference timeout or concurrency")
        self.context_size = context_size
        self.timeout = timeout
        self.max_output_tokens = max_output_tokens
        self.semaphore = threading.BoundedSemaphore(max_concurrency)
        self.transport = transport
        self.api_key = api_key
        self.latencies: list[float] = []

    def _client(self, timeout: float | None = None) -> httpx.Client:
        # Ignore machine proxies, redirects and credential environment variables.
        return httpx.Client(
            timeout=timeout or self.timeout,
            trust_env=False,
            follow_redirects=False,
            transport=self.transport,
            headers={"Authorization": f"Bearer {self.api_key}"} if self.api_key else {},
        )

    def _request_json(
        self, client: httpx.Client, method: str, path: str, body: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        # Read bounded raw bytes. Reject compression rather than allowing an HTTP
        # decompressor to allocate a large expansion before the limit is checked.
        with client.stream(
            method, self.base_url + path, json=body, headers={"Accept-Encoding": "identity"}
        ) as response:
            response.raise_for_status()
            if response.headers.get("content-encoding", "identity").lower() not in {"", "identity"}:
                raise LLMError(
                    "Сжатые ответы inference server не поддерживаются. Используйте identity encoding."
                )
            length = response.headers.get("content-length")
            if length is not None and (
                not length.isascii()
                or not length.isdecimal()
                or int(length) > MAX_LLM_RESPONSE_BYTES
            ):
                raise LLMError("Ответ inference server превышает допустимый размер.")
            content = bytearray()
            chunks = (response.content,) if response.is_stream_consumed else response.iter_raw()
            for chunk in chunks:
                if len(content) + len(chunk) > MAX_LLM_RESPONSE_BYTES:
                    raise LLMError("Ответ inference server превышает допустимый размер.")
                content.extend(chunk)
        payload = json.loads(content)
        if not isinstance(payload, dict):
            raise LLMError("Inference server вернул JSON неверного типа.")
        return payload

    def health(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "available": False,
            "model_available": False,
            "provider": self.provider,
            "model": self.model,
            "base_url": self.base_url,
            "models": [],
        }
        try:
            path = "/api/tags" if self.provider == "ollama" else "/models"
            with self._client(timeout=4) as client:
                payload = self._request_json(client, "GET", path)
            models = (
                [item.get("name", "") for item in payload.get("models", [])]
                if self.provider == "ollama"
                else [item.get("id", "") for item in payload.get("data", [])]
            )
            result.update(
                available=True,
                models=models,
                model_available=self.model in models,
                message="Модель доступна."
                if self.model in models
                else "Сервер доступен, выбранная модель не загружена.",
            )
        except (httpx.HTTPError, ValueError, TypeError, AttributeError, RecursionError):
            result["message"] = (
                "Локальный inference server недоступен. Проверьте его запуск и адрес."
            )
        return result

    def complete_json(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
        # A conservative character bound avoids unbounded prompts. This is not a tokenizer.
        if (
            len(system) + len(user) + len(json.dumps(schema))
            > (self.context_size - self.max_output_tokens) * 3
        ):
            raise LLMError("Запрос превышает бюджет контекста. Уменьшите размер фрагмента.")
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user + "\n/no_think"},
        ]
        if self.provider == "ollama":
            path = "/api/chat"
            body = {
                "model": self.model,
                "messages": messages,
                "stream": False,
                "think": False,
                "format": schema,
                "options": {
                    "num_ctx": self.context_size,
                    "num_predict": self.max_output_tokens,
                    "temperature": 0.1,
                    "seed": 42,
                },
            }
        else:
            path = "/chat/completions"
            body = {
                "model": self.model,
                "messages": messages,
                "stream": False,
                "temperature": 0.1,
                "seed": 42,
                "max_tokens": self.max_output_tokens,
                "chat_template_kwargs": {"enable_thinking": False},
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {"name": "orgdiff_result", "strict": True, "schema": schema},
                },
            }
        acquired = self.semaphore.acquire(timeout=self.timeout)
        if not acquired:
            raise LLMError("Локальная модель занята. Повторите запрос позднее.")
        started = time.perf_counter()
        try:
            for attempt in range(2):
                try:
                    with self._client() as client:
                        payload = self._request_json(client, "POST", path, body)
                    if self.provider == "ollama":
                        content = payload["message"]["content"]
                    else:
                        choice = payload["choices"][0]
                        if choice.get("finish_reason") == "length":
                            raise LLMError(
                                "Ответ модели обрезан. Уменьшите фрагмент или увеличьте лимит ответа."
                            )
                        content = choice["message"]["content"]
                    # Reasoning is neither logged nor persisted. Accept only the final answer.
                    content = re.sub(
                        r"<think>.*?</think>", "", content, flags=re.DOTALL | re.IGNORECASE
                    ).strip()
                    if content.startswith("```"):
                        content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content)
                    result = json.loads(content)
                    if not isinstance(result, dict):
                        raise LLMError("Модель вернула JSON неверного типа.")
                    return result
                except (httpx.ConnectError, httpx.ReadError) as exc:
                    if attempt == 0:
                        time.sleep(0.3)
                        continue
                    raise LLMError("Нет соединения с локальной моделью.") from exc
                except httpx.TimeoutException as exc:
                    # Retrying a long generation would double resource usage; surface timeout.
                    raise LLMError("Истёк таймаут локальной модели.") from exc
                except httpx.HTTPStatusError as exc:
                    if exc.response.status_code in {429, 502, 503, 504} and attempt == 0:
                        time.sleep(0.3)
                        continue
                    raise LLMError(
                        "Локальная модель вернула ошибку HTTP; проверьте её доступность."
                    ) from exc
                except (
                    httpx.HTTPError,
                    KeyError,
                    IndexError,
                    TypeError,
                    json.JSONDecodeError,
                    RecursionError,
                ) as exc:
                    raise LLMError(
                        "Модель не вернула корректный structured JSON; проверьте настройки сервера."
                    ) from exc
            raise LLMError("Локальная модель временно недоступна.")
        finally:
            latency = time.perf_counter() - started
            self.latencies.append(latency)
            logger.info(
                "llm_request",
                extra={
                    "latency_seconds": round(latency, 3),
                    "provider": self.provider,
                    "model": self.model,
                },
            )
            self.semaphore.release()

    def generate_json(self, system: str, prompt: str, schema: type[T]) -> T:
        result = self.complete_json(system, prompt, schema.model_json_schema())
        try:
            return schema.model_validate(result)
        except ValidationError as exc:
            raise LLMError("Structured JSON модели не соответствует схеме.") from exc


def get_provider(settings: Any) -> LocalLLMProvider:
    return LocalLLMProvider(
        provider=settings.llm_provider,
        base_url=settings.llm_base_url,
        model=settings.llm_model,
        context_size=settings.llm_context_size,
        timeout=settings.llm_timeout,
        max_output_tokens=settings.llm_max_output_tokens,
        max_concurrency=settings.llm_max_concurrency,
        api_key=getattr(settings, "llm_api_key", ""),
    )
