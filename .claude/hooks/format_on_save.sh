#!/usr/bin/env bash
input=$(cat)
file=$(echo "$input" | jq -r '.tool_input.file_path // ""')
case "$file" in
  *.py) command -v ruff >/dev/null && ruff format "$file" >/dev/null 2>&1 ;;
  *.ts|*.tsx) command -v prettier >/dev/null && prettier --write "$file" >/dev/null 2>&1 ;;
esac
exit 0
