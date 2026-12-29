param(
    [Parameter(Mandatory = $true)]
    [string]$ExePath,
    [string]$CertificateSubject = "CN=拾整 FileTidy 项目, O=拾整 FileTidy, C=CN"
)

$ErrorActionPreference = "Stop"
$exe = (Resolve-Path -LiteralPath $ExePath).Path
$exeDir = Split-Path -Parent $exe
$cerPath = Join-Path $exeDir "拾整FileTidy.cer"
$infoPath = Join-Path $exeDir "签名信息.txt"

$cert = Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert |
    Where-Object { $_.Subject -eq $CertificateSubject -and $_.HasPrivateKey } |
    Sort-Object NotAfter -Descending |
    Select-Object -First 1

if ($null -eq $cert) {
    $cert = New-SelfSignedCertificate `
        -Type CodeSigningCert `
        -Subject $CertificateSubject `
        -CertStoreLocation Cert:\CurrentUser\My `
        -KeyAlgorithm RSA `
        -KeyLength 3072 `
        -HashAlgorithm SHA256 `
        -KeyUsage DigitalSignature `
        -TextExtension @("2.5.29.37={text}1.3.6.1.5.5.7.3.3") `
        -NotAfter (Get-Date).AddYears(3)
}

Export-Certificate -Cert $cert -FilePath $cerPath -Force | Out-Null
$signature = Set-AuthenticodeSignature -FilePath $exe -Certificate $cert -HashAlgorithm SHA256
if ($null -eq $signature.SignerCertificate) {
    throw "签名失败：未生成签名者证书"
}

$verify = Get-AuthenticodeSignature -FilePath $exe
$hash = (Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash
$info = @"
拾整 FileTidy 代码签名信息
========================================
签名状态：已签名（本机自签名证书）
Windows 验证状态：$($verify.Status)
签名者：$($cert.Subject)
证书指纹：$($cert.Thumbprint)
证书有效期至：$($cert.NotAfter.ToString("yyyy-MM-dd HH:mm:ss"))
EXE 文件：$([System.IO.Path]::GetFileName($exe))
EXE SHA256：$hash
公钥证书：拾整FileTidy.cer

重要说明：
1. 该证书由本机生成，未经公共证书颁发机构（CA）认证。
2. Windows 默认不会信任该发布者，SmartScreen 仍可能显示安全提示。
3. 如您核对了 SHA256 和文件来源后愿意信任发布者，可以双击公钥证书，
   选择“安装证书 → 当前用户 → 受信任的根证书颁发机构”；也可再放入
   “受信任的发布者”。安装自签名根证书会使该证书签发的文件被本机信任，
   请只在确认来源和哈希后操作。
4. 本签名用于证明文件完整性和签名者名称，不等同于第三方 CA 背书。
"@
[System.IO.File]::WriteAllText($infoPath, $info, (New-Object System.Text.UTF8Encoding($true)))

Write-Output "SIGN_SUBJECT=$($cert.Subject)"
Write-Output "SIGN_THUMBPRINT=$($cert.Thumbprint)"
Write-Output "SIGN_STATUS=$($verify.Status)"
Write-Output "SIGN_CER=$cerPath"
Write-Output "SIGN_INFO=$infoPath"