from kvstore.storage import AppendOnlyLog


def test_read_nonexistent_file(tmp_path):
    log = AppendOnlyLog(str(tmp_path / "data.db"))
    assert log.read_all() == []


def test_append_and_read_all(tmp_path):
    log = AppendOnlyLog(str(tmp_path / "data.db"))
    log.append(["SET", "name", "hello world"])
    log.append(["SET", "count", "42"])
    log.append(["DEL", "name"])

    assert log.read_all() == [
        ["SET", "name", "hello world"],
        ["SET", "count", "42"],
        ["DEL", "name"],
    ]


def test_append_batch_committed_transaction(tmp_path):
    log = AppendOnlyLog(str(tmp_path / "data.db"))
    log.append(["SET", "a", "1"])
    log.append_batch([["SET", "b", "2"], ["SET", "c", "3"]])
    log.append_batch([])  # Empty batch should be a no-op

    assert log.read_all() == [
        ["SET", "a", "1"],
        ["SET", "b", "2"],
        ["SET", "c", "3"],
    ]


def test_uncommitted_transaction_discarded_on_replay(tmp_path):
    db_file = tmp_path / "data.db"
    log = AppendOnlyLog(str(db_file))
    log.append(["SET", "before", "ok"])

    # Simulate a crash halfway through writing a transaction (missing TX_COMMIT)
    with open(db_file, "a", encoding="utf-8", newline="\n") as f:
        f.write('["TX_BEGIN"]\n')
        f.write('["SET", "uncommitted", "should_vanish"]\n')

    assert log.read_all() == [["SET", "before", "ok"]]


def test_corrupted_trailing_line_ignored(tmp_path):
    db_file = tmp_path / "data.db"
    log = AppendOnlyLog(str(db_file))
    log.append(["SET", "good", "yes"])

    # Simulate a power cut leaving a half-written JSON line
    with open(db_file, "a", encoding="utf-8", newline="\n") as f:
        f.write('["SET", "broken", "ha')

    assert log.read_all() == [["SET", "good", "yes"]]


def test_clear_truncates_log(tmp_path):
    log = AppendOnlyLog(str(tmp_path / "data.db"))
    log.append(["SET", "a", "1"])
    log.clear()

    assert log.read_all() == []
