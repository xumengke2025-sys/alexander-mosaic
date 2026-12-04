$ErrorActionPreference='Stop'
$project=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
if ([IO.Path]::GetPathRoot($project) -ne 'D:\') {throw '成片与缓存必须位于 D 盘'}
Set-Location -LiteralPath $project
$rt=Join-Path $project '_render-temp'
$env:TEMP=$env:TMP=$env:TMPDIR=Join-Path $rt 'tmp'
$run=Join-Path $PSScriptRoot '运行.ps1'
$mutex=[Threading.Mutex]::new($false,'Local\AlexanderMosaicFinalRender')
$owned=$false
try {
    try {$owned=$mutex.WaitOne(0)} catch [Threading.AbandonedMutexException] {$owned=$true}
    if (!$owned) {throw '本工程已有全片渲染进程'}
    & $run -Step masterRender -Option proof
    if ($LASTEXITCODE -ne 0) {throw '转场抽帧失败'}
    & $run -Step tempoReview
    if ($LASTEXITCODE -ne 0) {throw '带原唱的节奏审片失败'}
    for ($attempt=1;$attempt -le 3;$attempt++) {
        if ((Get-PSDrive D).Free -lt 2GB) {throw 'D 盘空间不足'}
        & $run -Step masterRender -Option full
        if ($LASTEXITCODE -eq 0) {break}
        Copy-Item -LiteralPath (Join-Path $rt 'logs/masterRender.log') -Destination (Join-Path $rt "logs/masterRender-failure-$attempt.log")
        if ($attempt -eq 3) {throw '三次渲染尝试均失败，请检查日志'}
        Start-Sleep -Seconds 10
    }
    & $run -Step masterEncode
    if ($LASTEXITCODE -ne 0) {throw '成片封装或解码核验失败'}
} finally {
    if ($owned) {$mutex.ReleaseMutex()}
    $mutex.Dispose()
}
