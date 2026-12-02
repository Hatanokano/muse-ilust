# ============================================================
# local_anima_kit セットアップスクリプト
# ComfyUI Windows Portable (NVIDIA版) + Anima モデル一式を
# このスクリプトと同じフォルダに自動でそろえます。
#
# 使い方:
# PowerShell でこのフォルダを開き、次を実行してください。
# powershell -ExecutionPolicy Bypass -File.\setup.ps1
# (実行ポリシーで弾かれる場合の対処は README.md を参照)
#
# 必要なもの:
# - NVIDIA GPU (VRAM 6GB 以上推奨)
# - 7-Zip (ComfyUI の.7z 展開に必要。未導入の場合は途中で案内が出ます)
# - インターネット接続 (初回のダウンロード時のみ。以後はオフラインで動きます)
#
# このスクリプトは何度実行しても大丈夫です(取得済みの物はスキップします)。
# ============================================================

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue' # Invoke-WebRequest の進捗バーを消して高速化
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12} catch {}

$KitDir = $PSScriptRoot
$DlDir = Join-Path $KitDir 'downloads'
$PortDir = Join-Path $KitDir 'ComfyUI_windows_portable'
$ComfyDir = Join-Path $PortDir 'ComfyUI'

New-Item -ItemType Directory -Force -Path $DlDir | Out-Null

function Write-Step($msg) { Write-Host "`n=== $msg ===" -ForegroundColor Cyan}

# ------------------------------------------------------------
# 1) GPU チェック (nvidia-smi)
# ------------------------------------------------------------
Write-Step 'GPU チェック'
$smi = Get-Command 'nvidia-smi' -ErrorAction SilentlyContinue
if ($smi) {
$gpuName = (& nvidia-smi --query-gpu=name --format=csv,noheader | Select-Object -First 1).Trim()
$gpuMem = (& nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits | Select-Object -First 1).Trim()
Write-Host "GPU: $gpuName"
Write-Host "VRAM: $gpuMem MiB"
if ($gpuMem -match '^\d+$') {
$memMiB = [int]$gpuMem
if ($memMiB -lt 6144) {
Write-Warning 'VRAM が 6GB 未満です。Anima は解像度を下げれば動く場合もありますが、快適さは保証できません。'
} elseif ($memMiB -lt 8192) {
# 6GB クラス (RTX 3050 Laptop 等) は下限ラインだが Anima は動作可能
Write-Host 'VRAM 6GB は Anima の下限ラインですが、動作可能です。解像度は 896x1152 以下を推奨します (1枚あたり数分かかります)。' -ForegroundColor Green
}
}
} else {
Write-Warning 'nvidia-smi が見つかりませんでした。NVIDIA ドライバが入っていないか、NVIDIA GPU のない PC の可能性があります。このまま続けますが、生成時に CUDA エラーになることがあります。'
}

