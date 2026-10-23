# Run ONLY via Alibaba Cloud Assistant on ECS 116.62.83.85.
# No private keys/passwords. Changes only the existing managed public key's from= restriction.
param([switch]$Apply = $true)
$ErrorActionPreference = 'Stop'
$expectedHostFingerprint = 'SHA256:EyDEb0EjK1S0ADFFTi6IlnvAAPAZC/JmenrPSJY9bqw'
$publicKey = 'AAAAC3NzaC1lZDI1NTE5AAAAIIecemZ7DvirnCSJL7QUa18Nw8qHr2NFRJZDfLY/N2dX'
$oldSource = '38.207.136.152/32'
# Confirmed by server OpenSSH logs: correct key, rejected source 117.136.0.100.
$newSource = '117.136.0.100/32'
$target = 'C:\ProgramData\ssh\administrators_authorized_keys'
$hostKey = 'C:\ProgramData\ssh\ssh_host_ed25519_key.pub'
$fingerprint = (& ssh-keygen.exe -lf $hostKey 2>&1 | Out-String)
if ($LASTEXITCODE -ne 0 -or -not $fingerprint.Contains($expectedHostFingerprint)) {
    throw 'Host fingerprint mismatch. No changes made.'
}
$original = [IO.File]::ReadAllText($target)
$lines = [regex]::Split($original, '\r?\n')
$matchesForKey = @($lines | Where-Object { $_ -match ('(?:^|\s)ssh-ed25519\s+' + [regex]::Escape($publicKey) + '(?:\s|$)') })
if ($matchesForKey.Count -ne 1) { throw 'Expected exactly one existing managed key. No changes made.' }
$line = $matchesForKey[0]
$from = [regex]::Match($line, '(?:^|\s)from="([^"]+)"')
if (-not $from.Success) { throw 'Existing source restriction missing. No changes made.' }
Write-Output ('CURRENT_MANAGED_SOURCE=' + $from.Groups[1].Value)
Write-Output ('TARGET_MANAGED_SOURCE=' + $newSource)
Get-Service sshd | Select-Object Name,Status
try {
    Get-WinEvent -FilterHashtable @{LogName='OpenSSH/Operational'; StartTime=(Get-Date).AddHours(-2)} -MaxEvents 100 |
        Where-Object { $_.Message -match '38\.207\.136\.152|not permitted|correct key' } |
        Select-Object -First 8 TimeCreated,Id,Message
} catch { Write-Output 'SSH_EVENT_LOG_UNAVAILABLE' }
if ($from.Groups[1].Value -eq $newSource) { Write-Output 'SOURCE_ALREADY_CURRENT'; exit 0 }
if ($from.Groups[1].Value -ne $oldSource) { throw 'Source differs from expected old configuration; review instead of overwriting.' }
if (-not $Apply) { Write-Output 'READ_ONLY_COMPLETE: run again with -Apply after reviewing this output.'; exit 0 }
foreach ($option in @('no-agent-forwarding','no-port-forwarding','no-X11-forwarding','no-pty')) {
    if (-not $line.Contains($option)) { throw 'Expected key restriction missing. No changes made.' }
}
$newLine = $line.Replace('from="' + $oldSource + '"', 'from="' + $newSource + '"')
$updated = $original.Replace($line, $newLine)
if ($updated -eq $original) { throw 'No exact replacement found.' }
$suffix = (Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + [guid]::NewGuid().ToString('N')
$pending = $target + '.' + $suffix + '.pending'
$backup = $target + '.' + $suffix + '.bak'
$acl = Get-Acl -LiteralPath $target
try {
    # Preserve all other lines and the current file ACL. No service restart required.
    [IO.File]::WriteAllText($pending, $updated, [Text.UTF8Encoding]::new($false))
    Set-Acl -LiteralPath $pending -AclObject $acl
    if ([IO.File]::ReadAllText($target) -cne $original) { throw 'Authorized keys changed concurrently; aborting.' }
    [IO.File]::Replace($pending, $target, $backup, $false)
    Set-Acl -LiteralPath $backup -AclObject $acl
    if ([IO.File]::ReadAllText($target) -cne $updated) { throw 'Post-write verification failed; inspect backup before proceeding.' }
    Write-Output ('BACKUP=' + $backup)
    Write-Output ('SSH_SOURCE_UPDATED=' + $newSource)
    Write-Output 'UNCHANGED: other keys, SSH service, firewall, Stable Cloud tasks/config/data.'
} finally {
    if (Test-Path -LiteralPath $pending) { Remove-Item -LiteralPath $pending }
}
