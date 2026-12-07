import time

from kvstore.engine import KVStore


def test_basic_set_get_overwrite_and_restart(tmp_path):
    db_file = str(tmp_path / "data.db")
    store = KVStore(db_file)

    assert store.get("missing") is None
    assert store.set("k1", "v1") == "OK"
    assert store.get("k1") == "v1"

    # Overwrite (last write wins)
    assert store.set("k1", "v2") == "OK"
    assert store.get("k1") == "v2"

    # Restart by creating a fresh KVStore from the same data.db
    restarted = KVStore(db_file)
    assert restarted.get("k1") == "v2"


def test_del_exists_and_mset_mget(tmp_path):
    store = KVStore(str(tmp_path / "data.db"))
    store.set("a", "1")
    assert store.exists("a") == 1
    assert store.delete("a") == 1
    assert store.delete("a") == 0
    assert store.exists("a") == 0
    assert store.get("a") is None

    store.mset([("k1", "v1"), ("k2", "v2")])
    assert store.mget(["k2", "k1", "missing"]) == ["v2", "v1", None]


def test_expire_and_ttl(tmp_path):
    store = KVStore(str(tmp_path / "data.db"))
    assert store.expire("missing", 1) == 0
    assert store.ttl("missing") == -2

    store.set("temp", "val")
    assert store.ttl("temp") == -1
    assert store.expire("temp", 0.2) == 1
    assert store.get("temp") == "val"

    time.sleep(0.25)
    assert store.get("temp") is None
    assert store.ttl("temp") == -2


def test_range_with_open_bounds(tmp_path):
    store = KVStore(str(tmp_path / "data.db"))
    store.mset([("a", "1"), ("b", "2"), ("c", "3"), ("d", "4"), ("e", "5")])

    assert store.range("b", "d") == ["b", "c", "d"]
    assert store.range("", "c") == ["a", "b", "c"]
    assert store.range("d", "") == ["d", "e"]


def test_incr_decr_and_flushdb(tmp_path):
    db_file = str(tmp_path / "data.db")
    store = KVStore(db_file)

    assert store.incr("cnt") == 1
    assert store.incr("cnt") == 2
    assert store.decr("cnt") == 1

    assert store.flushdb() == "OK"
    assert store.get("cnt") is None
    assert KVStore(db_file).get("cnt") is None


def test_hashes_and_lists_persist(tmp_path):
    db_file = str(tmp_path / "data.db")
    store = KVStore(db_file)

    assert store.hset("u1", "f1", "v1") == 1
    assert store.hset("u1", "f1", "v1_updated") == 0
    assert store.hset("u1", "f2", "v2") == 1
    assert store.hget("u1", "f1") == "v1_updated"
    assert store.hget("missing_hash", "f1") is None
    assert store.hgetall("u1") == [["f1", "v1_updated"], ["f2", "v2"]]

    assert store.lpush("mylist", "item1") == 1
    assert store.rpush("mylist", "item2") == 2
    assert store.lpush("mylist", "item3") == 3
    assert store.lrange("mylist", 0, -1) == ["item3", "item1", "item2"]
    assert store.lpop("mylist") == "item3"

    # Verify both hash and list state survive restart
    restarted = KVStore(db_file)
    assert restarted.hget("u1", "f2") == "v2"
    assert restarted.lrange("mylist", 0, -1) == ["item1", "item2"]


def test_transactions_abort_and_commit_persistence(tmp_path):
    db_file = str(tmp_path / "data.db")
    store = KVStore(db_file)

    # Read-your-writes + ABORT
    assert store.begin() == "OK"
    store.set("aborted_key", "temp")
    assert store.get("aborted_key") == "temp"
    assert store.abort() == "OK"
    assert store.get("aborted_key") is None

    # COMMIT + restart durability
    assert store.begin() == "OK"
    store.set("committed_key", "saved")
    assert store.commit() == "OK"

    restarted = KVStore(db_file)
    assert restarted.get("aborted_key") is None
    assert restarted.get("committed_key") == "saved"
