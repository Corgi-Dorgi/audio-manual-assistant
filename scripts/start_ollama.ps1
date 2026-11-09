# Ollama 서버를 트레이 앱 없이 직접 띄운다.
# 이 PC의 Ollama 앱(0.40.11)은 "Unable to init instance"로 시작에 실패하지만,
# `ollama serve`는 정상 동작한다 (2026-11-09 확인: RTX 3060, qwen2.5:14b 100% GPU, 약 35 tok/s).
# 사용: powershell -ExecutionPolicy Bypass -File Project3\scripts\start_ollama.ps1

$exe = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"
$url = "http://127.0.0.1:11434/api/version"

function Test-Ollama {
    try { return (Invoke-RestMethod $url -TimeoutSec 2).version } catch { return $null }
}

$v = Test-Ollama
if ($v) { Write-Output "이미 실행 중 (version $v)"; exit 0 }

$log = Join-Path $env:LOCALAPPDATA "Ollama\serve-manual.log"
Start-Process -FilePath $exe -ArgumentList "serve" -WindowStyle Hidden -RedirectStandardError $log | Out-Null

for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 1
    $v = Test-Ollama
    if ($v) { Write-Output "시작됨 (version $v). 로그: $log"; exit 0 }
}
Write-Error "30초 안에 응답 없음. 로그 확인: $log"
exit 1
