"""Web-form lead intake helpers: fair round-robin assignment and name splitting."""


def next_assignee(eligible_ids: list[int], cursor: int | None) -> int | None:
    """The next user in rotation after ``cursor`` (the last user who got a lead).

    Users are ordered by id. When the cursor is the last one (or has left the rotation), the
    rotation wraps to the lowest id. Returns ``None`` if nobody is in the rotation.
    """
    ordered = sorted(set(eligible_ids))
    if not ordered:
        return None
    if cursor is None:
        return ordered[0]
    for user_id in ordered:
        if user_id > cursor:
            return user_id
    return ordered[0]


def split_name(full_name: str) -> tuple[str, str]:
    parts = full_name.split()
    if not parts:
        return ("", "")
    if len(parts) == 1:
        return (parts[0], "")
    return (" ".join(parts[:-1]), parts[-1])
