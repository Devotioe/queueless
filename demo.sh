#!/usr/bin/env bash
# demo.sh —— 一鍵啟動 Queueless demo：後端 (8000) + 學生端 (5173) + 店家端 (5174)
#
# 用法：
#   ./demo.sh              # 重設成範例資料並啟動（每次 demo 前建議這樣開）
#   ./demo.sh --keep-data  # 不重設資料庫，沿用上次的資料
#   ./demo.sh --lan        # 允許同一個 Wi-Fi 的手機連進來（會印出手機要開的網址）
# 按 Ctrl+C 會把三個服務一起關掉。第一次執行會自動安裝套件（需要網路）。

set -euo pipefail
cd "$(dirname "$0")"
ROOT="$PWD"
LOG_DIR="$ROOT/.demo-logs"
KEEP_DATA=0
LAN=0
for arg in "$@"; do
  case "$arg" in
    --keep-data) KEEP_DATA=1 ;;
    --lan) LAN=1 ;;
    -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
    *) echo "不認識的參數：$arg（可用 --keep-data、--lan）"; exit 1 ;;
  esac
done

need() { command -v "$1" >/dev/null 2>&1 || { echo "❌ 找不到 $1，請先安裝（$2）"; exit 1; }; }
need python3 "https://www.python.org/downloads/"
need node "https://nodejs.org/"
need npm "隨 Node.js 一起安裝"
need curl "macOS / Linux 通常內建"

# 用 localhost 檢查：vite 在部分系統只聽 IPv6（::1），用 127.0.0.1 會誤判
port_busy() { curl -s -o /dev/null --max-time 1 "http://localhost:$1" 2>/dev/null; }
for port in 8000 5173 5174; do
  if port_busy "$port"; then
    echo "❌ port $port 已經有程式在用了（可能是上次的 demo 還沒關）。請先關掉它再重跑。"
    exit 1
  fi
done

mkdir -p "$LOG_DIR"

# ---------- 1. 安裝套件（只有第一次會跑） ----------
if [ ! -x backend/.venv/bin/python ]; then
  echo "📦 建立 Python 虛擬環境並安裝後端套件…"
  python3 -m venv backend/.venv
  backend/.venv/bin/pip install -q -r backend/requirements.txt
fi
for app in web-student web-store; do
  if [ ! -d "$app/node_modules" ]; then
    echo "📦 安裝 $app 套件…"
    (cd "$app" && { npm ci --no-audit --no-fund >"$LOG_DIR/npm-$app.log" 2>&1 || npm install --no-audit --no-fund >>"$LOG_DIR/npm-$app.log" 2>&1; }) \
      || { echo "❌ $app 安裝失敗，請看 $LOG_DIR/npm-$app.log"; exit 1; }
  fi
done

# ---------- 2. 範例資料 ----------
if [ "$KEEP_DATA" = 0 ] || [ ! -f backend/queueless.db ]; then
  echo "🌱 重設範例資料…"
  (cd backend && .venv/bin/python seed.py)
fi

# ---------- 3. 啟動三個服務 ----------
PIDS=()
# npm 會再開 node 子程序，所以要連子孫行程一起關掉
kill_tree() {
  local pid="$1" child
  for child in $(pgrep -P "$pid" 2>/dev/null || true); do kill_tree "$child"; done
  kill "$pid" 2>/dev/null || true
}
cleanup() {
  trap - EXIT INT TERM
  echo; echo "🛑 關閉中…"
  for pid in "${PIDS[@]:-}"; do [ -n "$pid" ] && kill_tree "$pid"; done
  wait 2>/dev/null || true
  exit 0
}
trap cleanup EXIT INT TERM

# demo 期間讓回報 / 店家設定的有效時間拉長到 4 小時，簡報途中資料才不會過期變成「尚無資料」
export QUEUELESS_REPORT_WINDOW_MINUTES=240
export QUEUELESS_MANUAL_WAIT_MINUTES=240

HOST_ARGS=()
UVICORN_HOST=localhost
if [ "$LAN" = 1 ]; then HOST_ARGS=(--host); UVICORN_HOST=0.0.0.0; fi

(cd backend && exec .venv/bin/uvicorn app.main:app --host "$UVICORN_HOST" --port 8000 >"$LOG_DIR/backend.log" 2>&1) &
PIDS+=($!)
(cd web-student && exec npm run dev -- ${HOST_ARGS[@]+"${HOST_ARGS[@]}"} >"$LOG_DIR/web-student.log" 2>&1) &
PIDS+=($!)
(cd web-store && exec npm run dev -- ${HOST_ARGS[@]+"${HOST_ARGS[@]}"} >"$LOG_DIR/web-store.log" 2>&1) &
PIDS+=($!)

wait_for() {
  local name="$1" url="$2"
  for _ in $(seq 1 60); do
    curl -s -o /dev/null --max-time 1 "$url" && return 0
    sleep 0.5
  done
  echo "❌ $name 沒有成功啟動，請看 $LOG_DIR 裡的 log"; exit 1
}
wait_for "後端" http://localhost:8000/health
wait_for "學生端" http://localhost:5173
wait_for "店家端" http://localhost:5174

LAN_IP=""
if [ "$LAN" = 1 ]; then
  LAN_IP=$( (hostname -I 2>/dev/null | awk '{print $1}') || true )
  [ -n "$LAN_IP" ] || LAN_IP=$( (ipconfig getifaddr en0 2>/dev/null) || true )
fi

cat <<MSG

✅ Queueless demo 已啟動
   🎓 學生端  http://localhost:5173   （建議用瀏覽器開發者工具切成手機寬度，或直接用手機）
   🏪 店家端  http://localhost:5174   （投影在另一個視窗 / 平板）
   ⚙️  API 文件 http://localhost:8000/docs
MSG
[ -n "$LAN_IP" ] && echo "   📱 手機（同一個 Wi-Fi）學生端 http://$LAN_IP:5173　店家端 http://$LAN_IP:5174"
cat <<MSG
   📝 log 在 $LOG_DIR/
   按 Ctrl+C 關閉全部服務。簡報流程請看 DEMO.md

MSG

# 任何一個服務掛掉就整組結束，避免 demo 到一半才發現少一個
# macOS 內建 bash 3.2 沒有 wait -n，改成每秒檢查三個服務還在不在
while :; do
  for pid in "${PIDS[@]}"; do
    kill -0 "$pid" 2>/dev/null || break 2
  done
  sleep 1
done
echo "⚠️ 有服務意外結束了，請看 $LOG_DIR/ 的 log"
