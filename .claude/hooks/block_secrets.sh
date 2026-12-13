#!/usr/bin/env bash
# Blocks writing real .env files and files that contain hardcoded credentials
input=$(cat)
file=$(echo "$input" | jq -r '.tool_input.file_path // ""')
content=$(echo "$input" | jq -r '[.tool_input.content, .tool_input.new_string, (.tool_input.edits // [] | .[].new_string)] | map(select(. != null)) | join("\n")')

base=$(basename "$file")
if [[ "$base" == ".env" || ( "$base" == .env.* && "$base" != ".env.example" ) ]]; then
  echo "🛑 BLOCKED: Claude must not write $base. Edit it manually." >&2
  exit 2
fi

if echo "$content" | grep -Eiq '((API_KEY|API_SECRET|SECRET_KEY|SECRET|TOKEN)\s*[:=]\s*["'\''][A-Za-z0-9_\-]{20,}["'\'']|password\s*[:=]\s*["'\''][^"'\'']{8,}["'\'']|-----BEGIN [A-Z ]*PRIVATE KEY-----)'; then
  echo "🛑 BLOCKED: potential hardcoded secret detected. Use os.environ / settings instead." >&2
  exit 2
fi
exit 0
