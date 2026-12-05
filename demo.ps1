# demo.ps1 —— 一鍵啟動 Queueless demo：後端 (8000) + 學生端 (5173) + 店家端 (5174)
#
# 用法（請用 demo.cmd 啟動，才會在失敗時暫停、方便雙擊）：
#   demo.cmd              # 重設成範例資料並啟動（每次 demo 前建議這樣開）
#   demo.cmd --keep-data  # 不重設資料庫，沿用上次的資料（也可用 -KeepData）
#   demo.cmd --lan        # 允許同一個 Wi-Fi 的手機連進來（會印出手機要開的網址；也可用 -Lan）
# 按 Ctrl+C 或關閉視窗會把三個服務一起關掉。第一次執行會自動安裝套件（需要網路）。

$ErrorActionPreference = 'Continue'
Set-Location -LiteralPath $PSScriptRoot
$Root = (Get-Location).Path
$LogDir = Join-Path $Root '.demo-logs'
$KeepData = $false
$Lan = $false

function Show-Usage {
  $lines = @(
    'demo.ps1 —— 一鍵啟動 Queueless demo：後端 (8000) + 學生端 (5173) + 店家端 (5174)',
    '',
    '用法：',
    '  demo.cmd              # 重設成範例資料並啟動（每次 demo 前建議這樣開）',
    '  demo.cmd --keep-data  # 不重設資料庫，沿用上次的資料（也可用 -KeepData）',
    '  demo.cmd --lan        # 允許同一個 Wi-Fi 的手機連進來（會印出手機要開的網址；也可用 -Lan）',
    '按 Ctrl+C 或關閉視窗會把三個服務一起關掉。第一次執行會自動安裝套件（需要網路）。'
  )
  foreach ($line in $lines) { Write-Host $line }
}

foreach ($arg in @($args)) {
  switch -Regex ($arg) {
    '^(?i)(--keep-data|-KeepData)$' { $KeepData = $true; continue }
    '^(?i)(--lan|-Lan)$' { $Lan = $true; continue }
    '^(?i)(--help|-h|-Help|/\?)$' { Show-Usage; exit 0 }
    default {
      Write-Host "不認識的參數：$arg（可用 --keep-data、--lan）"
      exit 1
    }
  }
}

function Test-WindowsAppsStub {
  param([string]$Path)
  if ([string]::IsNullOrEmpty($Path)) { return $true }
  if ($Path -match '(?i)\\WindowsApps\\') { return $true }
  if (-not (Test-Path -LiteralPath $Path)) { return $false }
  try {
    $item = Get-Item -LiteralPath $Path -ErrorAction Stop
    if ($item.Length -eq 0) { return $true }
  } catch {
    return $true
  }
  return $false
}

function Get-PythonFromCommand {
  param([string]$Command, [string[]]$PrefixArgs)
  $cmd = Get-Command $Command -ErrorAction SilentlyContinue
  if (-not $cmd) { return $null }
  $src = $null
  if ($cmd.Source) { $src = $cmd.Source } elseif ($cmd.Path) { $src = $cmd.Path }
  if (Test-WindowsAppsStub $src) { return 'STUB' }
  $allArgs = @()
  if ($PrefixArgs) { $allArgs += $PrefixArgs }
  $allArgs += @('-c', 'import sys; print(sys.executable); print(sys.version_info[0]*100+sys.version_info[1])')
  $out = & $Command @allArgs 2>$null
  if ($LASTEXITCODE -ne 0 -or -not $out) { return $null }
  $lines = @($out | ForEach-Object { "$_".Trim() } | Where-Object { $_ })
  if ($lines.Count -lt 2) { return $null }
  $exe = $lines[0]
  $ver = 0
  if (-not [int]::TryParse($lines[1], [ref]$ver)) { return $null }
  if (Test-WindowsAppsStub $exe) { return 'STUB' }
  if ($ver -lt 310) { return "OLD:$ver" }
  return $exe
}

