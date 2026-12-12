"""測試共用設定：每次測試用一個全新的暫時資料庫（不會碰到 backend/queueless.db），範例資料用 seed.py 建。

執行（在 backend/ 資料夾，要先 pip install -r requirements-dev.txt）：
    python -m pytest tests -q
"""

import os
import sys
import tempfile
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

# 一定要在 import app 之前設好：資料庫位置、關掉 AI、不讀 .env 裡的真實 Google Client ID
_tmp = tempfile.mkdtemp(prefix="queueless-test-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["QUEUELESS_AI"] = "off"
os.environ["GOOGLE_CLIENT_ID"] = "test-client-id.apps.googleusercontent.com"
os.environ.pop("GOOGLE_ALLOWED_DOMAINS", None)
# 假裝現在是「週三 12:10（台灣時間）」並停住：所有範例店家都在營業，測試結果不會因為你什麼時候跑而不同。
# 要測營業時間的測試用 tests/test_store_hours.py 裡的 at(...) 換成別的時間。
os.environ["QUEUELESS_FAKE_NOW"] = "2026-12-16 12:10"
os.environ["QUEUELESS_FAKE_FREEZE"] = "1"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _seeded_db():
    import seed

    seed.seed()


@pytest.fixture()
def client(_seeded_db):
    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _google_env(monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client-id.apps.googleusercontent.com")
    monkeypatch.delenv("GOOGLE_ALLOWED_DOMAINS", raising=False)
