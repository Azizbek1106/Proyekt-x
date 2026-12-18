#!/usr/bin/env bash
# Re-installs the Claude Code tools that live OUTSIDE this repo, so a fresh
# cloud session gets the same setup. Skills and agents are already in .claude/.
#
#   bash .claude/setup-tools.sh            # everything
#   bash .claude/setup-tools.sh serena     # only some: claude-mem serena cbm specify rtk
#
# Every step is independent: one failure does not stop the others.
set -u
export PATH="$HOME/.local/bin:$PATH"

want() { [ $# -eq 0 ] || [ -z "${ONLY:-}" ] || [[ " $ONLY " == *" $1 "* ]]; }
ONLY="${*:-}"
ok=(); fail=()
step() { local name=$1; shift; echo "==> $name"; if "$@"; then ok+=("$name"); else fail+=("$name"); fi; }

# 1. claude-mem: memory between sessions (local only, telemetry off)
claude_mem() {
  npx -y claude-mem@17.13.0 install --ide claude-code --provider claude &&
  npx -y claude-mem@17.13.0 telemetry disable
}

# 2. Serena: symbol-level code search/edit MCP server
serena() {
  command -v uv >/dev/null || { echo "uv not found"; return 1; }
  uv tool install -p 3.13 serena-agent &&
  serena_bin=$(command -v serena) && "$serena_bin" setup claude-code
}

# 3. codebase-memory-mcp: code graph MCP server + hooks (checksum-verified installer)
cbm() {
  local tmp; tmp=$(mktemp -d) &&
  curl -fsSL https://raw.githubusercontent.com/DeusData/codebase-memory-mcp/main/install.sh -o "$tmp/install.sh" &&
  bash "$tmp/install.sh"; local rc=$?; rm -rf "$tmp"; return $rc
}

# 4. GitHub Spec Kit CLI (only the CLI; run `specify init` yourself when wanted)
specify_cli() {
  command -v uv >/dev/null || { echo "uv not found"; return 1; }
  uv tool install specify-cli --from git+https://github.com/github/spec-kit.git@v1.5.1
}

# 5. rtk (Rust Token Killer): compact command output; `rtk bypass <cmd>` = full output
rtk_cli() {
  local tmp v; tmp=$(mktemp -d) &&
  v=$(git ls-remote --tags --refs https://github.com/rtk-ai/rtk.git 'v*' | awk -F/ '{print $3}' | sort -V | tail -1) &&
  curl -fsSL https://raw.githubusercontent.com/rtk-ai/rtk/master/install.sh -o "$tmp/install.sh" &&
  RTK_VERSION="$v" sh "$tmp/install.sh"; local rc=$?; rm -rf "$tmp"; return $rc
}

want claude-mem && step claude-mem claude_mem
want serena     && step serena serena
want cbm        && step codebase-memory-mcp cbm
want specify    && step specify-cli specify_cli
want rtk        && step rtk rtk_cli

echo
echo "OK:     ${ok[*]:-none}"
echo "FAILED: ${fail[*]:-none}"
echo "Restart Claude Code (new session) so the MCP servers and hooks load."
[ ${#fail[@]} -eq 0 ]
