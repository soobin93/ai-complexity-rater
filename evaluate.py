import argparse
from datetime import datetime
import json
from pathlib import Path
import sys
from typing import TypedDict

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from complexity_rater import Task, rate_complexity
from complexity_rater.models import Complexity
from complexity_rater.rater import DEFAULT_MODEL, DEFAULT_PROMPT_VERSION, RatingAPIError


LABELS = [Complexity.LOW.value, Complexity.MEDIUM.value, Complexity.HIGH.value]


class EvalRecord(TypedDict):
    id: str
    bucket: str
    description: str
    label: str
    prediction: str | None
    correct: bool
    confidence: float | None
    rationale: str | None
    raw_response: str | None
    error: str | None


class Disagreement(TypedDict):
    id: str
    bucket: str
    description: str
    label: str
    prediction: str | None
    confidence: float | None
    rationale: str | None
    error: str | None


class EvalSummary(TypedDict):
    total: int
    correct: int
    accuracy: float | None
    confusion_matrix: dict[str, dict[str, int]]


class EvalResult(TypedDict):
    metadata: dict[str, object]
    overall: EvalSummary
    by_bucket: dict[str, EvalSummary]
    disagreements: list[Disagreement]
    records: list[EvalRecord]


class EvalTask(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    bucket: str
    description: str = Field(min_length=1)
    label: Complexity
    justification: str = Field(min_length=1)
    adversarial_note: str | None = None
    post_eval_note: str | None = None
    context: dict[str, object] | None = None


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate the complexity rater.")
    parser.add_argument("--tasks", default="tasks.json", help="Path to task JSON file.")
    parser.add_argument(
        "--output",
        default="results/results.json",
        help="Path for evaluation result JSON.",
    )
    parser.add_argument(
        "--prompt-version",
        default=DEFAULT_PROMPT_VERSION,
        help=f"Prompt version to use. Default: {DEFAULT_PROMPT_VERSION}.",
    )
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Claude model to use.")
    parser.add_argument("--limit", type=int, help="Run only the first N selected tasks.")
    parser.add_argument(
        "--bucket",
        action="append",
        help="Only run tasks in this bucket. Can be passed multiple times.",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List selected tasks without calling the rater.",
    )
    args = parser.parse_args()

    try:
        tasks = load_tasks(Path(args.tasks))
    except (OSError, ValueError, ValidationError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    selected_tasks = select_tasks(tasks, buckets=args.bucket, limit=args.limit)
    if args.list:
        for task in selected_tasks:
            print(f"{task.id} [{task.bucket}] {task.label.value}: {task.description}")
        return 0

    records: list[EvalRecord] = []
    for task in selected_tasks:
        try:
            rating = rate_complexity(
                Task(description=task.description, context=task.context),
                prompt_version=args.prompt_version,
                model=args.model,
            )
            predicted = rating.complexity.value
            rationale = rating.rationale
            confidence = rating.confidence
            raw_response = rating.raw_response
            error = None
        except RatingAPIError as exc:
            predicted = None
            rationale = None
            confidence = None
            raw_response = None
            error = str(exc)

        records.append(
            {
                "id": task.id,
                "bucket": task.bucket,
                "description": task.description,
                "label": task.label.value,
                "prediction": predicted,
                "correct": predicted == task.label.value,
                "confidence": confidence,
                "rationale": rationale,
                "raw_response": raw_response,
                "error": error,
            }
        )

    result = build_result(
        records,
        tasks_path=str(Path(args.tasks)),
        prompt_version=args.prompt_version,
        model=args.model,
    )
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
    print(f"Wrote {output_path}")
    print_summary(result)
    return 0


def load_tasks(path: Path) -> list[EvalTask]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("Task file must contain a JSON array.")
    tasks = [EvalTask.model_validate(item) for item in raw]
    ids = [task.id for task in tasks]
    if len(ids) != len(set(ids)):
        raise ValueError("Task IDs must be unique.")
    return tasks


def select_tasks(
    tasks: list[EvalTask],
    *,
    buckets: list[str] | None,
    limit: int | None,
) -> list[EvalTask]:
    selected = tasks
    if buckets:
        bucket_set = set(buckets)
        selected = [task for task in selected if task.bucket in bucket_set]
    if limit is not None:
        selected = selected[:limit]
    return selected


def build_result(
    records: list[EvalRecord],
    *,
    tasks_path: str,
    prompt_version: str,
    model: str,
) -> EvalResult:
    created_at = datetime.now().astimezone()
    buckets = sorted({record["bucket"] for record in records})
    by_bucket = {
        bucket: summarize_records(
            [record for record in records if record["bucket"] == bucket]
        )
        for bucket in buckets
    }
    overall = summarize_records(records)
    disagreements = [
        {
            "id": record["id"],
            "bucket": record["bucket"],
            "description": record["description"],
            "label": record["label"],
            "prediction": record["prediction"],
            "confidence": record["confidence"],
            "rationale": record["rationale"],
            "error": record["error"],
        }
        for record in records
        if not record["correct"]
    ]

    return {
        "metadata": {
            "created_at": created_at.isoformat(),
            "timezone": created_at.tzname(),
            "tasks_path": tasks_path,
            "prompt_version": prompt_version,
            "model": model,
            "task_count": len(records),
        },
        "overall": overall,
        "by_bucket": by_bucket,
        "disagreements": disagreements,
        "records": records,
    }


def summarize_records(records: list[EvalRecord]) -> EvalSummary:
    total = len(records)
    correct = sum(1 for record in records if record["correct"])
    return {
        "total": total,
        "correct": correct,
        "accuracy": correct / total if total else None,
        "confusion_matrix": confusion_matrix(records),
    }


def confusion_matrix(records: list[EvalRecord]) -> dict[str, dict[str, int]]:
    matrix = {
        label: {predicted: 0 for predicted in LABELS + ["error"]}
        for label in LABELS
    }
    for record in records:
        label = record["label"]
        prediction = record["prediction"] or "error"
        matrix[label][prediction] += 1
    return matrix


def print_summary(result: EvalResult) -> None:
    overall = result["overall"]
    print(
        f"Overall: {overall['correct']}/{overall['total']} "
        f"({format_accuracy(overall['accuracy'])})"
    )
    for bucket, summary in result["by_bucket"].items():
        print(
            f"{bucket}: {summary['correct']}/{summary['total']} "
            f"({format_accuracy(summary['accuracy'])})"
        )
    print(f"Disagreements: {len(result['disagreements'])}")


def format_accuracy(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value:.1%}"


if __name__ == "__main__":
    raise SystemExit(main())
