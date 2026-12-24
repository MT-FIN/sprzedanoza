# Zakłada zadanie "SprzedanoZa - ceny ofertowe" w Harmonogramie zadań (dla zalogowanego użytkownika, bez uprawnień administratora).
# Usunięcie: Unregister-ScheduledTask -TaskName "SprzedanoZa - ceny ofertowe"
$script = Join-Path $PSScriptRoot "daily.sh"
$action = New-ScheduledTaskAction -Execute "$env:WINDIR\System32\conhost.exe" `
  -Argument "--headless `"C:\Program Files\Git\bin\bash.exe`" --login `"$($script -replace '\\','/')`""
$trigger = New-ScheduledTaskTrigger -Daily -At 12:00
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RunOnlyIfNetworkAvailable -AllowStartIfOnBatteries `
  -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 4) `
  -RestartCount 2 -RestartInterval (New-TimeSpan -Hours 1) -Priority 7
Register-ScheduledTask -TaskName "SprzedanoZa - ceny ofertowe" -Action $action -Trigger $trigger -Settings $settings `
  -Description "Pobiera ceny ofertowe deweloperów z dane.gov.pl i wysyła na serwer SprzedanoZa.pl. Log: data\raw\offers\daily.log" -Force |
  Select-Object TaskName, State
