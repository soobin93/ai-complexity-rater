from pathlib import Path


PROMPT_FILES = {
    "v1": "complexity_rater_v1.md",
    "v2": "complexity_rater_v2.md",
}


class PromptNotFoundError(ValueError):
    pass


def prompt_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "prompts"


def available_prompt_versions() -> tuple[str, ...]:
    return tuple(PROMPT_FILES)


def load_prompt(version: str = "v1") -> str:
    try:
        filename = PROMPT_FILES[version]
    except KeyError as exc:
        versions = ", ".join(available_prompt_versions())
        raise PromptNotFoundError(
            f"Unknown prompt version '{version}'. Available versions: {versions}"
        ) from exc

    path = prompt_dir() / filename
    try:
        return path.read_text(encoding="utf-8").strip()
    except FileNotFoundError as exc:
        raise PromptNotFoundError(
            f"Prompt file for version '{version}' was not found at {path}"
        ) from exc
