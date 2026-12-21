import dacite
import iso8601
from enum import Enum
from uuid import UUID
from typing import Type, TypeVar
from datetime import datetime, timedelta, timezone

from .query.result import MessagePriority


T = TypeVar("T")


def _convert_string_to_datetime(val: str) -> datetime:
    d = iso8601.parse_date(val)
    return d


def _convert_string_to_timedelta(val: str) -> timedelta:
    if val == "0":
        return timedelta(seconds=0)

    exp = "^([0-9]?)([a-z])$"
    import re

    found = re.search(exp, val)
    if not found:
        raise Exception(f"failed to parse timedelta field from value {val}")

    v = int(found.groups()[0])
    unit = found.groups()[1]

    if unit == "s":
        return timedelta(seconds=v)
    elif unit == "m":
        return timedelta(minutes=v)
    elif unit == "h":
        return timedelta(hours=v)
    elif unit == "d":
        return timedelta(days=v)
    else:
        raise Exception(f"failed to parse timedelta field from value {val}")


def from_dict(data_class: Type[T], data) -> T:
    cfg = dacite.Config(
        type_hooks={
            datetime: _convert_string_to_datetime,
            MessagePriority: MessagePriority,
            timedelta: _convert_string_to_timedelta,
        }
    )

    return dacite.from_dict(data_class=data_class, data=data, config=cfg)


def format_datetime_rfc3339_utc(dt: datetime) -> str:
    """
    Serialize datetime as RFC3339 in UTC with trailing Z.

    Naive datetimes are interpreted as UTC.
    """
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    dt = dt.astimezone(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def format_timedelta_seconds(value: timedelta) -> str:
    """Serialize a timedelta as seconds, keeping days, sign and microseconds."""
    micros = (
        value.days * 86_400_000_000
        + value.seconds * 1_000_000
        + value.microseconds
    )
    sign = "-" if micros < 0 else ""
    whole, frac = divmod(abs(micros), 1_000_000)
    if not frac:
        return f"{sign}{whole}s"
    return f"{sign}{whole}.{frac:06d}".rstrip("0") + "s"


def handle_json_serialization(obj):
    if isinstance(obj, datetime):
        # Not isoformat() + "Z": that yields "...+00:00Z" for an aware
        # datetime, which the API rejects.
        return format_datetime_rfc3339_utc(obj)
    elif isinstance(obj, timedelta):
        return format_timedelta_seconds(obj)
    elif isinstance(obj, Enum):
        return obj.value
    elif isinstance(obj, UUID):
        return str(obj)


def is_personal_token(token: str) -> bool:
    """Check if the token is a personal token (xapt-) vs API token (xaat-)."""
    if token is None:
        return False
    return token.startswith("xapt-")