function Resolve-PythonExe {
  $sawStub = $false
  $sawOld = $false
  $candidates = @(
    @{ Command = 'py'; PrefixArgs = @('-3') },
    @{ Command = 'python'; PrefixArgs = @() }
  )
  foreach ($c in $candidates) {
    $result = Get-PythonFromCommand -Command $c.Command -PrefixArgs $c.PrefixArgs
    if ($null -eq $result) { continue }
    if ($result -eq 'STUB') { $sawStub = $true; continue }
    if ($result -like 'OLD:*') { $sawOld = $true; continue }
    return $result
  }
  if ($sawStub) {
    Write-Host "❌ 找到的 python 是 Microsoft Store 的安裝捷徑，不是真正的 Python。請先安裝（https://www.python.org/downloads/ ），安裝時請勾選 Add python.exe to PATH。"
    exit 1
  }
  if ($sawOld) {
    Write-Host "❌ 找不到 Python 3.10 以上，請先安裝（https://www.python.org/downloads/ ）"
    exit 1
  }
  Write-Host "❌ 找不到 python，請先安裝（https://www.python.org/downloads/ ）"
  exit 1
}

function Resolve-NpmCmd {
  $npm = Get-Command 'npm.cmd' -ErrorAction SilentlyContinue
  if (-not $npm) { $npm = Get-Command 'npm' -ErrorAction SilentlyContinue }
  if (-not $npm) { return $null }
  if ($npm.Source) { return $npm.Source }
  return $npm.Path
}

function Test-HttpUrl {
  param([string]$Url)
  $curl = Get-Command 'curl.exe' -ErrorAction SilentlyContinue
  if ($curl) {
    & curl.exe -s -o NUL --max-time 1 $Url 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) { return $true }
    return $false
  }
  try {
    $req = [System.Net.WebRequest]::Create($Url)
    $req.Method = 'GET'
    $req.Timeout = 1000
    $resp = $req.GetResponse()
    $resp.Close()
    return $true
  } catch {
    return $false
  }
}

function New-LaunchCmd {
  param(
    [string]$FilePath,
    [string[]]$ArgumentList,
    [string]$WorkingDirectory,
    [string]$LogFile,
    [bool]$Append
  )
  $quotedArgs = @()
  foreach ($a in @($ArgumentList)) {
    $quotedArgs += ('"{0}"' -f ($a -replace '"', '""'))
  }
  $redir = '>'
  if ($Append) { $redir = '>>' }
  $suffix = '.launch.cmd'
  if ($Append) { $suffix = '.launch-append.cmd' }
  $bat = $LogFile + $suffix
  $content = @(
    '@echo off',
    ('cd /d "{0}"' -f $WorkingDirectory),
    ('"{0}" {1} {2}"{3}" 2>&1' -f $FilePath, ($quotedArgs -join ' '), $redir, $LogFile)
  )
  $utf8NoBom = New-Object System.Text.UTF8Encoding $false
  [System.IO.File]::WriteAllLines($bat, [string[]]$content, $utf8NoBom)
  return $bat
}

function Start-LoggedProcess {
  param(
    [string]$FilePath,
    [string[]]$ArgumentList,
    [string]$WorkingDirectory,
    [string]$LogFile,
    [switch]$Wait,
    [switch]$Append
  )
  $bat = New-LaunchCmd -FilePath $FilePath -ArgumentList $ArgumentList -WorkingDirectory $WorkingDirectory -LogFile $LogFile -Append $Append.IsPresent
  $startArgs = @{
    FilePath = $env:ComSpec
    ArgumentList = @('/c', ('"{0}"' -f $bat))
    WorkingDirectory = $WorkingDirectory
    PassThru = $true
    NoNewWindow = $true
  }
  if ($Wait) { $startArgs['Wait'] = $true }
  $p = Start-Process @startArgs
  return $p
}

