param(
 [string]$Python = 'D:\Program Files\Anaconda\envs\commerce-analyst-agent\python.exe'
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
if (-not (Test-Path -LiteralPath $Python)) { throw '请传入独立Conda环境的Python路径：-Python ...' }
foreach ($port in @(8011,8511)) {
 if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
   throw "端口 $port 已被占用，请检查已有服务。"
 }
}
$artifactDir = Join-Path $projectRoot 'artifacts'
New-Item -ItemType Directory -Path $artifactDir -Force | Out-Null
$env:PYTHONUTF8 = '1'
$env:LANGGRAPH_STRICT_MSGPACK = 'true'
$api = Start-Process -FilePath $Python -ArgumentList @('-m','uvicorn','commerce_agent.api:app','--host','127.0.0.1','--port','8011') -WorkingDirectory $projectRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $artifactDir 'api.log') -RedirectStandardError (Join-Path $artifactDir 'api-error.log') -PassThru
$ready = $false
for ($attempt=0; $attempt -lt 20; $attempt++) {
 try { $null = Invoke-RestMethod 'http://127.0.0.1:8011/health' -TimeoutSec 2; $ready=$true; break } catch { Start-Sleep -Milliseconds 500 }
}
if (-not $ready) {
 if (-not $api.HasExited) { Stop-Process -Id $api.Id }
 throw 'API未启动成功，请查看artifacts/api-error.log'
}
$ui = Start-Process -FilePath $Python -ArgumentList @('-m','streamlit','run','src/commerce_agent/ui.py','--server.address','127.0.0.1','--server.port','8511','--server.headless','true','--browser.gatherUsageStats','false') -WorkingDirectory $projectRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $artifactDir 'ui.log') -RedirectStandardError (Join-Path $artifactDir 'ui-error.log') -PassThru
@{api=$api.Id;ui=$ui.Id;created=(Get-Date).ToString('o')} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $artifactDir 'processes.json') -Encoding utf8
Write-Output '分析页面：http://127.0.0.1:8511'
Write-Output 'API文档：http://127.0.0.1:8011/docs'
