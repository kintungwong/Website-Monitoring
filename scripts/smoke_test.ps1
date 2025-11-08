Param()

Write-Host '=== Website Monitoring - Smoke Test START ===' -ForegroundColor Cyan
$BASE = "http://127.0.0.1:5000/api"

function Invoke-JsonPost($url, $bodyObj, $headers=@{}) {
  try {
    $json = $bodyObj | ConvertTo-Json -Depth 6
    return Invoke-RestMethod -Method Post -Uri $url -Body $json -ContentType 'application/json' -Headers $headers
  } catch {
    Write-Host "POST $url 失败: $($_.Exception.Message)" -ForegroundColor Red
    if ($_.Exception.Response) {
      $reader = New-Object System.IO.StreamReader($_.Exception.Response.GetResponseStream())
      $respText = $reader.ReadToEnd()
      Write-Host "响应: $respText" -ForegroundColor Yellow
    }
    throw
  }
}

function Invoke-JsonGet($url, $headers=@{}) {
  try {
    return Invoke-RestMethod -Method Get -Uri $url -Headers $headers
  } catch {
    Write-Host "GET $url 失败: $($_.Exception.Message)" -ForegroundColor Red
    if ($_.Exception.Response) {
      $reader = New-Object System.IO.StreamReader($_.Exception.Response.GetResponseStream())
      $respText = $reader.ReadToEnd()
      Write-Host "响应: $respText" -ForegroundColor Yellow
    }
    throw
  }
}

# 1) 登录
Write-Host '[1] Login as admin' -ForegroundColor Cyan
# 为避免之前修改过密码的影响，尝试两个口令：admin123 与 Adm1n!234（强口令）
$token = $null
$headers = $null
function Try-Login($pwd) {
  $body = '{"username":"admin","password":"' + $pwd + '","role":"\u7ba1\u7406\u5458"}'
  try {
    return Invoke-RestMethod -Method Post -Uri "$BASE/auth/login" -Body $body -ContentType 'application/json'
  } catch {
    if ($_.Exception.Response) {
      $reader = New-Object System.IO.StreamReader($_.Exception.Response.GetResponseStream())
      $respText = $reader.ReadToEnd()
      Write-Host ("Login error: " + $respText) -ForegroundColor Yellow
    } else {
      Write-Host ("Login error: " + $_.Exception.Message) -ForegroundColor Yellow
    }
    return $null
  }
}

$login = Try-Login 'admin123'
if (-not $login -or -not $login.success) {
  Write-Host 'Retry with strong password candidate: Adm1n!234' -ForegroundColor Yellow
  $login = Try-Login 'Adm1n!234'
}
if (-not $login -or -not $login.success) { throw '登录失败（可能是密码已被修改，请确认）' }
$token = $login.token
$headers = @{ Authorization = "Bearer $token" }
Write-Host ('Login OK, token: ' + $token) -ForegroundColor Green

# 2) 查询当前用户
Write-Host '[2] Auth /me' -ForegroundColor Cyan
$me = Invoke-JsonGet "$BASE/auth/me" $headers
Write-Host ('Current user: ' + ($me.user | ConvertTo-Json -Depth 4)) -ForegroundColor Green

# 3) 修改密码（弱口令应失败）
Write-Host '[3] Change password (weak, expect 400)' -ForegroundColor Cyan
try {
  $weak = Invoke-JsonPost "$BASE/auth/change-password" @{ current_password = 'admin123'; new_password = 'weak' } $headers
  Write-Host "弱口令意外成功: $($weak | ConvertTo-Json -Depth 4)" -ForegroundColor Yellow
} catch {
Write-Host 'Weak password rejected as expected' -ForegroundColor Green
}

# 4) 修改密码（强口令应成功）
Write-Host '[4] Change password (strong)' -ForegroundColor Cyan
$strong = Invoke-JsonPost "$BASE/auth/change-password" @{ current_password = 'admin123'; new_password = 'Adm1n!234' } $headers
Write-Host ('Strong password change result: ' + ($strong | ConvertTo-Json -Depth 4)) -ForegroundColor Green

