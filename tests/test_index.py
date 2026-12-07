import random

from kvstore.index import CustomIndex, Entry


def test_put_get_overwrite_delete():
    index = CustomIndex()

    assert index.get("a") is None
    assert index.exists("a") is False

    # Insert new key
    assert index.put("a", "1") is True
    assert index.get("a") == "1"
    assert index.exists("a") is True

    # Overwrite existing key (last write wins)
    assert index.put("a", "2") is False
    assert index.get("a") == "2"

    # Delete existing, then missing key
    assert index.delete("a") is True
    assert index.get("a") is None
    assert index.exists("a") is False
    assert index.delete("a") is False


def test_range_lexicographical():
    index = CustomIndex()
    for key, val in [("d", "4"), ("b", "2"), ("a", "1"), ("e", "5"), ("c", "3")]:
        index.put(key, val)

    assert index.range("b", "d") == [["b", "2"], ["c", "3"], ["d", "4"]]
    assert index.range("x", "z") == []


def test_all_items_and_clear():
    index = CustomIndex()
    index.put("k1", "v1")
    index.put("k2", "v2")

    items = index.all_items()
    assert len(items) == 2

    # Mutating the returned list should not affect the index
    items.clear()
    assert len(index.all_items()) == 2

    index.clear()
    assert index.all_items() == []
    assert index.exists("k1") is False


def test_clone_isolation():
    index = CustomIndex()
    inner_hash = CustomIndex()
    inner_hash.put("role", "admin")

    index.put("name", Entry("string", "alex"))
    index.put("tasks", Entry("list", ["a", "b"]))
    index.put("user:1", Entry("hash", inner_hash, expires_at=9999.0))

    cloned = index.clone()

    # Mutate every type inside the clone
    cloned.put("name", Entry("string", "sam"))
    cloned.get("tasks").value.append("c")
    cloned.get("user:1").value.put("role", "guest")
    cloned.put("extra", Entry("string", "new"))

    # Original index must remain completely unchanged
    assert index.get("name").value == "alex"
    assert index.get("tasks").value == ["a", "b"]
    assert index.get("user:1").value.get("role") == "admin"
    assert index.get("user:1").expires_at == 9999.0
    assert index.exists("extra") is False


def test_random_against_reference_dict():
    rng = random.Random(42)
    index = CustomIndex()
    ref: dict[str, str] = {}
    keys = [f"key_{i:02d}" for i in range(20)]

    for step in range(200):
        key = rng.choice(keys)
        if rng.random() < 0.7:
            val = f"val_{step}"
            expected_new = key not in ref
            assert index.put(key, val) is expected_new
            ref[key] = val
        else:
            expected_deleted = key in ref
            assert index.delete(key) is expected_deleted
            ref.pop(key, None)

        assert index.get(key) == ref.get(key)
        assert index.exists(key) is (key in ref)

    # Verify full range scan matches sorted reference dict
    expected_range = [[k, ref[k]] for k in sorted(ref) if "key_05" <= k <= "key_15"]
    assert index.range("key_05", "key_15") == expected_range