function Get-LanIPv4 {
  $private = $null
  $any = $null
  try {
    $addrs = @(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction Stop |
      Where-Object {
        $_.IPAddress -notmatch '^127\.' -and
        $_.IPAddress -notmatch '^169\.254\.'
      })
    foreach ($a in $addrs) {
      if ($a.IPAddress -match '^(10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[01])\.)') {
        if ($null -eq $private) { $private = $a.IPAddress }
      } elseif ($null -eq $any) {
        $any = $a.IPAddress
      }
    }
  } catch {}
  if ($private) { return $private }
  if ($any) { return $any }
  try {
    $rows = @(ipconfig 2>$null | Select-String -Pattern 'IPv4')
    foreach ($row in $rows) {
      if ($row.Line -match '(\d+\.\d+\.\d+\.\d+)') {
        $ip = $Matches[1]
        if ($ip -notmatch '^127\.' -and $ip -notmatch '^169\.254\.') { return $ip }
      }
    }
  } catch {}
  return ''
}

function Test-OldSchema {
  param([string]$VenvPython)
  $db = Join-Path $Root 'backend\queueless.db'
  if (-not (Test-Path -LiteralPath $db)) { return $false }
  $code = @'
from app.database import engine
from sqlalchemy import inspect
try:
    cols = {c["name"] for c in inspect(engine).get_columns("order")}
except Exception:
    cols = set()
print("old" if ("pickup_number" not in cols or "phone" not in cols) else "ok")
'@
  $out = ''
  Push-Location (Join-Path $Root 'backend')
  try {
    $out = & $VenvPython -c $code 2>$null
  } finally {
    Pop-Location
  }
  if (("$out").Trim() -eq 'old') { return $true }
  return $false
}

