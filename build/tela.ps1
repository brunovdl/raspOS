# Abre a tela do raspOS no navegador, com mouse e teclado, por um tunel SSH. Uso: tela [IP do Pi]
# O IP fica guardado para as proximas vezes em %USERPROFILE%\.ssh\raspos.ip
param([string]$Ip)
$guardado = "$HOME\.ssh\raspos.ip"
if (-not $Ip -and (Test-Path $guardado)) { $Ip = (Get-Content $guardado -TotalCount 1).Trim() }
if (-not $Ip) { $Ip = (Read-Host 'IP do Raspberry (aparece em Ajustes > Wi-Fi)').Trim() }
if ($Ip -notmatch '^[A-Za-z0-9.:-]+$') { Write-Host 'IP invalido.'; exit 1 }

# Uma porta livre neste PC, para nao brigar com outro programa
$l = New-Object Net.Sockets.TcpListener ([Net.IPAddress]::Loopback, 0); $l.Start(); $porta = $l.LocalEndpoint.Port; $l.Stop()
$segredo = [Guid]::NewGuid().ToString('N')
$opcoes = @('-tt', '-o', 'ConnectTimeout=8', '-o', 'ServerAliveInterval=15', '-o', 'ExitOnForwardFailure=yes', '-L', "127.0.0.1:${porta}:127.0.0.1:6080")
if (Test-Path "$HOME\.ssh\raspos") { $opcoes += @('-i', "$HOME\.ssh\raspos", '-o', 'IdentitiesOnly=yes') }
Write-Host "Conectando ao raspOS em $Ip..."
$abriu = $false
& "$env:SystemRoot\System32\OpenSSH\ssh.exe" @opcoes "root@$Ip" "raspos-tela $segredo" | ForEach-Object {
	if ($_ -match 'PRONTO') {
		$abriu = $true
		Set-Content $guardado $Ip
		Start-Process "http://127.0.0.1:$porta/$segredo"
		Write-Host 'A tela abriu no navegador. Ctrl+C aqui encerra.'
	} elseif ($_.Trim()) { Write-Host $_ }
}
if (-not $abriu) { Write-Host "Nao consegui abrir a tela. O Pi esta ligado, no mesmo Wi-Fi e com o raspOS 1.10.0 ou mais novo? Para trocar o IP: tela <IP>"; exit 1 }
Write-Host 'Tela encerrada.'
