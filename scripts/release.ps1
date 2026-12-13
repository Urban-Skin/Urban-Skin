param(
    [Parameter(Mandatory)][ValidateSet('staging','prod')][string]$Environment,
    [string]$Registry,
    [string]$Tag,
    [switch]$Rollback
)
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$releaseRoot = 'storage/releases'
$current = Join-Path $releaseRoot "$Environment.current"
$previous = Join-Path $releaseRoot "$Environment.previous"
New-Item -ItemType Directory -Force -Path $releaseRoot | Out-Null
if ($Rollback) {
    if (!(Test-Path -LiteralPath $previous)) { throw 'No previous verified release is available.' }
    $Registry, $Tag = (Get-Content -LiteralPath $previous) -split ' ', 2
}
if (!$Registry -or $Tag -notmatch '^[0-9a-f]{7,64}$') {
    throw 'Provide a registry and the immutable Git commit tag.'
}
$env:URBAN_SKIN_API_IMAGE = "$Registry/api:$Tag"
$env:URBAN_SKIN_WEB_IMAGE = "$Registry/web:$Tag"
$env:URBAN_SKIN_API_PORT = if ($Environment -eq 'prod') { '8000' } else { '8180' }
$env:URBAN_SKIN_WEB_PORT = if ($Environment -eq 'prod') { '5173' } else { '5180' }
$env:URBAN_SKIN_STORAGE = "./storage/$Environment"
$env:CORROSION_MODEL_PATH = 'models/corrosion_tiny_unet_weighted.onnx'
$env:VITE_DEV_MODE = 'false'
$project = "urban-skin-$Environment"
try {
    docker compose -p $project pull
    if ($LASTEXITCODE) { throw 'Image pull failed.' }
    docker compose -p $project up -d --no-build
    if ($LASTEXITCODE) { throw 'Compose deployment failed.' }
    $base = "http://127.0.0.1:$env:URBAN_SKIN_API_PORT"
    $ready = $false
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        try {
            $metadata = Invoke-RestMethod "$base/model/metadata?dataset=corrosion" -TimeoutSec 3
            $ready = $metadata.model_loaded -and $metadata.runtime -eq 'ONNX Runtime'
            if ($ready) { break }
        } catch { }
        Start-Sleep -Seconds 2
    }
    if (!$ready) { throw 'Corrosion ONNX readiness check failed.' }
    $response = curl.exe --fail --silent --show-error --max-time 30 -F `
        'image=@frontend/public/samples/steel-1-original.jpg;type=image/jpeg' `
        "$base/predict?dataset=corrosion"
    if ($LASTEXITCODE -or ($response | ConvertFrom-Json).dataset -ne 'corrosion') {
        throw 'Corrosion prediction smoke test failed.'
    }
} catch {
    if ((Test-Path -LiteralPath $current) -and !$Rollback) {
        $oldRegistry, $oldTag = (Get-Content -LiteralPath $current) -split ' ', 2
        $env:URBAN_SKIN_API_IMAGE = "$oldRegistry/api:$oldTag"
        $env:URBAN_SKIN_WEB_IMAGE = "$oldRegistry/web:$oldTag"
        docker compose -p $project up -d --no-build
    }
    throw
}
if ((Test-Path -LiteralPath $current) -and (Get-Content -LiteralPath $current) -ne "$Registry $Tag") {
    Copy-Item -LiteralPath $current -Destination $previous -Force
}
Set-Content -LiteralPath $current -Value "$Registry $Tag"
