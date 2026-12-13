#!/usr/bin/env bash
# Blocks catastrophic bash commands
input=$(cat)
cmd=$(echo "$input" | jq -r '.tool_input.command // ""')

forbidden=("rm -rf /" "rm -rf ~" "mkfs" "dd if=" ":(){ :|:& };:" "shutdown" "reboot" "> /dev/sda")

for f in "${forbidden[@]}"; do
  if [[ "$cmd" == *"$f"* ]]; then
    echo "🛑 BLOCKED: dangerous command pattern '$f'" >&2
    exit 2
  fi
done
exit 0
