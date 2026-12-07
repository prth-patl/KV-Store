import shlex
import sys

from kvstore.engine import KVStore


def parse_line(line: str) -> list[str]:
    """Split a command line, turning quoted empty strings like "" into ''."""
    try:
        return shlex.split(line)
    except ValueError:
        return line.split()


def handle_command(store: KVStore, tokens: list[str]) -> tuple[list[str], bool]:
    """
    Execute one parsed command against `store`.
    Returns (output_lines, should_exit).
    """
    if not tokens:
        return [], False

    cmd = tokens[0].upper()

    if cmd == "EXIT":
        return [], True

    if cmd == "SET" and len(tokens) >= 3:
        # Join tokens[2:] so values with spaces still work
        value = " ".join(tokens[2:])
        return [store.set(tokens[1], value)], False

    if cmd == "GET" and len(tokens) >= 2:
        val = store.get(tokens[1])
        return ["" if val is None else val], False

    if cmd == "DEL" and len(tokens) >= 2:
        return [str(store.delete(tokens[1]))], False

    if cmd == "EXISTS" and len(tokens) >= 2:
        return [str(store.exists(tokens[1]))], False

    if cmd == "MSET" and len(tokens) >= 3 and (len(tokens) - 1) % 2 == 0:
        pairs = [(tokens[i], tokens[i + 1]) for i in range(1, len(tokens), 2)]
        return [store.mset(pairs)], False

    if cmd == "MGET" and len(tokens) >= 2:
        values = store.mget(tokens[1:])
        return ["nil" if v is None else v for v in values], False

    if cmd == "EXPIRE" and len(tokens) >= 3:
        seconds = float(tokens[2])
        result = store.expire(tokens[1], seconds)
        return [str(result)], False

    if cmd == "TTL" and len(tokens) >= 2:
        return [str(store.ttl(tokens[1]))], False

    if cmd == "RANGE" and len(tokens) >= 3:
        keys = store.range(tokens[1], tokens[2])
        return keys + ["END"], False

    if cmd == "BEGIN":
        return [store.begin()], False

    if cmd == "COMMIT":
        return [store.commit()], False

    if cmd == "ABORT":
        return [store.abort()], False

    if cmd == "HSET" and len(tokens) >= 4:
        return [str(store.hset(tokens[1], tokens[2], " ".join(tokens[3:])))], False

    if cmd == "HGET" and len(tokens) >= 3:
        val = store.hget(tokens[1], tokens[2])
        return ["" if val is None else val], False

    if cmd == "HGETALL" and len(tokens) >= 2:
        pairs = store.hgetall(tokens[1])
        return [f"{field} {val}" for field, val in pairs], False

    if cmd == "LPUSH" and len(tokens) >= 3:
        return [str(store.lpush(tokens[1], " ".join(tokens[2:])))], False

    if cmd == "RPUSH" and len(tokens) >= 3:
        return [str(store.rpush(tokens[1], " ".join(tokens[2:])))], False

    if cmd == "LRANGE" and len(tokens) >= 4:
        return store.lrange(tokens[1], int(tokens[2]), int(tokens[3])), False

    if cmd == "LPOP" and len(tokens) >= 2:
        val = store.lpop(tokens[1])
        return ["" if val is None else val], False

    if cmd == "INCR" and len(tokens) >= 2:
        return [str(store.incr(tokens[1]))], False

    if cmd == "DECR" and len(tokens) >= 2:
        return [str(store.decr(tokens[1]))], False

    if cmd == "FLUSHDB":
        return [store.flushdb()], False

    return ["ERR unknown command"], False


def run_cli(db_path: str = "data.db") -> None:
    """Read commands from STDIN and write responses to STDOUT with immediate flush."""
    store = KVStore(db_path)
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        tokens = parse_line(line)
        try:
            outputs, should_exit = handle_command(store, tokens)
        except (ValueError, TypeError) as exc:
            outputs, should_exit = [f"ERR {exc}"], False

        for out in outputs:
            print(out, flush=True)
        if should_exit:
            break
