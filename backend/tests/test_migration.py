"""舊資料庫（account 表還沒有 email / google_sub）啟動時要自動補欄位和 unique index，既有帳號不受影響。"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]


def run(code: str, db_url: str) -> str:
    env = dict(os.environ, DATABASE_URL=db_url, QUEUELESS_AI="off", PYTHONPATH=str(BACKEND_DIR))
    out = subprocess.run([sys.executable, "-c", code], cwd=BACKEND_DIR, env=env, capture_output=True, text=True, timeout=180)
    assert out.returncode == 0, out.stderr[-2000:]
    return out.stdout.strip()


def test_old_account_table_gets_google_columns():
    with tempfile.TemporaryDirectory() as tmp:
        url = f"sqlite:///{tmp}/old.db"
        run("import seed; seed.seed()", url)
        # 還原成舊版：拿掉 email / google_sub
        run(
            "from app.database import engine\n"
            "with engine.begin() as c:\n"
            "    c.exec_driver_sql('DROP INDEX IF EXISTS ix_account_email')\n"
            "    c.exec_driver_sql('DROP INDEX IF EXISTS ix_account_google_sub')\n"
            "    c.exec_driver_sql('ALTER TABLE account DROP COLUMN email')\n"
            "    c.exec_driver_sql('ALTER TABLE account DROP COLUMN google_sub')\n",
            url,
        )
        out = run(
            "from app.database import create_db_and_tables, engine\n"
            "from sqlalchemy import inspect\n"
            "create_db_and_tables()\n"
            "i = inspect(engine)\n"
            "cols = {c['name'] for c in i.get_columns('account')}\n"
            "idx = {x['name']: x['unique'] for x in i.get_indexes('account')}\n"
            "from sqlmodel import Session, select\n"
            "from app.models import Account\n"
            "with Session(engine) as s:\n"
            "    n = len(s.exec(select(Account)).all())\n"
            "print('email' in cols, 'google_sub' in cols, idx.get('ix_account_email'), idx.get('ix_account_google_sub'), n > 30)\n",
            url,
        )
        assert out.splitlines()[-1] == "True True 1 1 True"
