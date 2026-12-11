import csv
import dataclasses
import io
from typing import Any

from pydantic_ai.messages import ModelMessage, ModelRequest, ToolReturnPart

from .codec import encode_records, encode_table

MIN_ROWS = 3


def _csv_table(text: str) -> bool:
    lines = text.strip().splitlines()
    if len(lines) < MIN_ROWS + 1:
        return False
    try:
        widths = {len(row) for row in csv.reader(io.StringIO(text.strip()))}
    except csv.Error:
        return False
    return len(widths) == 1 and widths.pop() >= 2


def _records(value: Any) -> bool:
    return (
        isinstance(value, list)
        and len(value) >= MIN_ROWS
        and all(isinstance(row, dict) for row in value)
        and len({tuple(row) for row in value}) == 1
    )


def compress_value(value: Any) -> Any:
    if isinstance(value, str) and _csv_table(value):
        compact = encode_table(value.strip())
        return compact if len(compact) < len(value) else value
    if _records(value):
        compact = encode_records(value)
        return compact if len(compact) < len(str(value)) else value
    return value


def compress_tables(messages: list[ModelMessage]) -> list[ModelMessage]:
    out: list[ModelMessage] = []
    for message in messages:
        if isinstance(message, ModelRequest) and any(isinstance(p, ToolReturnPart) for p in message.parts):
            parts = [
                dataclasses.replace(p, content=compress_value(p.content)) if isinstance(p, ToolReturnPart) else p
                for p in message.parts
            ]
            message = dataclasses.replace(message, parts=parts)
        out.append(message)
    return out
