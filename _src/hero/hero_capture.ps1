# Ana sayfadaki telefonun ham oynanis kayitlari (29.12.2026). Oyun gecici kopyada (%TEMP%\site-hero) calisir, projelere dokunulmaz.
# usage: powershell -File hero_capture.ps1 -Game topple|quizmora|cooktour|wordsky|sudora -Langs tr,en,es
# cikti: %TEMP%\site-hero\raw\<oyun>\<dil>   sonra: python hero_clips.py %TEMP%\site-hero\raw img/hero <oyun>
param([string]$Game, [string[]]$Langs)
$ErrorActionPreference = "Stop"
$Langs = @($Langs | % { $_ -split "," })
$apk = "C:\Users\fdind\Documents\APK"; $run = "$apk\_godot\Run-Godot.ps1"
$S = Join-Path $env:TEMP "site-hero"; $copy = "$S\copy\$Game"; $raw = "$S\raw\$Game"
$env:APPDATA = "$S\user\$Game"; New-Item -ItemType Directory -Force $env:APPDATA, $copy | Out-Null
$dirs = @{ topple="ToppleIsles"; wordsky="Wordsky"; sudora="Sudora"; quizmora="Quizmora"; cooktour="Dishtrotter" }
$src = "$apk\$($dirs[$Game])"
robocopy $src $copy /MIR /XD android ios releases .git store store_assets tools build concept reports .github /XF override.cfg /NFL /NDL /NJH /NJS /NP | Out-Null
$auto = { param($file) "[autoload]`r`n`r`nCapHelper=`"*res://$file`"`r`n" | Set-Content "$copy\override.cfg" -Encoding ascii }
$jobs = @()
switch ($Game) {
  "topple" {
    "extends Node`nfunc _ready() -> void:`n`tget_window().size = Vector2i(1320, 2868)`n" | Set-Content "$copy\_cap.gd" -Encoding ascii; & $auto "_cap.gd"
    foreach ($l in $Langs) { $jobs += ,@("$raw\$l", @("--showreel=$raw\$l","--reelframes","--lang=$l","--ios-sim","--reelmaps=6","--reellevels=27,121,88")) }
  }
  "wordsky" {
    $h = (Get-Content "$src\store\appstore-2026-11\record_preview.ps1" -Raw) -replace '(?s)^.*?@"\r?\n(extends Node.*?)\r?\n"@.*$', '$1'
    $h | Set-Content "$copy\_cap.gd" -Encoding ascii; & $auto "_cap.gd"
    foreach ($l in $Langs) { $jobs += ,@("$raw\$l", @("--showreel=$raw\$l","--reelframes","--lang=$l","--ios-sim")) }
  }
  "sudora" {
    Copy-Item "$src\store\appstore-2026-11\reel_helper.gd" "$copy\_appstore_reel.gd"; & $auto "_appstore_reel.gd"
    foreach ($l in $Langs) {
      $jobs += ,@("$raw\$l\hero", @("--reelsec=6","--lang=$l","--ios-sim","--reel=play","--level=zor","--n=11","--pre=20","--elapsed=214","--theme=deep","--trim=jade"))
      $jobs += ,@("$raw\$l\finale", @("--reelsec=7.2","--lang=$l","--ios-sim","--reel=finale","--level=orta","--n=3","--left=3","--elapsed=372"))
    }
  }
  "cooktour" {
    foreach ($l in $Langs) { foreach ($k in @(@("istanbul",12),@("newyork",16))) {
      $jobs += ,@("$raw\$l\$($k[0])", @("--reel=6","--lang=$l","--nohints","--size=2868x1320","--ios-sim","--kitchen","--city=$($k[0])","--day=$($k[1])","--upg=2","--at=38")) } }
  }
  "quizmora" {
    "[display]`r`n`r`nwindow/size/viewport_width=1080`r`nwindow/size/viewport_height=2340`r`nwindow/stretch/mode=`"viewport`"`r`nwindow/stretch/aspect=`"keep`"`r`n" | Set-Content "$copy\override.cfg" -Encoding ascii
    $enc = New-Object Text.UTF8Encoding($false)
    $m = [IO.File]::ReadAllText("$copy\scripts\main.gd", $enc); $i = $m.IndexOf('"id":  # id:'); $j = $m.IndexOf("create_timer(0.7)", $i)
    $m = $m.Remove($j, 17).Insert($j, "create_timer(2.6)"); [IO.File]::WriteAllText("$copy\scripts\main.gd", $m, $enc)
    foreach ($l in $Langs) { foreach ($q in "an003:1:3:0","an022:2:3:2") {
      $id = $q.Split(":")[0]
      $jobs += ,@("$raw\$l\$id", @("--shot=id:$q","--lang=$l","--out=$raw\$l\$id\s.png","--demo")) } }
  }
}
foreach ($j in $jobs) {
  New-Item -ItemType Directory -Force $j[0] | Out-Null
  $t = Get-Date
  $log = & $run -Path $copy -Render -TimeoutSec 560 -GodotArgs (@("--write-movie","$($j[0])\f.avi","--fixed-fps","30","--") + $j[1]) | Out-String
  $log | Set-Content "$($j[0])\log.txt" -Encoding utf8
  $n = @(Get-ChildItem $j[0] -Recurse -Filter *.jpg).Count
  "$($j[0].Substring($S.Length)) kare=$n avi=$([int]((Get-Item "$($j[0])\f.avi" -EA SilentlyContinue).Length/1MB))MB hata=$([regex]::Matches($log,'SCRIPT ERROR').Count) $([int]((Get-Date)-$t).TotalSeconds)s"
}
