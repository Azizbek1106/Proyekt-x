#!/usr/bin/env bash
# MCP launcher: starts Blender on a virtual display (no monitor needed), then the MCP server.
# Blender must have a UI loop: the add-on refuses to serve in `blender -b` mode.
# Ubuntu's Blender has no denoiser: set scene.cycles.use_denoising = False before Cycles renders.
set -u
export PATH="$HOME/.local/bin:$PATH" DISABLE_TELEMETRY=true LIBGL_ALWAYS_SOFTWARE=1
port_open() { (exec 3<>/dev/tcp/127.0.0.1/9876) 2>/dev/null; }
if ! port_open; then
  nohup xvfb-run -a blender --addons blender_mcp --python-expr \
    "import bpy; bpy.context.preferences.view.show_splash=False" >"${TMPDIR:-/tmp}/blender-mcp.log" 2>&1 </dev/null &
  for _ in $(seq 40); do port_open && break; sleep 0.5; done
fi
exec mcp-for-blender "$@"
