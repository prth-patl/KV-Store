import json
import os


class AppendOnlyLog:
    """Append-only JSON-lines log persisted to disk (data.db)."""

    def __init__(self, path: str = "data.db"):
        self.path = path

    def append(self, record: list) -> None:
        """Append a single record as one JSON line and fsync it to disk."""
        with open(self.path, "a", encoding="utf-8", newline="\n") as file:
            file.write(json.dumps(record) + "\n")
            file.flush()
            os.fsync(file.fileno())

    def append_batch(self, records: list[list]) -> None:
        """
        Atomically append a transaction block wrapped in TX_BEGIN / TX_COMMIT
        and fsync it to disk.
        """
        if not records:
            return
        with open(self.path, "a", encoding="utf-8", newline="\n") as file:
            file.write(json.dumps(["TX_BEGIN"]) + "\n")
            for item in records:
                file.write(json.dumps(item) + "\n")
            file.write(json.dumps(["TX_COMMIT"]) + "\n")
            file.flush()
            os.fsync(file.fileno())

    def read_all(self) -> list[list]:
        """
        Replay the log from top to bottom and return all committed records.
        Uncommitted TX_BEGIN blocks or a corrupted trailing line are ignored.
        """
        if not os.path.exists(self.path):
            return []
        committed = []
        tx_buffer = []
        in_tx = False
        with open(self.path, "r", encoding="utf-8") as file:
            for line in file:
                clean_line = line.strip()
                if not clean_line:
                    continue
                try:
                    record = json.loads(clean_line)
                except json.JSONDecodeError:
                    break

                if record == ["TX_BEGIN"]:
                    in_tx = True
                    tx_buffer = []
                elif record == ["TX_COMMIT"]:
                    committed.extend(tx_buffer)
                    tx_buffer = []
                    in_tx = False
                else:
                    if in_tx:
                        tx_buffer.append(record)
                    else:
                        committed.append(record)
        return committed

    def clear(self) -> None:
        """Truncate the log file to empty and fsync (used by FLUSHDB)."""
        with open(self.path, "w", encoding="utf-8") as file:
            file.write("")
            file.flush()
            os.fsync(file.fileno())
