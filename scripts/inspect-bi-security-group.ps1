param([switch]$OpenWebPorts)
$ErrorActionPreference = 'Stop'
$config = [IO.File]::ReadAllText('C:/Users/HUAWEI/.workbench/config.json') | ConvertFrom-Json
$credential = $config.profiles.($config.current)
function Invoke-EcsRead([hashtable]$Parameters) {
    $p = @{
        Version='2014-05-26'; Format='JSON'; RegionId='cn-hangzhou'
        AccessKeyId=$credential.access_key_id; SignatureMethod='HMAC-SHA1'; SignatureVersion='1.0'
        SignatureNonce=[Guid]::NewGuid().ToString(); Timestamp=[DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ssZ')
    }
    foreach($k in $Parameters.Keys){$p[$k]=$Parameters[$k]}
    if($p.Action -notin @('DescribeInstances','DescribeSecurityGroupAttribute','AuthorizeSecurityGroup')){throw 'Unsupported action'}
    if($p.Action -eq 'AuthorizeSecurityGroup' -and -not $OpenWebPorts){throw 'Read-only mode'}
    if($credential.security_token){$p.SecurityToken=$credential.security_token}
    $query=($p.Keys | Sort-Object -CaseSensitive | ForEach-Object {[Uri]::EscapeDataString($_)+'='+[Uri]::EscapeDataString([string]$p[$_])}) -join '&'
    $h=[Security.Cryptography.HMACSHA1]::new([Text.Encoding]::UTF8.GetBytes($credential.access_key_secret+'&'))
    try{$sig=[Convert]::ToBase64String($h.ComputeHash([Text.Encoding]::UTF8.GetBytes('GET&%2F&'+[Uri]::EscapeDataString($query))))}finally{$h.Dispose()}
    try{
        $result=Invoke-RestMethod -Uri ('https://ecs.cn-hangzhou.aliyuncs.com/?'+$query+'&Signature='+[Uri]::EscapeDataString($sig)) -TimeoutSec 25
    }catch{throw 'ECS read request failed; credentials and signed URL suppressed'}
    if($result.Code){throw ('ECS error: '+$result.Code)}
    return $result
}
$instance=(Invoke-EcsRead @{Action='DescribeInstances';InstanceIds='["i-bp1et31v0kx8yi7kdptt"]'}).Instances.Instance
if(@($instance).Count -ne 1){throw 'Expected exactly one instance'}
foreach($group in $instance.SecurityGroupIds.SecurityGroupId){
    if($OpenWebPorts){
        if($group -ne 'sg-bp1et31v0kx8yi7km5oa'){throw 'Unexpected security group'}
        $members=Invoke-EcsRead @{Action='DescribeInstances';SecurityGroupId=$group;PageSize='100'}
        if($members.TotalCount -ne 1 -or $members.Instances.Instance[0].InstanceId -ne 'i-bp1et31v0kx8yi7kdptt'){throw 'Group is shared or membership unverified'}
        foreach($port in @('80','443')){
            $result=Invoke-EcsRead @{
                Action='AuthorizeSecurityGroup';SecurityGroupId=$group
                'Permissions.1.IpProtocol'='TCP';'Permissions.1.PortRange'=($port+'/'+$port)
                'Permissions.1.SourceCidrIp'='0.0.0.0/0';'Permissions.1.Policy'='accept'
                'Permissions.1.NicType'='intranet';'Permissions.1.Priority'='100'
                'Permissions.1.Description'='BI IP HTTPS and ACME - 20261023'
            }
            [pscustomobject]@{AddedWebPort=$port;RequestId=$result.RequestId} | ConvertTo-Json -Compress
        }
    }
    $r=Invoke-EcsRead @{Action='DescribeSecurityGroupAttribute';SecurityGroupId=$group;Direction='ingress'}
    [pscustomobject]@{InstanceId=$instance.InstanceId;Group=$group;Rules=$r.Permissions.Permission | Select-Object IpProtocol,PortRange,SourceCidrIp,Policy,Priority,Direction,Description} | ConvertTo-Json -Depth 6
}
