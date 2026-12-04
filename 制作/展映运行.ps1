param([ValidateSet('build','audit','proof','full','clip','encode','preview')][string]$Step='build')
$ErrorActionPreference='Stop'
$root=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
if ([IO.Path]::GetPathRoot($root) -ne 'D:\') {throw '输出须位于项目 D 盘'}
$rt=Join-Path $root '_render-temp'
if ((Get-PSDrive D).Free -lt 2GB) {throw 'D 盘可用空间不足'}
foreach ($dir in 'tmp','logs','cache','preview','frames') {New-Item -ItemType Directory -Force (Join-Path $rt $dir) | Out-Null}
$env:TEMP=$env:TMP=$env:TMPDIR=Join-Path $rt 'tmp'
$env:XDG_CACHE_HOME=$env:CUDA_CACHE_PATH=$env:OPTIX_CACHE_PATH=$env:BLENDER_USER_RESOURCES=Join-Path $rt 'cache'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONUTF8='1'
if (!$env:MOSAIC_BLENDER_DIR) {throw '请设置 MOSAIC_BLENDER_DIR'}
$blenderDir=$env:MOSAIC_BLENDER_DIR
$bl=Join-Path $blenderDir 'blender.exe'
$py=Join-Path $blenderDir '4.5/python/bin/python.exe'
Set-Location -LiteralPath $root
$infile=Join-Path $root '壁画铁影·好了歌（展映版）.blend'
$env:MOSAIC_MODE=$Step
$env:MOSAIC_STEP=@{build='exhibitBuild';audit='exhibitAudit';proof='exhibitPreview';full='exhibitFull';clip='exhibitEncode';encode='exhibitEncode';preview='exhibitPreview'}[$Step]
$script=Join-Path $PSScriptRoot (@{build='展映重构.py';audit='展映验收.py';proof='展映出片.py';full='展映出片.py';clip='展映封装.py';encode='展映封装.py';preview='展映出片.py'}[$Step])
$log=Join-Path $rt "logs/展映-$Step.log"
if ($Step -eq 'build') { $infile=Join-Path $root '壁画铁影·十秒序曲与终章.blend' }
if ($Step -in 'clip','encode') { & $py -u $script *> $log }
else { & $bl -b $infile --python-exit-code 1 -P $script *> $log }
$code=$LASTEXITCODE
Get-Content -Encoding utf8 -LiteralPath $log -Tail 12
exit $code
