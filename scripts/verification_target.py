"""Safety checks for write-capable frontend verification targets."""


def validate_write_target(base: str, health: dict) -> None:
    """Reject any target whose database identity is not proven as SQLite."""
    if not health or health.get("database") != "sqlite" or not health.get("database_ok"):
        raise RuntimeError(
            f"写入型前端自检只允许隔离 SQLite；目标 {base} 未通过 health 数据库安全校验。"
        )
