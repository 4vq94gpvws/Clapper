# Changelog

All notable changes are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[semantic versioning](https://semver.org/).

## [Unreleased]

- Python dependencies in the image are installed from hash-locked files.
- The server runs on the MCP Python SDK 2.x (`mcp>=2.4,<3`).
- Network, disk and time-out failures of a tool are explained to the agent.
- Tools can run at the same time: two first renders or two `video_version` calls no longer clash.
- `render_status` no longer briefly reports a render as stopped while it is finishing.
- A render that fails inside the server is stopped and reported as an error instead of running on.
- `write_file` accepts at most 3 MiB (was 5 MiB), so the limit also holds over HTTP.

## [0.1.0]

First preview: MCP server with Remotion and Blender renders as background jobs, voice-over and
captions (Groq), stock images (Pexels/Unsplash), `video_info` and `video_frame`, review comments
and versions in SQLite, a Docker image, stdio and HTTP (bearer token) transports, and
`--print-config` / `--print-instructions` for Codex and Claude Code.