function Register-KillOnCloseJob {
  if ('JobUtil' -as [type]) { return }
  $source = @"
using System;
using System.Runtime.InteropServices;
public static class JobUtil {
  [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
  public static extern IntPtr CreateJobObject(IntPtr lpJobAttributes, string lpName);
  [DllImport("kernel32.dll", SetLastError = true)]
  public static extern bool SetInformationJobObject(IntPtr hJob, int JobObjectInfoClass, IntPtr lpJobObjectInfo, uint cbJobObjectInfoLength);
  [DllImport("kernel32.dll", SetLastError = true)]
  public static extern bool AssignProcessToJobObject(IntPtr hJob, IntPtr hProcess);

  [StructLayout(LayoutKind.Sequential)]
  public struct IO_COUNTERS {
    public ulong ReadOperationCount;
    public ulong WriteOperationCount;
    public ulong OtherOperationCount;
    public ulong ReadTransferCount;
    public ulong WriteTransferCount;
    public ulong OtherTransferCount;
  }
  [StructLayout(LayoutKind.Sequential)]
  public struct JOBOBJECT_BASIC_LIMIT_INFORMATION {
    public long PerProcessUserTimeLimit;
    public long PerJobUserTimeLimit;
    public uint LimitFlags;
    public UIntPtr MinimumWorkingSetSize;
    public UIntPtr MaximumWorkingSetSize;
    public uint ActiveProcessLimit;
    public UIntPtr Affinity;
    public uint PriorityClass;
    public uint SchedulingClass;
  }
  [StructLayout(LayoutKind.Sequential)]
  public struct JOBOBJECT_EXTENDED_LIMIT_INFORMATION {
    public JOBOBJECT_BASIC_LIMIT_INFORMATION BasicLimitInformation;
    public IO_COUNTERS IoInfo;
    public UIntPtr ProcessMemoryLimit;
    public UIntPtr JobMemoryLimit;
    public UIntPtr PeakProcessMemoryUsed;
    public UIntPtr PeakJobMemoryUsed;
  }
  public const int JobObjectExtendedLimitInformation = 9;
  public const uint JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000;

  public static IntPtr CreateKillOnCloseJob() {
    IntPtr hJob = CreateJobObject(IntPtr.Zero, null);
    if (hJob == IntPtr.Zero) throw new System.ComponentModel.Win32Exception();
    var info = new JOBOBJECT_EXTENDED_LIMIT_INFORMATION();
    info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    int length = Marshal.SizeOf(typeof(JOBOBJECT_EXTENDED_LIMIT_INFORMATION));
    IntPtr ptr = Marshal.AllocHGlobal(length);
    try {
      Marshal.StructureToPtr(info, ptr, false);
      if (!SetInformationJobObject(hJob, JobObjectExtendedLimitInformation, ptr, (uint)length))
        throw new System.ComponentModel.Win32Exception();
    } finally {
      Marshal.FreeHGlobal(ptr);
    }
    return hJob;
  }
}
"@
  try {
    Add-Type -TypeDefinition $source -ErrorAction Stop | Out-Null
  } catch {}
}

function Add-ProcessToJob {
  param($Process, $JobHandle)
  if ($null -eq $Process -or $JobHandle -eq [IntPtr]::Zero) { return }
  if (-not ('JobUtil' -as [type])) { return }
  try {
    [JobUtil]::AssignProcessToJobObject($JobHandle, $Process.Handle) | Out-Null
  } catch {}
}

# ---------- 0. 檢查環境 ----------
try { $Host.UI.RawUI.WindowTitle = 'Queueless demo' } catch {}

$PythonExe = Resolve-PythonExe

$node = Get-Command 'node' -ErrorAction SilentlyContinue
if (-not $node) {
  Write-Host "❌ 找不到 node，請先安裝（https://nodejs.org/）"
  exit 1
}
$NpmCmd = Resolve-NpmCmd
if (-not $NpmCmd) {
  Write-Host "❌ 找不到 npm，請先安裝（隨 Node.js 一起安裝）"
  exit 1
}

foreach ($port in @(8000, 5173, 5174)) {
  if (Test-HttpUrl "http://localhost:$port") {
    Write-Host "❌ port $port 已經有程式在用了（可能是上次的 demo 還沒關）。請先關掉它再重跑。"
    exit 1
  }
}

if (-not (Test-Path -LiteralPath $LogDir)) {
  New-Item -ItemType Directory -Path $LogDir | Out-Null
}

# ---------- 1. 安裝套件（只有第一次會跑） ----------
$VenvPython = Join-Path $Root 'backend\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $VenvPython)) {
  Write-Host "📦 建立 Python 虛擬環境並安裝後端套件…"
  $backendDir = Join-Path $Root 'backend'
  & $PythonExe -m venv (Join-Path $backendDir '.venv')
  if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $VenvPython)) {
    Write-Host "❌ 無法建立 Python 虛擬環境"
    exit 1
  }
  $req = Join-Path $backendDir 'requirements.txt'
  & $VenvPython -m pip install -q -r $req
  if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ 後端套件安裝失敗"
    exit 1
  }
}

foreach ($app in @('web-student', 'web-store')) {
  $appDir = Join-Path $Root $app
  $nodeModules = Join-Path $appDir 'node_modules'
  if (-not (Test-Path -LiteralPath $nodeModules)) {
    Write-Host "📦 安裝 $app 套件…"
    $log = Join-Path $LogDir "npm-$app.log"
    $ok = $false
    $lock = Join-Path $appDir 'package-lock.json'
    if (Test-Path -LiteralPath $lock) {
      $p = Start-LoggedProcess -FilePath $NpmCmd -ArgumentList @('ci', '--no-audit', '--no-fund') -WorkingDirectory $appDir -LogFile $log -Wait
      if ($p -and $p.ExitCode -eq 0) { $ok = $true }
    }
    if (-not $ok) {
      $p = Start-LoggedProcess -FilePath $NpmCmd -ArgumentList @('install', '--no-audit', '--no-fund') -WorkingDirectory $appDir -LogFile $log -Wait -Append
      if ($p -and $p.ExitCode -eq 0) { $ok = $true }
    }
    if (-not $ok) {
      Write-Host "❌ $app 安裝失敗，請看 $log"
      exit 1
    }
  }
}

