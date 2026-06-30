import json
from typing import Protocol

from complexity_rater.models import Complexity, Rating, Task
from complexity_rater.parsing import RatingParseError, parse_rating_payload
from complexity_rater.prompts import load_prompt
from complexity_rater.retry import call_with_retry
from complexity_rater.env import load_local_env


DEFAULT_MODEL = "claude-sonnet-4-6"
DEFAULT_PROMPT_VERSION = "v2"
DEFAULT_MAX_TOKENS = 300


class RatingAPIError(RuntimeError):
    pass


class ClaudeMessagesClient(Protocol):
    def create(self, **kwargs: object) -> object: ...


class ClaudeClient(Protocol):
    messages: ClaudeMessagesClient


def rate_complexity(
    task: Task | str,
    *,
    prompt_version: str = DEFAULT_PROMPT_VERSION,
    model: str = DEFAULT_MODEL,
    client: ClaudeClient | None = None,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    retry_attempts: int = 3,
    repair_malformed: bool = True,
) -> Rating:
    task_model = task if isinstance(task, Task) else Task(description=task)
    anthropic_client = client or _default_client()

    prompt = load_prompt(prompt_version)
    raw_response = _call_claude(
        anthropic_client,
        model=model,
        system_prompt=prompt,
        user_content=_format_task(task_model),
        max_tokens=max_tokens,
        retry_attempts=retry_attempts,
    )

    try:
        payload = parse_rating_payload(raw_response)
        return Rating(**payload.model_dump(), raw_response=raw_response)
    except RatingParseError as parse_error:
        if repair_malformed:
            repaired = _try_repair_response(
                anthropic_client,
                model=model,
                raw_response=raw_response,
                retry_attempts=retry_attempts,
            )
            if repaired is not None:
                return repaired

        return Rating(
            complexity=Complexity.MEDIUM,
            confidence=0.2,
            rationale=(
                "Returned a conservative fallback because the model response "
                "could not be parsed into the expected schema."
            ),
            raw_response=f"{raw_response}\n\nParse error: {parse_error}",
        )


def _call_claude(
    client: ClaudeClient,
    *,
    model: str,
    system_prompt: str,
    user_content: str,
    max_tokens: int,
    retry_attempts: int,
) -> str:
    def operation() -> object:
        return client.messages.create(
            model=model,
            max_tokens=max_tokens,
            temperature=0,
            system=system_prompt,
            messages=[{"role": "user", "content": user_content}],
        )

    try:
        message = call_with_retry(operation, attempts=retry_attempts)
    except Exception as exc:
        raise RatingAPIError(f"Claude API request failed: {exc}") from exc

    text = _message_text(message)
    if not text:
        raise RatingAPIError("Claude API response did not contain text content.")
    return text


def _try_repair_response(
    client: ClaudeClient,
    *,
    model: str,
    raw_response: str,
    retry_attempts: int,
) -> Rating | None:
    repair_prompt = (
        "Convert the malformed response into valid JSON for this exact schema. "
        "Return only JSON with keys complexity, confidence, and rationale. "
        'complexity must be exactly "low", "medium", or "high"; confidence must '
        "be a number from 0.0 to 1.0; rationale must be one or two concise sentences."
    )

    try:
        repaired_raw = _call_claude(
            client,
            model=model,
            system_prompt=repair_prompt,
            user_content=_format_repair_input(raw_response),
            max_tokens=300,
            retry_attempts=retry_attempts,
        )
        payload = parse_rating_payload(repaired_raw)
    except (RatingAPIError, RatingParseError):
        return None

    combined_raw = (
        "Initial response:\n"
        f"{raw_response}\n\n"
        "Repair response:\n"
        f"{repaired_raw}"
    )
    return Rating(**payload.model_dump(), raw_response=combined_raw)


def _format_task(task: Task) -> str:
    payload = task.model_dump(mode="json")
    return "<task_input>\n" + _json_dumps(payload) + "\n</task_input>"


def _format_repair_input(raw_response: str) -> str:
    return "<repair_input>\n" + _json_dumps({"malformed_response": raw_response}) + "\n</repair_input>"


def _json_dumps(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)


def _default_client() -> ClaudeClient:
    try:
        from anthropic import Anthropic
    except ModuleNotFoundError as exc:
        raise RatingAPIError(
            "The anthropic package is not installed. Run `pip install -r requirements.txt`."
        ) from exc
    load_local_env()
    return Anthropic()


def _message_text(message: object) -> str:
    chunks: list[str] = []
    for block in getattr(message, "content", []):
        text = getattr(block, "text", None)
        if text:
            chunks.append(text)
        elif isinstance(block, dict) and block.get("type") == "text":
            chunks.append(str(block.get("text", "")))
    return "\n".join(chunk for chunk in chunks if chunk).strip()
