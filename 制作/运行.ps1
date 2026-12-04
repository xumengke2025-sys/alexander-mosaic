param([Parameter(Mandatory=$true)][string]$Step,[string]$Option='')
$ErrorActionPreference='Stop'
$project=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
if ([IO.Path]::GetPathRoot($project) -ne 'D:\') {throw '项目必须位于 D 盘'}
$rt=Join-Path $project '_render-temp'
foreach ($dir in 'tmp','logs','cache','preview','frames') {New-Item -ItemType Directory -Force (Join-Path $rt $dir) | Out-Null}
if ((Get-PSDrive D).Free -lt 2GB) {throw 'D 盘空间不足'}
$env:TEMP=$env:TMP=$env:TMPDIR=Join-Path $rt 'tmp'
$env:CUDA_CACHE_PATH=$env:OPTIX_CACHE_PATH=$env:XDG_CACHE_HOME=$env:BLENDER_USER_RESOURCES=Join-Path $rt 'cache'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONUTF8='1'
if (!$env:MOSAIC_BLENDER_DIR) {throw '请设置 MOSAIC_BLENDER_DIR'}
$install=$env:MOSAIC_BLENDER_DIR
$blend=Join-Path $project '壁画铁影·亚历山大身后事.blend'
$py=Join-Path $install '4.5\python\bin\python.exe'
$bl=Join-Path $install 'blender.exe'
$env:MOSAIC_MODE=$Option
Set-Location $project
$steps=@{assets='01_解包.py';media='02_石面与拟音.py';build='03_主工程.py';audit='04_定稿体检.py';review='05_render_and_encode.py';film='05_render_and_encode.py';processionAssets='送葬素材.py';processionBuild='送葬到列阵.py';processionAudit='送葬体检.py';processionReview='送葬审片.py';processionEncode='送葬出片.py';lookBase='03_主工程.py';lookBuild='送葬到列阵.py';lookFrames='LookDev定调.py';score='前奏配乐.py';masterBuild='成片转场.py';masterRender='全片渲染.py';tempoReview='节奏审片.py';tempoAudit='声画步速核对.py';masterEncode='成片封装.py';masterAudit='送葬体检.py'}
if (!$steps.ContainsKey($Step)) {throw '未知工序'}
$script=Join-Path $PSScriptRoot $steps[$Step]
$env:MOSAIC_STEP=$Step
if ($Step -eq 'lookBuild') { $blend=Join-Path $rt 'LookDev_阶段1底座.blend' }
if ($Step -in 'masterRender','masterAudit','tempoReview','tempoAudit') { $blend=Join-Path $project '壁画铁影·十秒序曲与终章.blend' }
if ($Step -in 'lookFrames','masterBuild') { $blend=Join-Path $project '壁画铁影·LookDev阶段1.blend' }
if ($Step -in 'processionReview','processionAudit') {
    $blend=Join-Path $project '壁画铁影·送葬到列阵（审片工程）.blend'
    & $bl -b $blend --python-exit-code 1 -P $script -- $Option *> (Join-Path $rt "logs/$Step-$Option.log")
    $code=$LASTEXITCODE
    Get-Content -LiteralPath (Join-Path $rt "logs/$Step-$Option.log") -Tail 4
    exit $code
}
$log=Join-Path $rt "logs/$Step.log"
if ($Step -eq 'masterRender' -and $Option -in 'snow','snowclip','proof','stage','portrait','shadow') {
    $log=Join-Path $rt "logs/$Step-$Option.log"
}
if ($Step -in 'assets','media','processionAssets','processionEncode','score','masterEncode') { & $py -u $script $Option *> $log }
elseif ($Step -in 'build','lookBase') { & $bl -b -noaudio --factory-startup --python-exit-code 1 -P $script *> $log }
else { & $bl -b $blend --python-exit-code 1 -P $script *> $log }
$code=$LASTEXITCODE
Get-Content -LiteralPath $log -Tail 12
exit $code
