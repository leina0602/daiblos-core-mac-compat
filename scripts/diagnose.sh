#!/bin/zsh
set -euo pipefail

pid="${1:-}"
if [[ -z "$pid" ]]; then
  pid="$(pgrep -x DAIBLOSCORE | head -n 1 || true)"
fi

if [[ -z "$pid" ]]; then
  print -u2 "DAIBLOS CORE is not running. Start the affected app, then rerun this script."
  exit 1
fi

stamp="$(date '+%Y%m%d-%H%M%S')"
out="$HOME/Desktop/daiblos-core-diagnostics-$stamp"
mkdir -p "$out"

print "Collecting diagnostics for PID $pid into $out"
ps -p "$pid" -o pid=,ppid=,state=,%cpu=,%mem=,etime=,command= > "$out/process.txt"
sample "$pid" 3 -file "$out/sample.txt"
/usr/bin/log show --last 15m --style compact --predicate "process == \"DAIBLOSCORE\"" --info --debug > "$out/launch.log"
system_profiler SPHardwareDataType SPDisplaysDataType SPAudioDataType -json > "$out/system.json"
scutil --proxy > "$out/proxy.txt"
lsof -nP -a -p "$pid" -i > "$out/connections.txt" || true

/usr/bin/grep -Ei 'AudioOutputUnit|AudioUnit|CRI|UnityFramework|HTTP load failed|finished with error|TLS|SSL|Exception|Error' \
  "$out/launch.log" > "$out/relevant.log" || true

print "Done: $out"
print "Review sample.txt and launch.log before uploading; they can contain local paths."