# ---------- 2. 範例資料 ----------
$dbPath = Join-Path $Root 'backend\queueless.db'
if ((-not $KeepData) -or (-not (Test-Path -LiteralPath $dbPath))) {
  Write-Host "🌱 重設範例資料…"
  Push-Location (Join-Path $Root 'backend')
  try {
    & $VenvPython seed.py
    if ($LASTEXITCODE -ne 0) {
      Write-Host "❌ 無法寫入範例資料，請看上方訊息"
      exit 1
    }
  } finally {
    Pop-Location
  }
} elseif (Test-OldSchema -VenvPython $VenvPython) {
  Write-Host "❌ 資料庫是舊版格式，請在 backend/ 執行 ``python seed.py`` 重建（或直接重跑 demo.cmd，不要加 --keep-data）"
  exit 1
}

# ---------- 3. 啟動三個服務 ----------
$script:children = @()
$script:stopping = $false
$script:exitCode = 0
$script:stopRequested = $false
$script:job = [IntPtr]::Zero

function Stop-Demo {
  param([int]$Code = 0)
  if ($script:stopping) { return }
  $script:stopping = $true
  $script:exitCode = $Code
  Write-Host ""
  Write-Host "🛑 關閉中…"
  foreach ($p in @($script:children)) {
    if ($null -eq $p) { continue }
    try {
      $p.Refresh()
      if (-not $p.HasExited) {
        & taskkill.exe /T /F /PID $p.Id 2>$null | Out-Null
      }
    } catch {}
  }
}

Register-KillOnCloseJob
try {
  if ('JobUtil' -as [type]) { $script:job = [JobUtil]::CreateKillOnCloseJob() }
} catch {
  $script:job = [IntPtr]::Zero
}

$script:cancelHandler = $null
try {
  $script:cancelHandler = [System.ConsoleCancelEventHandler] {
    param($sender, $e)
    $e.Cancel = $true
    $script:stopRequested = $true
  }
  [Console]::add_CancelKeyPress($script:cancelHandler)
} catch {}

$UvicornHost = 'localhost'
$NpmDevArgs = @('run', 'dev')
if ($Lan) {
  $UvicornHost = '0.0.0.0'
  $NpmDevArgs = @('run', 'dev', '--', '--host')
}