# ------------------------------------------------------------
# 2) ComfyUI Windows Portable (NVIDIA版) の取得
# 公式 GitHub Releases の最新版を API で引いて名前が完全一致する
# アセットだけを落とします。
# ※ リポジトリは comfyanonymous/ComfyUI から Comfy-Org/ComfyUI に
# 移転していますが、API はリダイレクトでそのまま使えます。
# ------------------------------------------------------------
Write-Step 'ComfyUI Windows Portable の取得'
$batPath = Join-Path $PortDir 'run_nvidia_gpu.bat'
if (Test-Path $batPath) {
Write-Host 'ComfyUI は取得済みです。スキップします。'
} else {
$apiUrl = 'https://api.github.com/repos/comfyanonymous/ComfyUI/releases/latest'
Write-Host "最新リリースを確認中: $apiUrl"
$release = Invoke-RestMethod -Uri $apiUrl -Headers @{ 'User-Agent' = 'local-anima-kit'}
$asset = $release.assets | Where-Object { $_.name -eq 'ComfyUI_windows_portable_nvidia.7z'} | Select-Object -First 1
if (-not $asset) { throw 'リリースに ComfyUI_windows_portable_nvidia.7z が見つかりませんでした。'}
Write-Host "バージョン: $($release.tag_name)"
$archive = Join-Path $DlDir $asset.name
if ((Test-Path $archive) -and (Get-Item $archive).Length -eq $asset.size) {
Write-Host 'アーカイブはダウンロード済みです。'
} else {
Write-Host "ダウンロード中 (約 $([math]::Round($asset.size/1GB,2)) GB): $($asset.browser_download_url)"
Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $archive
if ((Get-Item $archive).Length -ne $asset.size) { throw 'アーカイブのサイズが一致しませんでした。ダウンロードをやり直してください。'}
}

# ---.7z の展開 ---
# Windows 標準の tar (bsdtar) は環境によって.7z を扱えないため、
# ここでは 7-Zip を使います。無い場合は無理に進めず案内を出して止まります。
$sevenZip = $null
$cmd = Get-Command '7z.exe' -ErrorAction SilentlyContinue
if ($cmd) { $sevenZip = $cmd.Source}
if (-not $sevenZip) {
foreach ($cand in @("$env:ProgramFiles\7-Zip\7z.exe", "${env:ProgramFiles(x86)}\7-Zip\7z.exe")) {
if (Test-Path $cand) { $sevenZip = $cand; break}
}
}
if ($sevenZip) {
Write-Host "7-Zip で展開中: $sevenZip"
& $sevenZip x $archive "-o$KitDir" -y | Out-Null
if (-not (Test-Path $batPath)) { throw '展開したはずの場所に run_nvidia_gpu.bat がありません。展開に失敗した可能性があります。'}
Write-Host 'ComfyUI の展開が終わりました。'
} else {
Write-Host ''
Write-Host '' -ForegroundColor Yellow
Write-Host 'ComfyUI のアーカイブ (.7z) はダウンロード済みです:'
Write-Host " $archive"
Write-Host '次のどちらかを行ってから、このスクリプトをもう一度実行してください。'
Write-Host ' 1) 7-Zip を公式サイト https://www.7-zip.org/ からインストールする'
Write-Host " 2) 上記の.7z を右クリック等で手動展開し、出てきた ComfyUI_windows_portable フォルダを"
Write-Host " このスクリプトと同じ場所 ($KitDir) に置く"
return
}
}

# ------------------------------------------------------------
# 3) Anima モデル 3 ファイルの取得とサイズ検証
# 出典: Hugging Face / circlestone-labs/Anima (split_files/)
# ------------------------------------------------------------
Write-Step 'Anima モデルの取得'
$hfBase = 'https://huggingface.co/circlestone-labs/Anima/resolve/main/split_files'
$models = @(
@{ Name = 'anima-base-v1.0.safetensors'; Url = "$hfBase/diffusion_models/anima-base-v1.0.safetensors"; Dest = 'models\diffusion_models\anima-base-v1.0.safetensors'; Size = 4182218328L},
@{ Name = 'qwen_3_06b_base.safetensors'; Url = "$hfBase/text_encoders/qwen_3_06b_base.safetensors"; Dest = 'models\text_encoders\qwen_3_06b_base.safetensors'; Size = 1192135096L},
@{ Name = 'qwen_image_vae.safetensors'; Url = "$hfBase/vae/qwen_image_vae.safetensors"; Dest = 'models\vae\qwen_image_vae.safetensors'; Size = 253806246L}
)
foreach ($m in $models) {
$destPath = Join-Path $ComfyDir $m.Dest
New-Item -ItemType Directory -Force -Path (Split-Path $destPath) | Out-Null
if ((Test-Path $destPath) -and (Get-Item $destPath).Length -eq $m.Size) {
Write-Host "$($m.Name): 取得済み (サイズOK)"
continue
}
Write-Host "$($m.Name): ダウンロード中 (約 $([math]::Round($m.Size/1GB,2)) GB)..."
Invoke-WebRequest -Uri $m.Url -OutFile $destPath
$actual = (Get-Item $destPath).Length
if ($actual -ne $m.Size) {
Write-Warning "$($m.Name) のサイズが一致しません (期待: $($m.Size) / 実際: $actual)。回線不良の可能性があるため、ファイルを消してもう一度実行してください。"
} else {
Write-Host "$($m.Name): OK"
}
}

# ------------------------------------------------------------
# 完了
# ------------------------------------------------------------
Write-Step 'セットアップ完了'
Write-Host '起動方法:'
Write-Host " 1) $batPath をダブルクリック"
Write-Host ' 2) ブラウザで http://127.0.0.1:8188 を開く'
Write-Host " 3) このフォルダの workflow_anima.json を画面にドラッグ＆ドロップして読み込む"
Write-Host ' 4) Queue ボタンで生成開始'
Write-Host ''
Write-Host 'セットアップ後は完全ローカル・オフラインで動きます。'
