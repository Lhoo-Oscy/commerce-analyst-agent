$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$recordPath = Join-Path $projectRoot 'artifacts\processes.json'
if (-not (Test-Path -LiteralPath $recordPath)) { Write-Output '没有本项目启动记录'; return }
$record = Get-Content -LiteralPath $recordPath -Raw | ConvertFrom-Json
foreach ($kind in @('api','ui')) {
 $processId = [int]$record.$kind
 $processInfo = Get-CimInstance Win32_Process -Filter "ProcessId=$processId" -ErrorAction SilentlyContinue
 if ($processInfo -and $processInfo.CommandLine -match 'commerce_agent[./\\]') {
   Stop-Process -Id $processId
   Write-Output "已停止 $kind ($processId)"
 } elseif ($processInfo) {
   Write-Warning "PID $processId 不匹配本项目命令，未停止"
 }
}
