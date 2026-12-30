from datetime import date, datetime, timedelta, timezone


def today() -> date:
    """台灣時間的今天 (伺服器可能在其他時區)。"""
    return datetime.now(timezone(timedelta(hours=8))).date()
