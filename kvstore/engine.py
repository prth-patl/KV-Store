import time

from kvstore.index import CustomIndex, Entry
from kvstore.storage import AppendOnlyLog


class KVStore:
    """Core key-value engine coordinating the in-memory index and append-only log."""

    def __init__(self, db_path: str = "data.db"):
        self.index = CustomIndex()
        self.log = AppendOnlyLog(db_path)
        self.in_tx = False
        self.tx_index: CustomIndex | None = None
        self.tx_ops: list[list] = []
        self._replay()

    # --- Internal Helpers ---

    def _active_index(self) -> CustomIndex:
        """Return tx_index during an active transaction, otherwise the live index."""
        return self.tx_index if self.in_tx and self.tx_index is not None else self.index

    def _replay(self) -> None:
        """Rebuild self.index by replaying all committed records from data.db."""
        for record in self.log.read_all():
            self._apply_op(record, self.index)

    def _get_live_entry(self, key: str) -> Entry | None:
        """Fetch key from the active index, lazily deleting it if expired."""
        entry = self._active_index().get(key)
        if entry is None:
            return None
        if (entry.expires_at is not None) and (time.time() >= entry.expires_at):
            self._active_index().delete(key)
            return None
        return entry

    def _execute_write(self, record: list) -> None:
        """Persist-or-stage a write record, then apply it to the active index."""
        if self.in_tx:
            self.tx_ops.append(record)
            self._apply_op(record, self.tx_index)
        else:
            self.log.append(record)
            self._apply_op(record, self.index)

    def _apply_op(self, record: list, target: CustomIndex) -> None:
        """Apply a single log record in-memory to `target` (never touches disk)."""
        op = record[0]
        if op == "SET":
            target.put(record[1], Entry("string", record[2]))
        elif op == "DEL":
            target.delete(record[1])
        elif op == "EXPIRE":
            entry = target.get(record[1])
            if entry is not None:
                entry.expires_at = record[2]
        elif op == "HSET":
            entry = target.get(record[1])
            if entry is None or entry.kind != "hash":
                entry = Entry("hash", CustomIndex())
                target.put(record[1], entry)
            entry.value.put(record[2], record[3])
        elif op == "LPUSH":
            entry = target.get(record[1])
            if entry is None or entry.kind != "list":
                entry = Entry("list", [])
                target.put(record[1], entry)
            entry.value.insert(0, record[2])
        elif op == "RPUSH":
            entry = target.get(record[1])
            if entry is None or entry.kind != "list":
                entry = Entry("list", [])
                target.put(record[1], entry)
            entry.value.append(record[2])
            pass
        elif op == "LPOP":
            entry = target.get(record[1])
            if entry is not None and entry.kind == "list" and entry.value:
                entry.value.pop(0)
        elif op == "FLUSHDB":
            target.clear()

    # --- Basic & Multi-Ops ---

    def set(self, key: str, value: str) -> str:
        self._execute_write(["SET", key, value])
        return "OK"

    def get(self, key: str) -> str | None:
        entry = self._get_live_entry(key)
        if entry is not None and entry.kind == "string":
            return entry.value
        else:
            return None

    def delete(self, key: str) -> int:
        if self._get_live_entry(key) is None:
            return 0
        else:
            self._execute_write(["DEL", key])
            return 1

    def exists(self, key: str) -> int:
        if self._get_live_entry(key) is not None:
            return 1
        else:
            return 0

    def mset(self, pairs: list[tuple[str, str]]) -> str:
        for k, v in pairs:
            self._execute_write(["SET", k, v])
        return "OK"

    def mget(self, keys: list[str]) -> list[str | None]:
        return [self.get(k) for k in keys]

    # --- Expiration ---

    def expire(self, key: str, seconds: float) -> int:
        if self._get_live_entry(key) is None:
            return 0
        expires_at = time.time() + seconds
        self._execute_write(["EXPIRE", key, expires_at])
        return 1

    def ttl(self, key: str) -> int:
        entry = self._get_live_entry(key)
        if entry is None:
            return -2
        if entry.expires_at is None:
            return -1
        remaining = int(entry.expires_at - time.time())
        return max(0, remaining)

    # --- Range & Counters ---

    def range(self, start: str, end: str) -> list[str]:
        pairs = self._active_index().range(start, end)
        return [key for key, _ in pairs if self._get_live_entry(key) is not None]

    def incr(self, key: str) -> int:
        entry = self._get_live_entry(key)
        if entry is None:
            current = 0
        else:
            current = int(entry.value)
        new_val = current + 1
        self._execute_write(["SET", key, str(new_val)])
        return new_val

    def decr(self, key: str) -> int:
        entry = self._get_live_entry(key)
        if entry is None:
            current = 0
        else:
            current = int(entry.value)
        new_val = current - 1
        self._execute_write(["SET", key, str(new_val)])
        return new_val

    # --- Hashes ---

    def hset(self, key: str, field: str, value: str) -> int:
        entry = self._get_live_entry(key)
        field_exists = (
            entry is not None and entry.kind == "hash" and entry.value.exists(field)
        )
        self._execute_write(["HSET", key, field, value])
        return 0 if field_exists else 1

    def hget(self, key: str, field: str) -> str | None:
        entry = self._get_live_entry(key)
        if entry is not None and entry.kind == "hash":
            return entry.value.get(field)
        else:
            return None

    def hgetall(self, key: str) -> list[list]:
        entry = self._get_live_entry(key)
        if entry is not None and entry.kind == "hash":
            return entry.value.all_items()
        else:
            return []

    # --- Lists ---

    def lpush(self, key: str, value: str) -> int:
        self._execute_write(["LPUSH", key, value])
        return len(self._get_live_entry(key).value)

    def rpush(self, key: str, value: str) -> int:
        self._execute_write(["RPUSH", key, value])
        return len(self._get_live_entry(key).value)

    def lrange(self, key: str, start: int, stop: int) -> list[str]:
        entry = self._get_live_entry(key)
        if entry is None or entry.kind != "list":
            return []
        n = len(entry.value)
        if start < 0:
            start = max(0, n + start)
        if stop < 0:
            stop = n + stop
        if start >= n or stop < 0 or start > stop:
            return []
        return entry.value[start : stop + 1]

    def lpop(self, key: str) -> str | None:
        entry = self._get_live_entry(key)
        if entry is None or entry.kind != "list" or not entry.value:
            return None
        popped = entry.value[0]
        self._execute_write(["LPOP", key])
        return popped

    # --- Transactions & Management ---

    def begin(self) -> str:
        self.in_tx = True
        self.tx_index = self.index.clone()
        self.tx_ops = []
        return "OK"

    def commit(self) -> str:
        if not self.in_tx:
            return "OK"
        self.log.append_batch(self.tx_ops)
        self.index = self.tx_index
        self.in_tx = False
        self.tx_index = None
        self.tx_ops = []
        return "OK"

    def abort(self) -> str:
        self.in_tx = False
        self.tx_index = None
        self.tx_ops = []
        return "OK"

    def flushdb(self) -> str:
        if self.in_tx:
            self._execute_write(["FLUSHDB"])
        else:
            self.log.clear()
            self.index.clear()
        return "OK"
