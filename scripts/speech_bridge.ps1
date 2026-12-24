param([switch]$ListVoices,[string]$Request)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName System.Speech
$synth=New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
  if ($ListVoices) {
    $voices=@($synth.GetInstalledVoices() | Where-Object {$_.Enabled} | ForEach-Object {
       [pscustomobject]@{name=$_.VoiceInfo.Name; culture=$_.VoiceInfo.Culture.Name; gender=$_.VoiceInfo.Gender.ToString()}
    })
    ConvertTo-Json -InputObject $voices -Compress
    exit 0
  }
  if (!$Request) { throw 'Request required' }
  $r=Get-Content -LiteralPath $Request -Raw -Encoding UTF8 | ConvertFrom-Json
  if (!$r.text -or !$r.output -or [int]$r.rate -lt 0 -or [int]$r.rate -gt 10) { throw 'Invalid request' }
  $v=@($synth.GetInstalledVoices() | Where-Object {$_.Enabled -and $_.VoiceInfo.Name -eq $r.voice -and $_.VoiceInfo.Culture.Name -eq 'en-US'})
  if ($v.Count -ne 1) { throw "Requested en-US voice is not installed: $($r.voice)" }
  $synth.SelectVoice([string]$r.voice)
  $synth.Rate=[int]$r.rate
  $synth.Volume=100
  $format=[System.Speech.AudioFormat.SpeechAudioFormatInfo]::new(22050,[System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen,[System.Speech.AudioFormat.AudioChannel]::Mono)
  $synth.SetOutputToWaveFile([string]$r.output,$format)
  try { $synth.Speak([string]$r.text) } finally { $synth.SetOutputToNull() }
  if (!(Test-Path -LiteralPath $r.output)) {throw 'No audio output'}
} finally {$synth.Dispose()}
