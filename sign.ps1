param(
    [Parameter(Mandatory = $true)][string]$PfxPath,
    [Parameter(Mandatory = $true)][string]$PfxPassword,
    [string]$ExePath = "dist\CellHub\CellHub.exe",
    [string]$TimestampServer = "http://timestamp.digicert.com"
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $ExePath)) {
    Write-Host "Executable not found: $ExePath. Build it first with build.bat." -ForegroundColor Red
    exit 1
}
if (-not (Test-Path $PfxPath)) {
    Write-Host "Certificate not found: $PfxPath" -ForegroundColor Red
    exit 1
}

$secure = ConvertTo-SecureString $PfxPassword -AsPlainText -Force
$cert = Import-PfxCertificate -FilePath $PfxPath -CertStoreLocation Cert:\CurrentUser\My -Password $secure

Write-Host "Signing $ExePath with $($cert.Subject) ..."
$signature = Set-AuthenticodeSignature -FilePath $ExePath -Certificate $cert -TimestampServer $TimestampServer
Write-Host "Status: $($signature.Status)"

$check = Get-AuthenticodeSignature $ExePath
Write-Host "Verification: $($check.Status) - $($check.StatusMessage)"

if ($check.Status -eq "Valid") {
    Write-Host "Signature is valid. SmartScreen reputation builds over time with a CA-issued certificate." -ForegroundColor Green
} else {
    Write-Host "The certificate is not trusted by Windows. A CA-issued code signing certificate is required." -ForegroundColor Yellow
}
