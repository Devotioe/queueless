#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo.py —— 一鍵啟動 Queueless demo（macOS / Linux / Windows 用同一個指令）
後端 (8760) + 學生端 (5760) + 店家端 (5761) + 管理端 (5762)

用法（在專案根目錄）：
  python demo.py              # 重設成範例資料並啟動（每次 demo 前建議這樣開）
  python demo.py --keep-data  # 不重設資料庫，沿用上次的資料（也可用 -KeepData）
  python demo.py --lan        # 允許同一個 Wi-Fi 的手機連進來（會印出手機要開的網址；也可用 -Lan）
  python demo.py --fake-now "2026-12-14 12:10"
                              # 假裝現在是這個時間（台灣時間）：店家依營業時間開關，晚上或週末報告時用這個，才不會整排「休息中」
                              # 時間會從那一刻開始照常流動；加 --fake-freeze 就停住不動（也可以先設環境變數 QUEUELESS_FAKE_NOW）
  python demo.py --port-base 9000
                              # port 被其他程式佔用時，整組換掉：後端 9000、學生端 9001、店家端 9002、管理端 9003
                              # （預設等於 --port-base 8760，但前端是 5760～5762；也可用 --port-base=9000 或 -PortBase 9000）
（Mac 如果沒有 python 這個指令，改打 python3 demo.py；Windows 也可以用 py -3 demo.py）
按 Ctrl+C 會把四個服務一起關掉。第一次執行會自動安裝套件（需要網路）。
需要 Python 3.10 以上與 Node.js（只用標準函式庫，不需額外安裝）。
"""

import sys

# 避免 Windows cp950 之類的主控台印 emoji / 中文時當掉
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

if sys.version_info < (3, 10):
    print("❌ 需要 Python 3.10 以上（目前是 {}.{}），請先安裝新版（https://www.python.org/downloads/）".format(*sys.version_info[:2]))
    sys.exit(1)

import atexit
import os
import shutil
import signal
import socket
import subprocess
import time
import urllib.request
import webbrowser
from pathlib import Path

IS_WINDOWS = os.name == "nt"
ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
LOG_DIR = ROOT / ".demo-logs"
DEFAULT_PORT_BASE = 8760
# 預設：後端 8760，學生端 5760、店家端 5761、管理端 5762
BACKEND_PORT, STUDENT_PORT, STORE_PORT, ADMIN_PORT = 8760, 5760, 5761, 5762


def ports_for(port_base):
    """--port-base N：後端 N、學生端 N+1、店家端 N+2、管理端 N+3（預設的 8760 例外，前端用 5760～5762）。"""
    if port_base is None or port_base == DEFAULT_PORT_BASE:
        return BACKEND_PORT, STUDENT_PORT, STORE_PORT, ADMIN_PORT
    return port_base, port_base + 1, port_base + 2, port_base + 3
DB_OLD_MSG = "資料庫是舊版格式，請在 backend/ 執行 `python seed.py` 重建（或直接重跑 `python demo.py`，不要加 --keep-data）"

children = []  # [(name, Popen)]
_cleaned = False


def say(msg=""):
    print(msg, flush=True)


def fail(msg, code=1):
    say(msg)
    sys.exit(code)


# ---------- 參數 ----------
def parse_args(argv):
    keep_data = lan = False
    port_base = None
    fake_now = None
    fake_freeze = False
    argv = list(argv)
    i = 0
    while i < len(argv):
        arg = argv[i]
        low = arg.lower()
        if low.startswith(("--fake-now=", "-fakenow=")) or low in ("--fake-now", "-fakenow"):
            if "=" in arg:
                fake_now = arg.split("=", 1)[1]
            else:
                i += 1
                if i >= len(argv):
                    fail('--fake-now 後面要接時間，例如 --fake-now "2026-12-14 12:10"')
                fake_now = argv[i]
            i += 1
            continue
        if low.startswith(("--port-base=", "-portbase=")):
            value = arg.split("=", 1)[1]
        elif low in ("--port-base", "-portbase"):
            i += 1
            if i >= len(argv):
                fail("--port-base 後面要接一個數字，例如 --port-base 9000")
            value = argv[i]
        else:
            value = None
        if value is not None:
            if not value.isdigit() or not (1024 <= int(value) <= 65532):
                fail(f"--port-base 要是 1024～65532 之間的整數（收到：{value}）")
            port_base = int(value)
            i += 1
            continue
        if low in ("--keep-data", "-keepdata"):
            keep_data = True
        elif low in ("--lan", "-lan"):
            lan = True
        elif low in ("--fake-freeze", "-fakefreeze"):
            fake_freeze = True
        elif low in ("-h", "--help", "-help", "/?"):
            say((__doc__ or "").strip())
            sys.exit(0)
        else:
            fail(f"不認識的參數：{arg}（可用 --keep-data、--lan、--port-base N、--fake-now '2026-12-14 12:10'、--fake-freeze）")
        i += 1
    return keep_data, lan, port_base, fake_now, fake_freeze


def apply_fake_clock(fake_now, fake_freeze):
    """--fake-now / 環境變數 QUEUELESS_FAKE_NOW：整組服務（範例資料、後端）一起用假時間。回傳要印的說明；沒有假時間回傳 None。"""
    if fake_now is not None:
        os.environ["QUEUELESS_FAKE_NOW"] = fake_now
    if fake_freeze:
        os.environ["QUEUELESS_FAKE_FREEZE"] = "1"
    text = os.environ.get("QUEUELESS_FAKE_NOW", "").strip()
    if not text:
        return None
    os.environ["QUEUELESS_FAKE_ANCHOR"] = str(time.time())  # 範例資料和後端用同一個起點算「假的現在」
    from datetime import datetime
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"):
        try:
            when = datetime.strptime(text, fmt)
            break
        except ValueError:
            continue
    else:
        fail(f'❌ 假時間格式要像 "2026-12-14 12:10"（台灣時間），收到：{text}')
    freeze = os.environ.get("QUEUELESS_FAKE_FREEZE", "").strip().lower() in ("1", "true", "yes", "on")
    weekday = "一二三四五六日"[when.weekday()]
    return f"{when:%Y-%m-%d %H:%M}（週{weekday}，台灣時間）" + ("，時間停住不動" if freeze else "，從這一刻起照常流動")


# ---------- 小工具 ----------
def venv_python():
    sub = ("Scripts", "python.exe") if IS_WINDOWS else ("bin", "python")
    return BACKEND / ".venv" / sub[0] / sub[1]


def port_busy(port):
    # 用 localhost 檢查：vite 在部分系統只聽 IPv6（::1），用 127.0.0.1 會誤判
    try:
        with socket.create_connection(("localhost", port), timeout=1):
            return True
    except OSError:
        return False


_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def http_ok(url):
    try:
        with _opener.open(url, timeout=1.5) as resp:
            return resp.status < 500
    except urllib.error.HTTPError as e:
        return e.code < 500
    except Exception:
        return False


def child_env():
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def ai_status():
    """AI 推薦有沒有設定 key（只判斷有沒有，絕對不會把 key 印出來）。key 可以在環境變數，或專案根目錄 / backend 的 .env。"""
    keys = {"OPENAI_API_KEY": os.environ.get("OPENAI_API_KEY", ""), "OPENAI_MODEL": os.environ.get("OPENAI_MODEL", ""),
            "QUEUELESS_AI": os.environ.get("QUEUELESS_AI", "")}
    for path in (ROOT / ".env", BACKEND / ".env"):
        try:
            lines = path.read_text(encoding="utf-8-sig").splitlines()
        except OSError:
            continue
        for line in lines:
            line = line.strip()
            if line.startswith("export "):
                line = line[7:].lstrip()
            name, _, value = line.partition("=")
            name, value = name.strip(), value.strip().strip("\"'")
            if name in keys and not keys[name] and value and not line.startswith("#"):
                keys[name] = value
    if keys["QUEUELESS_AI"].lower() in ("0", "off", "false", "no"):
        return "已關閉（QUEUELESS_AI=off）→ 只用規則推薦"
    if not keys["OPENAI_API_KEY"]:
        return "沒有設定 OPENAI_API_KEY → 自動用規則推薦（怎麼設定請看 README 的「AI 推薦」）"
    return "已啟用（模型 {}）".format(keys["OPENAI_MODEL"] or "gpt-6-luna")


def google_status(student_port):
    """政大 Google 登入有沒有設定 GOOGLE_CLIENT_ID（只判斷有沒有；Client ID 不是秘密，但也不整串印出來）。"""
    client_id = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
    if not client_id:
        for path in (ROOT / ".env", BACKEND / ".env"):
            try:
                lines = path.read_text(encoding="utf-8-sig").splitlines()
            except OSError:
                continue
            for line in lines:
                line = line.strip()
                if line.startswith("export "):
                    line = line[7:].lstrip()
                name, _, value = line.partition("=")
                if name.strip() == "GOOGLE_CLIENT_ID" and not line.startswith("#") and value.strip().strip("\"'") and not client_id:
                    client_id = value.strip().strip("\"'")
    if not client_id:
        return "沒有設定 GOOGLE_CLIENT_ID → 不顯示 Google 按鈕，只能用手機 + 密碼登入（設定方式請看 README 的「政大 Google 登入」）"
    return f"已啟用（Client ID {client_id[:14]}…）。Google Cloud 的「已授權的 JavaScript 來源」要有 http://localhost:{student_port}"


def run_logged(cmd, cwd, log_path, append=False):
    with open(log_path, "ab" if append else "wb") as log:
        return subprocess.run(cmd, cwd=str(cwd), stdout=log, stderr=subprocess.STDOUT, env=child_env()).returncode


def rmtree(path):
    def onerror(func, p, _exc):
        try:
            os.chmod(p, 0o700)
            func(p)
        except Exception:
            pass

    shutil.rmtree(path, onerror=onerror)


def venv_usable(py):
    if not py.exists():
        return False
    try:
        return subprocess.run([str(py), "-c", "import sys"], stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=30).returncode == 0
    except Exception:
        return False


def venv_has_deps(py):
    try:
        return subprocess.run([str(py), "-c", "import uvicorn, fastapi, sqlmodel"], cwd=str(BACKEND),
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60).returncode == 0
    except Exception:
        return False


def find_npm():
    names = ("npm.cmd", "npm") if IS_WINDOWS else ("npm",)
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    return None


def lan_ip():
    # 連一個外部位址（UDP 不會真的送封包）取得這台電腦走區網的 IP
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            if ip and not ip.startswith("127."):
                return ip
    except OSError:
        pass
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if not ip.startswith("127."):
                return ip
    except OSError:
        pass
    return ""


# ---------- 關閉所有服務 ----------
def kill_tree(proc):
    try:
        if IS_WINDOWS:
            # npm 會再開 node 子程序，所以要連子孫行程一起關掉
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
        else:
            os.killpg(proc.pid, signal.SIGTERM)
    except Exception:
        pass


def cleanup(*_args):
    global _cleaned
    if _cleaned:
        return
    _cleaned = True
    if children:
        say()
        say("🛑 關閉中…")
    for _name, proc in children:
        kill_tree(proc)
    deadline = time.time() + 5
    for _name, proc in children:
        try:
            proc.wait(timeout=max(0.1, deadline - time.time()))
        except Exception:
            if not IS_WINDOWS:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except Exception:
                    pass
    for _name, proc in children:
        if IS_WINDOWS and proc.poll() is None:
            kill_tree(proc)


def install_handlers():
    atexit.register(cleanup)

    def on_term(_signum, _frame):
        raise SystemExit(0)

    # 有些啟動方式（背景執行等）會讓 SIGINT 被忽略，這裡明確接管，確保 Ctrl+C 一定能關掉全部服務
    try:
        signal.signal(signal.SIGINT, signal.default_int_handler)
    except (ValueError, OSError):
        pass
    for sig_name in ("SIGTERM", "SIGHUP", "SIGBREAK"):
        sig = getattr(signal, sig_name, None)
        if sig is not None:
            try:
                signal.signal(sig, on_term)
            except (ValueError, OSError):
                pass
    if IS_WINDOWS:
        try:
            import ctypes

            handler_type = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_uint)

            def console_handler(ctrl_type):
                if ctrl_type in (2, 5, 6):  # 關閉視窗 / 登出 / 關機
                    cleanup()
                    return 1
                return 0

            global _console_handler
            _console_handler = handler_type(console_handler)  # 要留著參照，否則會被回收
            ctypes.windll.kernel32.SetConsoleCtrlHandler(_console_handler, 1)
        except Exception:
            pass


def spawn(name, cmd, cwd, log_name, extra_env=None):
    kwargs = {}
    env = child_env()
    env.update(extra_env or {})
    if IS_WINDOWS:
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    log = open(LOG_DIR / log_name, "wb")
    proc = subprocess.Popen(cmd, cwd=str(cwd), stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                            env=env, **kwargs)
    log.close()
    children.append((name, proc))
    return proc


def backend_log_says_old_schema():
    try:
        return "資料庫是舊版格式" in (LOG_DIR / "backend.log").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False


def wait_for(name, url):
    for _ in range(120):
        for _n, proc in children:
            if proc.poll() is not None:
                if backend_log_says_old_schema():
                    say(f"❌ {DB_OLD_MSG}")
                fail(f"❌ {name} 沒有成功啟動，請看 {LOG_DIR} 裡的 log")
        if http_ok(url):
            return
        time.sleep(0.5)
    fail(f"❌ {name} 沒有成功啟動，請看 {LOG_DIR} 裡的 log")


def check_old_schema(py):
    code = (
        "from app.database import engine\n"
        "from sqlalchemy import inspect\n"
        "try:\n"
        "    cols = {c['name'] for c in inspect(engine).get_columns('order')}\n"
        "except Exception:\n"
        "    cols = set()\n"
        "print('old' if ('pickup_number' not in cols or 'phone' not in cols) else 'ok')\n"
    )
    try:
        out = subprocess.run([str(py), "-c", code], cwd=str(BACKEND), capture_output=True, text=True,
                             env=child_env(), timeout=60).stdout.strip()
    except Exception:
        return False
    return out == "old"


def main():
    keep_data, lan, port_base, fake_now, fake_freeze = parse_args(sys.argv[1:])
    fake_clock = apply_fake_clock(fake_now, fake_freeze)
    backend_port, student_port, store_port, admin_port = ports_for(port_base)

    node = shutil.which("node")
    if not node:
        fail("❌ 找不到 node，請先安裝（https://nodejs.org/）")
    npm = find_npm()
    if not npm:
        fail("❌ 找不到 npm，請先安裝（隨 Node.js 一起安裝）")

    for port in (backend_port, student_port, store_port, admin_port):
        if port_busy(port):
            fail(f"❌ port {port} 已經有程式在用了（可能是上次的 demo 還沒關）。請先關掉它再重跑。")

    LOG_DIR.mkdir(exist_ok=True)
    install_handlers()

    # ---------- 1. 安裝套件（只有第一次會跑） ----------
    vpy = venv_python()
    venv_dir = BACKEND / ".venv"
    if venv_dir.exists() and not venv_usable(vpy):
        say("♻️  偵測到壞掉或來自其他作業系統的虛擬環境，重新建立…")
        rmtree(venv_dir)
    need_pip = False
    if not venv_dir.exists():
        say("📦 建立 Python 虛擬環境並安裝後端套件…")
        if subprocess.run([sys.executable, "-m", "venv", str(venv_dir)]).returncode != 0 or not vpy.exists():
            fail("❌ 無法建立 Python 虛擬環境")
        need_pip = True
    elif not venv_has_deps(vpy):
        say("📦 安裝後端套件…")
        need_pip = True
    if need_pip:
        rc = subprocess.run([str(vpy), "-m", "pip", "install", "-q", "-r", str(BACKEND / "requirements.txt")],
                            env=child_env()).returncode
        if rc != 0:
            fail("❌ 後端套件安裝失敗，請確認網路連線後重跑")

    for app in ("web-student", "web-store", "web-admin"):
        app_dir = ROOT / app
        if not (app_dir / "node_modules").is_dir():
            say(f"📦 安裝 {app} 套件…")
            log = LOG_DIR / f"npm-{app}.log"
            ok = False
            if (app_dir / "package-lock.json").exists():
                ok = run_logged([npm, "ci", "--no-audit", "--no-fund"], app_dir, log) == 0
            if not ok:
                ok = run_logged([npm, "install", "--no-audit", "--no-fund"], app_dir, log, append=True) == 0
            if not ok:
                fail(f"❌ {app} 安裝失敗，請看 {log}")

    # ---------- 2. 範例資料 ----------
    db = BACKEND / "queueless.db"
    if not keep_data or not db.exists():
        say("🌱 重設範例資料…")
        if subprocess.run([str(vpy), "seed.py"], cwd=str(BACKEND), env=child_env()).returncode != 0:
            fail("❌ 無法寫入範例資料，請看上方訊息")
    elif check_old_schema(vpy):
        fail(f"❌ {DB_OLD_MSG}")

    # ---------- 3. 啟動四個服務 ----------
    uvicorn_host = "0.0.0.0" if lan else "localhost"
    host_args = ["--host"] if lan else []
    frontend_ports = f"{student_port},{store_port},{admin_port}"
    spawn("後端", [str(vpy), "-m", "uvicorn", "app.main:app", "--host", uvicorn_host, "--port", str(backend_port)],
          BACKEND, "backend.log", {"QUEUELESS_FRONTEND_PORTS": frontend_ports})
    # 前端：QUEUELESS_WEB_PORT 決定 vite 的 port，VITE_API_PORT 讓網頁知道後端在哪個 port
    for name, app, port, log in (("學生端", "web-student", student_port, "web-student.log"),
                                 ("店家端", "web-store", store_port, "web-store.log"),
                                 ("管理端", "web-admin", admin_port, "web-admin.log")):
        spawn(name, [npm, "run", "dev", "--"] + host_args, ROOT / app, log,
              {"QUEUELESS_WEB_PORT": str(port), "VITE_API_PORT": str(backend_port)})

    wait_for("後端", f"http://127.0.0.1:{backend_port}/docs")
    wait_for("學生端", f"http://localhost:{student_port}")
    wait_for("店家端", f"http://localhost:{store_port}")
    wait_for("管理端", f"http://localhost:{admin_port}")

    ip = lan_ip() if lan else ""
    say()
    say("✅ Queueless demo 已啟動")
    say(f"   🎓 學生端  http://localhost:{student_port}   （建議用瀏覽器開發者工具切成手機寬度，或直接用手機）")
    say(f"   🏪 店家端  http://localhost:{store_port}/#board   （櫃台點餐 / 訂單看板 / 報表，要登入）")
    say(f"   📣 叫號螢幕 http://localhost:{store_port}/?store=6#calling （大隻佬食堂，不用登入，可直接投影）")
    say(f"   🛠️  管理端  http://localhost:{admin_port}   （總覽 / 店家管理 / 帳號管理）")
    say(f"   ⚙️  API 文件 http://localhost:{backend_port}/docs")
    say(f"   ✨ AI 推薦  {ai_status()}")
    say(f"   🔐 Google 登入  {google_status(student_port)}")
    if fake_clock:
        say(f"   🕒 假時間  {fake_clock}（店家營業 / 休息、取餐預估都以這個時間為準）")
    else:
        say("   🕒 時間  用真實時間，店家依營業時間開關（晚上或週末大多休息中；簡報前可用 --fake-now '2026-12-14 12:10' 假裝是平日中午）")
    if ip:
        say(f"   📱 手機（同一個 Wi-Fi）學生端 http://{ip}:{student_port}　店家端 http://{ip}:{store_port}　管理端 http://{ip}:{admin_port}")
    say("   🔑 demo 帳號（課堂等級登入，走一般 HTTP，別用真實密碼）：")
    say("      學生  0912-345-678 / demo1234（陳小美，沒有任何訂單）")
    say("      店家  store6 / store123（大隻佬食堂；其他店是 store<店家編號> / store123）")
    say("      管理員 admin / admin123")
    say(f"   📝 log 在 {LOG_DIR}{os.sep}")
    say("   按 Ctrl+C 關閉全部服務。簡報流程請看 DEMO.md")
    say()
    try:
        webbrowser.open(f"http://localhost:{student_port}")
    except Exception:
        pass

    # 任何一個服務掛掉就整組結束，避免 demo 到一半才發現少一個
    while True:
        for _name, proc in children:
            if proc.poll() is not None:
                say(f"⚠️ 有服務意外結束了，請看 {LOG_DIR}{os.sep} 的 log")
                if backend_log_says_old_schema():
                    say(f"❌ {DB_OLD_MSG}")
                return 1
        time.sleep(1)


if __name__ == "__main__":
    code = 0
    try:
        code = main()
    except KeyboardInterrupt:
        code = 0
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    finally:
        cleanup()
    sys.exit(code)