try {
  $backendLog = Join-Path $LogDir 'backend.log'
  $backendDir = Join-Path $Root 'backend'
  $backendProc = Start-LoggedProcess -FilePath $VenvPython -ArgumentList @('-m', 'uvicorn', 'app.main:app', '--host', $UvicornHost, '--port', '8000') -WorkingDirectory $backendDir -LogFile $backendLog
  $script:children += $backendProc
  Add-ProcessToJob -Process $backendProc -JobHandle $script:job

  $studentLog = Join-Path $LogDir 'web-student.log'
  $studentDir = Join-Path $Root 'web-student'
  $studentProc = Start-LoggedProcess -FilePath $NpmCmd -ArgumentList $NpmDevArgs -WorkingDirectory $studentDir -LogFile $studentLog
  $script:children += $studentProc
  Add-ProcessToJob -Process $studentProc -JobHandle $script:job

  $storeLog = Join-Path $LogDir 'web-store.log'
  $storeDir = Join-Path $Root 'web-store'
  $storeProc = Start-LoggedProcess -FilePath $NpmCmd -ArgumentList $NpmDevArgs -WorkingDirectory $storeDir -LogFile $storeLog
  $script:children += $storeProc
  Add-ProcessToJob -Process $storeProc -JobHandle $script:job

  function Wait-ForService {
    param([string]$Name, [string]$Url)
    $i = 0
    while ($i -lt 60) {
      if ($script:stopRequested) { return $false }
      foreach ($p in @($script:children)) {
        if ($null -ne $p) {
          $p.Refresh()
          if ($p.HasExited) {
            Write-Host "❌ $Name 沒有成功啟動，請看 $LogDir 裡的 log"
            return $false
          }
        }
      }
      if (Test-HttpUrl $Url) { return $true }
      Start-Sleep -Milliseconds 500
      $i++
    }
    Write-Host "❌ $Name 沒有成功啟動，請看 $LogDir 裡的 log"
    return $false
  }

  $ready = $true
  if (-not (Wait-ForService -Name '後端' -Url 'http://localhost:8000/health')) { $ready = $false }
  if ($ready -and -not (Wait-ForService -Name '學生端' -Url 'http://localhost:5173')) { $ready = $false }
  if ($ready -and -not (Wait-ForService -Name '店家端' -Url 'http://localhost:5174')) { $ready = $false }

  if (-not $ready) {
    $blog = Join-Path $LogDir 'backend.log'
    if (Test-Path -LiteralPath $blog) {
      $txt = Get-Content -LiteralPath $blog -Raw -ErrorAction SilentlyContinue
      if ($txt -match '資料庫是舊版格式') {
        Write-Host "❌ 資料庫是舊版格式，請在 backend/ 執行 ``python seed.py`` 重建（或直接重跑 demo.cmd，不要加 --keep-data）"
      }
    }
    Stop-Demo -Code 1
  } else {
    $LanIp = ''
    if ($Lan) { $LanIp = Get-LanIPv4 }

    Write-Host ""
    Write-Host "✅ Queueless demo 已啟動"
    Write-Host "   🎓 學生端  http://localhost:5173   （建議用瀏覽器開發者工具切成手機寬度，或直接用手機）"
    Write-Host "   🏪 店家端  http://localhost:5174/?store=6#board   （櫃台點餐 / 訂單看板，投影在另一個視窗 / 平板）"
    Write-Host "   📣 叫號螢幕 http://localhost:5174/?store=6#calling （大隻佬食堂）"
    Write-Host "   ⚙️  API 文件 http://localhost:8000/docs"
    if ($LanIp) {
      Write-Host "   📱 手機（同一個 Wi-Fi）學生端 http://${LanIp}:5173　店家端 http://${LanIp}:5174"
    }
    Write-Host "   📝 log 在 $LogDir\"
    Write-Host "   按 Ctrl+C 或關閉視窗即可關閉全部服務。簡報流程請看 DEMO.md"
    Write-Host ""

    try { Start-Process 'http://localhost:5173' | Out-Null } catch {}

    while (-not $script:stopRequested) {
      $dead = $false
      foreach ($p in @($script:children)) {
        if ($null -ne $p) {
          $p.Refresh()
          if ($p.HasExited) { $dead = $true; break }
        }
      }
      if ($dead) {
        Write-Host "⚠️ 有服務意外結束了，請看 $LogDir\ 的 log"
        $blog = Join-Path $LogDir 'backend.log'
        if (Test-Path -LiteralPath $blog) {
          $txt = Get-Content -LiteralPath $blog -Raw -ErrorAction SilentlyContinue
          if ($txt -match '資料庫是舊版格式') {
            Write-Host "❌ 資料庫是舊版格式，請在 backend/ 執行 ``python seed.py`` 重建（或直接重跑 demo.cmd，不要加 --keep-data）"
          }
        }
        Stop-Demo -Code 1
        break
      }
      Start-Sleep -Seconds 1
    }
    if ($script:stopRequested -and -not $script:stopping) {
      Stop-Demo -Code 0
    }
  }
} finally {
  if (-not $script:stopping) {
    Stop-Demo -Code $script:exitCode
  }
  try {
    if ($script:cancelHandler) {
      [Console]::remove_CancelKeyPress($script:cancelHandler)
    }
  } catch {}
}

exit $script:exitCode
