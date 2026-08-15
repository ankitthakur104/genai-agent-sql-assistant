import re

# The LLM output is untrusted input: reject anything that isn't a single
# read-only SELECT/WITH statement before it ever reaches sqlite3.execute.
FORBIDDEN_KEYWORDS = (
    "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE", "REPLACE",
    "ATTACH", "DETACH", "PRAGMA", "VACUUM", "TRIGGER", "REINDEX",
)


class UnsafeSQLError(ValueError):
    pass


def assert_safe_select(sql: str) -> str:
    cleaned = sql.strip().rstrip(";").strip()
    if not cleaned:
        raise UnsafeSQLError("Empty SQL")

    if ";" in cleaned:
        raise UnsafeSQLError("Multiple statements are not allowed")

    if not re.match(r"^\s*(SELECT|WITH)\b", cleaned, re.IGNORECASE):
        raise UnsafeSQLError("Only SELECT/WITH statements are allowed")

    upper = cleaned.upper()
    for keyword in FORBIDDEN_KEYWORDS:
        if re.search(rf"\b{keyword}\b", upper):
            raise UnsafeSQLError(f"Forbidden keyword: {keyword}")

    return cleaned
