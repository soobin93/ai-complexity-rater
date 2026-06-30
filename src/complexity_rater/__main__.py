import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from complexity_rater import Task, rate_complexity
from complexity_rater.rater import DEFAULT_MODEL, DEFAULT_PROMPT_VERSION, RatingAPIError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m complexity_rater",
        description="Rate a coding task as low, medium, or high complexity.",
    )
    parser.add_argument("description", help="Natural-language task description.")
    parser.add_argument(
        "--context",
        help="Optional JSON object with structured context such as files or stack details.",
    )
    parser.add_argument(
        "--context-file",
        type=Path,
        help="Optional path to a JSON file containing structured context.",
    )
    parser.add_argument(
        "--prompt-version",
        default=DEFAULT_PROMPT_VERSION,
        help=f"Prompt version to use. Default: {DEFAULT_PROMPT_VERSION}.",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help=f"Claude model to use. Default: {DEFAULT_MODEL}.",
    )
    parser.add_argument(
        "--no-repair",
        action="store_true",
        help="Disable one-shot repair for malformed model responses.",
    )
    args = parser.parse_args(argv)

    try:
        context = _load_context(args.context, args.context_file)
        task = Task(description=args.description, context=context)
        rating = rate_complexity(
            task,
            prompt_version=args.prompt_version,
            model=args.model,
            repair_malformed=not args.no_repair,
        )
    except (ValueError, ValidationError, RatingAPIError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(rating.model_dump(mode="json"), indent=2, sort_keys=True))
    return 0


def _load_context(
    context_json: str | None, context_file: Path | None
) -> dict[str, object] | None:
    if context_json and context_file:
        raise ValueError("Use either --context or --context-file, not both.")
    if context_file:
        try:
            value = json.loads(context_file.read_text(encoding="utf-8"))
        except OSError as exc:
            raise ValueError(f"Could not read context file {context_file}: {exc}") from exc
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid context JSON in {context_file}: {exc}") from exc
        return _validate_context(value)
    if context_json:
        try:
            value = json.loads(context_json)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid context JSON: {exc}") from exc
        return _validate_context(value)
    return None


def _validate_context(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ValueError("Context must be a JSON object.")
    if not all(isinstance(key, str) for key in value):
        raise ValueError("Context object keys must be strings.")
    return value


if __name__ == "__main__":
    raise SystemExit(main())
