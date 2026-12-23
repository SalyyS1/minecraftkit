# Starts the given Windows PowerShell from this PowerShell 7, the way npx does it in a Windows Terminal: the environment goes along.
$program, $script, $rest = $args
& $program -NoLogo -NoProfile -ExecutionPolicy Bypass -File $script @rest
exit $LASTEXITCODE
