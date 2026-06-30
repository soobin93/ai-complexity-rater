import json
from json import JSONDecodeError

from pydantic import ValidationError

from complexity_rater.models import RatingPayload


class RatingParseError(ValueError):
    pass


def parse_rating_payload(text: str) -> RatingPayload:
    last_validation_error: ValidationError | None = None
    for value in extract_json_objects(text):
        try:
            return RatingPayload.model_validate(value)
        except ValidationError as exc:
            last_validation_error = exc

    if last_validation_error is not None:
        raise RatingParseError(
            f"No JSON object matched rating schema: {last_validation_error}"
        ) from last_validation_error
    raise RatingParseError("No valid JSON object found in model response.")


def extract_json_objects(text: str) -> list[dict[str, object]]:
    decoder = json.JSONDecoder()
    objects: list[dict[str, object]] = []

    for index, char in enumerate(text):
        if char != "{":
            continue
        try:
            value, _ = decoder.raw_decode(text[index:])
        except JSONDecodeError:
            continue
        if isinstance(value, dict):
            objects.append(value)

    return objects
