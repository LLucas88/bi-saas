# Run in Alibaba Cloud Assistant on 116.62.83.85. READ ONLY.
# Explicit JSON output avoids PowerShell hiding fields when mixed objects are printed.
$ErrorActionPreference = 'Stop'
function Emit-Section([string]$Name, [scriptblock]$Read) {
    Write-Output ('--- ' + $Name + ' ---')
    try { $value = & $Read; ConvertTo-Json -InputObject @($value) -Depth 5 -Compress }
    catch { Write-Output ('READ_FAILED: ' + $_.Exception.Message) }
}
Emit-Section 'SERVER_IDENTITY' {
    hostname
    Get-Date -Format o
    & ssh-keygen.exe -lf C:\ProgramData\ssh\ssh_host_ed25519_key.pub
}
Emit-Section 'SSH_RECENT_EVENTS' {
    Get-WinEvent -FilterHashtable @{LogName='OpenSSH/Operational'; StartTime=(Get-Date).AddHours(-3)} -MaxEvents 80 |
        Select-Object -First 30 TimeCreated,Id,Message
}
Emit-Section 'SSH_ADMIN_EVENTS' {
    Get-WinEvent -LogName 'OpenSSH/Admin' -MaxEvents 10 | Select-Object TimeCreated,Id,Message
}
Emit-Section 'MANAGED_KEY_AND_ACL' {
    $file = 'C:\ProgramData\ssh\administrators_authorized_keys'
    $key = 'AAAAC3NzaC1lZDI1NTE5AAAAIIecemZ7DvirnCSJL7QUa18Nw8qHr2NFRJZDfLY/N2dX'
    $lines = @([IO.File]::ReadAllLines($file) | Where-Object { $_.Contains($key) })
    [pscustomobject]@{MatchingLines=$lines.Count; ManagedLines=$lines; Owner=(Get-Acl -LiteralPath $file).Owner; Sddl=(Get-Acl -LiteralPath $file).Sddl}
}
Emit-Section 'SSH_SERVICE' {
    Get-CimInstance Win32_Service -Filter "Name='sshd'" | Select-Object Name,State,StartName,PathName
}
Emit-Section 'SSH_AUTH_CONFIG' {
    [IO.File]::ReadAllLines('C:\ProgramData\ssh\sshd_config') | Where-Object {
        $_ -match '^\s*(Match|AuthorizedKeysFile|PubkeyAuthentication|AuthenticationMethods|AllowUsers|DenyUsers|AllowGroups|DenyGroups|StrictModes|LogLevel|SyslogFacility)\s'
    }
}
Emit-Section 'SSH_FILE_LOG' {
    $log = 'C:\ProgramData\ssh\logs\sshd.log'
    if (Test-Path -LiteralPath $log) {
        Get-Content -LiteralPath $log -Tail 100 | Where-Object { $_ -match 'publickey|not permitted|Authentication refused|bad ownership|Failed|Accepted|Connection from' } | Select-Object -Last 20
    } else { 'NO_FILE_LOG' }
}
Emit-Section 'HOST_OS_MEMORY' {
    Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,LastBootUpTime,TotalVisibleMemorySize,FreePhysicalMemory
    Get-CimInstance Win32_ComputerSystem | Select-Object NumberOfLogicalProcessors,TotalPhysicalMemory,HypervisorPresent
}
Emit-Section 'DISKS' {
    Get-Volume | Where-Object DriveLetter | Select-Object DriveLetter,FileSystem,Size,SizeRemaining
}
Emit-Section 'STABLE_CLOUD_TASKS' {
    Get-ScheduledTask -TaskName 'Stable-Cloud-*' | Select-Object TaskName,State
}
Emit-Section 'LISTENERS' {
    Get-NetTCPConnection -State Listen | Select-Object LocalAddress,LocalPort,OwningProcess | Sort-Object LocalPort -Unique
}
Emit-Section 'RUNTIMES_AND_SERVICES' {
    Get-Command docker,wsl,python,py,node -ErrorAction SilentlyContinue | Select-Object Name,Source,Version
    Get-Service | Where-Object Name -match 'docker|container|postgres|redis|caddy|sshd' | Select-Object Name,Status,StartType
}
Emit-Section 'WINDOWS_FEATURES' {
    Get-WindowsFeature -Name Containers,Hyper-V,Microsoft-Windows-Subsystem-Linux | Select-Object Name,InstallState
}
Emit-Section 'STABLE_LAYOUT' {
    Get-ChildItem C:\stable-cloud -Force | Select-Object Name,Mode
    Get-ChildItem C:\stable-cloud -Filter Caddyfile -Recurse -File -ErrorAction SilentlyContinue | ForEach-Object {
        'CADDY_PATH=' + $_.FullName
        [IO.File]::ReadAllLines($_.FullName) | Where-Object { $_ -match '^\S+\s*\{\s*$' }
    }
}
