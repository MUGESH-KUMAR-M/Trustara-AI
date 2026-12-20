"""M3-04: storage backends, presigned URLs, multipart, envelope encryption."""

import time

import pytest
from fastapi.testclient import TestClient

from app.storage import LocalStorage, S3Storage, StorageError
from app.storage.envelope import open_sealed, seal


@pytest.fixture
def local(tmp_path, monkeypatch):
    import app.storage as storage_mod

    backend = LocalStorage(str(tmp_path), "http://testserver", b"k" * 32)
    monkeypatch.setattr(storage_mod, "get_storage", lambda: backend)
    import app.api.v1.storage as route_mod
    monkeypatch.setattr(route_mod, "get_storage", lambda: backend)
    return backend


@pytest.fixture
def client():
    from app.main import app
    return TestClient(app)


def test_presigned_put_then_get_round_trip(local, client):
    up = local.presign_put("org/o1/datasets/d1/raw.csv", "text/csv", max_bytes=1000)
    r = client.put(up.url.replace("http://testserver", ""), content=b"a,b\n1,2\n", headers=up.headers)
    assert r.status_code == 200
    assert local.get_bytes("org/o1/datasets/d1/raw.csv") == b"a,b\n1,2\n"
    r = client.get(local.presign_get("org/o1/datasets/d1/raw.csv", filename="raw.csv").replace("http://testserver", ""))
    assert r.content == b"a,b\n1,2\n" and "raw.csv" in r.headers["content-disposition"]


def test_upload_link_enforces_size_and_operation(local, client):
    up = local.presign_put("org/o1/x.bin", "application/octet-stream", max_bytes=10)
    assert client.put(up.url[len("http://testserver"):], content=b"x" * 11).status_code == 413
    get_url = local.presign_get("org/o1/x.bin")[len("http://testserver"):]
    assert client.put(get_url, content=b"x").status_code == 403           # a GET link cannot upload


def test_expired_and_tampered_links_are_rejected(local, client):
    token = local.sign({"op": "get", "key": "org/o1/a", "exp": int(time.time()) - 1})
    assert client.get(f"/v1/storage/local/{token}").status_code == 404
    good = local.presign_put("org/o1/a", "text/plain", 100)
    body, mac = good.url.rsplit("/", 1)[1].split(".")
    forged = local.sign({"op": "put", "key": "org/o2/a", "max": 100, "exp": int(time.time()) + 60}).split(".")[0]
    assert client.put(f"/v1/storage/local/{forged}.{mac}", content=b"x").status_code == 403


def test_keys_cannot_escape_the_root(local):
    for bad in ("../etc/passwd", "/abs", "a/../../b", "a\\b", ""):
        with pytest.raises(StorageError):
            local.put_bytes(bad, b"x")


def test_local_multipart(local, client):
    uid = local.create_multipart("org/o1/big.bin", "application/octet-stream")
    parts = []
    for n, chunk in enumerate([b"A" * 5, b"B" * 5, b"C" * 3], start=1):
        r = client.put(local.presign_part("org/o1/big.bin", uid, n)[len("http://testserver"):], content=chunk)
        parts.append({"part_number": n, "etag": r.headers["etag"].strip('"')})
    local.complete_multipart("org/o1/big.bin", uid, list(reversed(parts)))
    assert local.get_bytes("org/o1/big.bin") == b"AAAAABBBBBCCC"


def test_envelope_encryption_round_trip_and_crypto_shredding():
    sealed = seal(b"secret rows", b"dst_1")
    assert b"secret rows" not in sealed.ciphertext
    assert open_sealed(sealed.ciphertext, sealed.wrapped_key, b"dst_1") == b"secret rows"
    with pytest.raises(Exception):
        open_sealed(sealed.ciphertext, sealed.wrapped_key, b"dst_2")       # bound to its object
    other = seal(b"x")
    with pytest.raises(Exception):
        open_sealed(sealed.ciphertext, other.wrapped_key, b"dst_1")        # without its key it is noise


def test_s3_backend_against_moto():
    moto = pytest.importorskip("moto")
    import boto3
    import requests

    with moto.mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket="trustara-test")
        s3 = S3Storage("trustara-test", client)
        s3.put_bytes("org/o1/a.txt", b"hello", "text/plain")
        assert s3.exists("org/o1/a.txt") and s3.size("org/o1/a.txt") == 5
        assert s3.get_bytes("org/o1/a.txt") == b"hello"
        up = s3.presign_put("org/o1/b.txt", "text/plain", 100)
        assert requests.put(up.url, data=b"via presign", headers=up.headers, timeout=10).status_code == 200
        assert s3.get_bytes("org/o1/b.txt") == b"via presign"
        uid = s3.create_multipart("org/o1/m.bin", "application/octet-stream")
        etag = requests.put(s3.presign_part("org/o1/m.bin", uid, 1), data=b"Z" * 10, timeout=10).headers["ETag"]
        s3.complete_multipart("org/o1/m.bin", uid, [{"part_number": 1, "etag": etag}])
        assert s3.get_bytes("org/o1/m.bin") == b"Z" * 10
        s3.delete("org/o1/a.txt")
        assert not s3.exists("org/o1/a.txt")
