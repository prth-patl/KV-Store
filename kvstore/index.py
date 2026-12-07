class Entry:
    """Represents a single stored value in the database."""

    def __init__(self, kind: str, value, expires_at: float | None = None):
        self.kind = kind  # "string", "list", or "hash"
        self.value = value  # str, list[str], or CustomIndex
        self.expires_at = expires_at  # None or Unix timestamp float

    def clone(self) -> "Entry":
        """Return an independent copy of this Entry (used by BEGIN transactions)."""
        if self.kind == "list":
            value = list(self.value)
        elif self.kind == "hash":
            value = self.value.clone()
        else:
            value = self.value
        return Entry(self.kind, value, self.expires_at)


class CustomIndex:
    """In-memory key-value index"""

    def __init__(self):
        # Each item in self.items is a 2-element list: [key, value]
        self.items: list[list] = []

    def get(self, key: str):
        """Return the value for key, or None if not found."""
        for pair in self.items:
            if pair[0] == key:
                return pair[1]
        return None

    def put(self, key: str, value) -> bool:
        """
        Insert or overwrite key (last write wins).
        Return True if key was newly added, False if an existing key was updated.
        """
        for pair in self.items:
            if pair[0] == key:
                pair[1] = value
                return False
        self.items.append([key, value])
        return True

    def delete(self, key: str) -> bool:
        """Remove key if present. Return True if removed, False if not found."""
        for i, pair in enumerate(self.items):
            if pair[0] == key:
                self.items.pop(i)
                return True
        return False

    def exists(self, key: str) -> bool:
        """Return True if key exists in the index."""
        for pair in self.items:
            if pair[0] == key:
                return True
        return False

    def range(self, start: str, end: str) -> list[list]:
        """
        Return all [key, value] pairs where start <= key <= end,
        sorted alphabetically (lexicographically) by key.
        """
        matches = [
            pair
            for pair in self.items
            if (start == "" or pair[0] >= start) and (end == "" or pair[0] <= end)
        ]
        matches.sort(key=lambda pair: pair[0])
        return matches

    def all_items(self) -> list[list]:
        """Return all [key, value] pairs currently stored."""
        return list(self.items)

    def clear(self) -> None:
        """Remove all items from the index."""
        self.items.clear()

    def clone(self) -> "CustomIndex":
        copy = CustomIndex()
        for key, value in self.items:
            copied_val = value.clone() if isinstance(value, Entry) else value
            copy.items.append([key, copied_val])
        return copy
