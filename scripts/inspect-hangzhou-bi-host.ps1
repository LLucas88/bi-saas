# Read-only host inventory. Does not read application secrets, change services, or install software.
$ErrorActionPreference = 'Stop'
Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,OSArchitecture,LastBootUpTime,TotalVisibleMemorySize,FreePhysicalMemory
Get-CimInstance Win32_ComputerSystem | Select-Object NumberOfLogicalProcessors,TotalPhysicalMemory,HypervisorPresent
Get-Volume | Where-Object DriveLetter | Select-Object DriveLetter,FileSystem,Size,SizeRemaining
Get-ScheduledTask -TaskName 'Stable-Cloud-*' | Select-Object TaskName,State
Get-NetTCPConnection -State Listen | Select-Object LocalAddress,LocalPort,OwningProcess | Sort-Object LocalPort -Unique
Get-Service | Where-Object Name -match 'docker|container|postgres|redis|caddy|sshd' | Select-Object Name,Status,StartType
Get-Command docker,wsl,python,py,node -ErrorAction SilentlyContinue | Select-Object Name,Source,Version
Get-WindowsFeature -Name Containers,Hyper-V,Microsoft-Windows-Subsystem-Linux -ErrorAction SilentlyContinue | Select-Object Name,InstallState
Get-ChildItem C:\stable-cloud -Force | Select-Object Name,Mode
# Caddy site labels only; never emit reverse-proxy credentials or environment contents.
Get-ChildItem C:\stable-cloud -Filter Caddyfile -Recurse -File -ErrorAction SilentlyContinue | ForEach-Object {
    Write-Output ('CADDY_CONFIG_PATH=' + $_.FullName)
    Get-Content -LiteralPath $_.FullName | Where-Object { $_ -match '^\S+\s*\{\s*$' }
}
