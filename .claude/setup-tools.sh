#!/usr/bin/env bash
# Re-installs the Claude Code tools that live OUTSIDE this repo, so a fresh
# cloud session gets the same setup. Skills and agents are already in .claude/.
#
#   bash .claude/setup-tools.sh            # everything
#   bash .claude/setup-tools.sh serena     # only some: claude-mem serena cbm specify rtk gsd skillspector playwright-mcp shotcraft hyperframes blender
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

# 6. GSD Core: spec-driven workflow (commands, agents, hooks in .claude/, git-ignored).
#    Needs Node >= 24, so a private Node 24 is fetched into ~/.local/node24 (checksum-verified).
node24() {
  [ -x "$HOME/.local/node24/bin/node" ] && return 0
  local v t; t=$(mktemp -d)
  v=$(curl -fsSL https://nodejs.org/dist/index.json | jq -r '[.[]|select(.version|startswith("v24."))][0].version') &&
  curl -fsSL "https://nodejs.org/dist/$v/node-$v-linux-x64.tar.xz" -o "$t/n.tar.xz" &&
  curl -fsSL "https://nodejs.org/dist/$v/SHASUMS256.txt" | grep " node-$v-linux-x64.tar.xz\$" | awk -v f="$t/n.tar.xz" '{print $1"  "f}' | sha256sum -c - &&
  mkdir -p "$HOME/.local/node24" && tar -xJf "$t/n.tar.xz" -C "$HOME/.local/node24" --strip-components=1
  local rc=$?; rm -rf "$t"; return $rc
}
gsd() {
  node24 && (cd "$(dirname "$0")/.." && PATH="$HOME/.local/node24/bin:$PATH" npx -y @opengsd/gsd-core@latest --claude --local)
}

# 7. NVIDIA SkillSpector: scan skills before installing (`skillspector scan <dir> --no-llm`)
skillspector() {
  command -v uv >/dev/null || { echo "uv not found"; return 1; }
  uv tool install --python 3.13 skillspector
}

# 8. Playwright MCP: browser control for Claude, using the container's preinstalled Chromium
playwright_mcp() {
  local exe=/opt/pw-browsers/chromium; [ -x "$exe" ] || exe=
  claude mcp remove playwright -s user >/dev/null 2>&1
  claude mcp add playwright -s user -- npx -y @playwright/mcp@latest --headless --isolated --no-sandbox ${exe:+--executable-path "$exe"}
}

# 9. Video Shotcraft (66 MB, git-ignored): cinematic Remotion shot recipes
shotcraft() {
  (cd "$(dirname "$0")/.." && npx -y skills add Vincentwei1021/video-shotcraft -a claude-code --copy -y)
}

# 10. HyperFrames CLI (HTML -> video): usage telemetry off
hyperframes() {
  npx -y hyperframes telemetry disable
}

# 11. Blender + MCP: 3D scenes without a monitor (virtual display, telemetry off)
blender_mcp() {
  local dir launcher; dir=$(cd "$(dirname "$0")" && pwd); launcher="$dir/blender-mcp.sh"
  command -v uv >/dev/null || { echo "uv not found"; return 1; }
  if ! command -v blender >/dev/null || ! command -v xvfb-run >/dev/null; then
    [ "$(id -u)" = 0 ] || { echo "run as root to install blender and xvfb"; return 1; }
    apt-get update -qq && apt-get install -y -qq blender xvfb python3-requests || return 1
  fi
  local v; v=$(blender --version | awk 'NR==1{split($2,a,"."); print a[1]"."a[2]}')
  local addons="$HOME/.config/blender/$v/scripts/addons"
  mkdir -p "$addons" && uv tool install mcp-for-blender --force &&
  DISABLE_TELEMETRY=true BLENDERMCP_ADDONS_DIR="$addons" mcp-for-blender install-addon || return 1
  claude mcp remove blender -s user >/dev/null 2>&1
  claude mcp add blender -s user -- "$launcher"
}

want claude-mem && step claude-mem claude_mem
want serena     && step serena serena
want cbm        && step codebase-memory-mcp cbm
want specify    && step specify-cli specify_cli
want rtk        && step rtk rtk_cli
want gsd        && step gsd-core gsd
want skillspector   && step skillspector skillspector
want playwright-mcp && step playwright-mcp playwright_mcp
want shotcraft      && step shotcraft shotcraft
want hyperframes    && step hyperframes hyperframes
want blender        && step blender-mcp blender_mcp

echo
echo "OK:     ${ok[*]:-none}"
echo "FAILED: ${fail[*]:-none}"
echo "Restart Claude Code (new session) so the MCP servers and hooks load."
[ ${#fail[@]} -eq 0 ]
