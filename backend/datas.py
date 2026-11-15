from datetime import UTC, datetime


def agora_utc() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)