# 5) 资产CRUD
Write-Host '[5] Assets CRUD' -ForegroundColor Cyan
$create = Invoke-JsonPost "$BASE/assets" @{ name = '测试资产-1'; url = 'https://example.com'; system_type = '网站' }
if (-not $create.success) { throw "资产创建失败" }
$assetId = $create.data.id
Write-Host ('Created asset ID: ' + $assetId) -ForegroundColor Green

$list = Invoke-JsonGet "$BASE/assets"
Write-Host ('Total assets: ' + $list.total) -ForegroundColor Green

Write-Host 'Update asset via PUT...' -ForegroundColor Yellow

# 使用 Invoke-WebRequest 发起PUT
$putBody = @{ name = '测试资产-1-更新'; url = 'https://example.com'; system_type = '门户' } | ConvertTo-Json -Depth 6
$putResp = Invoke-WebRequest -Method Put -Uri "$BASE/assets/$assetId" -ContentType 'application/json' -Body $putBody
Write-Host ('PUT status: ' + $putResp.StatusCode) -ForegroundColor Green

$detail = Invoke-JsonGet "$BASE/assets/$assetId"
Write-Host ('Asset detail: ' + ($detail.data | ConvertTo-Json -Depth 4)) -ForegroundColor Green

# 6) 监控：启动、手动检查、状态查询、停止
Write-Host '[6] Monitoring (start -> manual -> status -> stop)' -ForegroundColor Cyan
$startMon = Invoke-JsonPost "$BASE/monitor/start/$assetId" @{ interval = 30; timeout = 10 }
Write-Host ('Start monitoring: ' + ($startMon | ConvertTo-Json -Depth 4)) -ForegroundColor Green

Start-Sleep -Seconds 2
$manual = Invoke-JsonPost "$BASE/monitor/manual/$assetId" @{}
Write-Host ('Manual check: ' + ($manual | ConvertTo-Json -Depth 4)) -ForegroundColor Green

$status = Invoke-JsonGet "$BASE/monitor/status/$assetId"
Write-Host ('Monitoring status: ' + ($status | ConvertTo-Json -Depth 4)) -ForegroundColor Green

$results = Invoke-JsonGet "$BASE/monitor/results/$assetId?limit=5"
Write-Host ('Recent results (<=5): ' + ($results | ConvertTo-Json -Depth 4)) -ForegroundColor Green

$stopMon = Invoke-JsonPost "$BASE/monitor/stop/$assetId" @{}
Write-Host ('Stop monitoring: ' + ($stopMon | ConvertTo-Json -Depth 4)) -ForegroundColor Green

# 7) 导出
Write-Host '[7] Export assets (JSON)' -ForegroundColor Cyan
$exportAssets = Invoke-WebRequest -Method Get -Uri "$BASE/export/assets?format=json"
Write-Host ('Export assets response: ' + $exportAssets.StatusCode + ', Content-Type: ' + $exportAssets.Headers['Content-Type']) -ForegroundColor Green

Write-Host '[7.1] Export monitoring results (CSV)' -ForegroundColor Cyan
$exportResults = Invoke-WebRequest -Method Get -Uri "$BASE/export/monitoring-results?format=csv&days=7"
Write-Host ('Export results response: ' + $exportResults.StatusCode + ', Content-Type: ' + $exportResults.Headers['Content-Type']) -ForegroundColor Green

# 8) 批量导入/删除
Write-Host '[8] Batch import assets' -ForegroundColor Cyan
$batchPayload = @{ assets = @(
    @{ name = '批量资产-A'; url = 'https://a.example.com'; system_type = '网站' },
    @{ name = '批量资产-B'; url = 'https://b.example.org'; system_type = '服务' }
  ) }
$batch = Invoke-JsonPost "$BASE/assets/batch" $batchPayload
Write-Host ('Batch import: ' + ($batch | ConvertTo-Json -Depth 4)) -ForegroundColor Green

Write-Host '[8.1] Batch delete assets (delete created asset ID)' -ForegroundColor Cyan
$batchDel = Invoke-JsonPost "$BASE/assets/batch-delete" @{ ids = @($assetId) }
Write-Host ('Batch delete: ' + ($batchDel | ConvertTo-Json -Depth 4)) -ForegroundColor Green

Write-Host '=== Smoke Test DONE ===' -ForegroundColor Cyan