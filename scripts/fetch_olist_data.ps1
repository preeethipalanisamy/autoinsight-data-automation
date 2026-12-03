$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Raw = Join-Path $Root "data/raw"
New-Item -ItemType Directory -Force -Path $Raw | Out-Null
if (-not (Get-Command kaggle -ErrorAction SilentlyContinue)) {
    throw "Kaggle CLI is required. Install it with: python -m pip install kaggle"
}
kaggle datasets download -d olistbr/brazilian-ecommerce -p $Raw --unzip
Write-Host "Downloaded Olist files to $Raw"
Write-Host "Next: python scripts/profile_olist_dataset.py"
