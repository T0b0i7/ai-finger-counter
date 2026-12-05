$ErrorActionPreference = "Stop"

$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"
$model = Join-Path $projectRoot "models\hand_landmarker.task"
$notice = Join-Path $projectRoot "THIRD_PARTY_NOTICES.txt"
$license = Join-Path $projectRoot "LICENSES\Apache-2.0.txt"
$spec = Join-Path $projectRoot "ai_finger_counter.spec"

foreach ($requiredPath in @($python, $model, $notice, $license, $spec)) {
    if (-not (Test-Path -LiteralPath $requiredPath -PathType Leaf)) {
        throw "Required build file not found: $requiredPath"
    }
}

& $python -c "import PyInstaller" 2>$null
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller is missing. Install build dependencies with: .\.venv\Scripts\python.exe -m pip install -r requirements-build.txt"
}

$distPath = Join-Path $projectRoot "dist"
$workPath = Join-Path $projectRoot "build"
& $python -m PyInstaller --noconfirm --clean --distpath $distPath --workpath $workPath $spec
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed with exit code $LASTEXITCODE."
}

$packagePath = Join-Path $distPath "AI Finger Counter"
$executablePath = Join-Path $packagePath "AI Finger Counter.exe"
$modelPaths = @(
    (Join-Path $packagePath "_internal\models\hand_landmarker.task"),
    (Join-Path $packagePath "models\hand_landmarker.task")
)
$noticePaths = @(
    (Join-Path $packagePath "_internal\THIRD_PARTY_NOTICES.txt"),
    (Join-Path $packagePath "THIRD_PARTY_NOTICES.txt")
)
$licensePaths = @(
    (Join-Path $packagePath "_internal\LICENSES\Apache-2.0.txt"),
    (Join-Path $packagePath "LICENSES\Apache-2.0.txt")
)

if (-not (Test-Path -LiteralPath $executablePath -PathType Leaf)) {
    throw "Built executable not found: $executablePath"
}
foreach ($pathGroup in @($modelPaths, $noticePaths, $licensePaths)) {
    if (-not ($pathGroup | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf })) {
        throw "A required model or license asset is missing from $packagePath."
    }
}

$zipPath = Join-Path $distPath "AI_Finger_Counter_Windows.zip"
Compress-Archive -Path (Join-Path $packagePath "*") -DestinationPath $zipPath -Force
if (-not (Test-Path -LiteralPath $zipPath -PathType Leaf)) {
    throw "Distribution ZIP was not created: $zipPath"
}

Write-Output "Executable: $executablePath"
Write-Output "ZIP: $zipPath"
