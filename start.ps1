# Start CV Review on Windows.   .\start.ps1        -> CPU
#                               .\start.ps1 -Gpu   -> NVIDIA GPU
param([switch]$Gpu)
Set-Location $PSScriptRoot
$files = @("-f", "docker-compose.yml")
if ($Gpu) {
    $files += @("-f", "docker-compose.gpu.yml")
    Write-Host "Starting with GPU..."
} else {
    Write-Host "Starting on CPU (use -Gpu for the GPU)..."
}
docker compose @files up -d --build
if ($LASTEXITCODE -eq 0) {
    Write-Host "Open http://localhost:8501   (first start downloads the models, see: docker compose logs -f models)"
}
