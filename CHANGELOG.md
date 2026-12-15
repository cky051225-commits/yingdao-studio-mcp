# Changelog

## 1.3.0

- Add a macOS preview backend for inspecting plaintext v2 projects and previewing source changes without writes.
- Support optional launch dispatch for a selected published Mac app using Yingdao's local launcher.
- Add separate Codex registration and CI for the Mac project mode.

## 1.2.0

- Install from GitHub with pip, using a Git tag or the tag's source archive.
- Add installed package commands for Codex registration, connection checks, and stdio.
- Keep the source checkout entry points and test the installed package on Windows CI.

## 1.1.2

- Discover the local Studio 6.4.14 MCP port and rediscover it after a restart.
- Keep explicit port overrides for troubleshooting. An interrupted edit or run is not replayed.

## 1.1.1

- Write UTF-8 diagnostics from both Windows command-line scripts, including when output is redirected.
- Use absolute release links so the instructions also work from downloaded copies.

## 1.1.0

First public release of the Windows stdio bridge.

- Exposes 12 tools for Studio application inspection, flow authoring, diagnostics, and execution.
- Adds an optional read-only mode with a seven-tool catalog and server-side enforcement.
- Handles JSON-RPC request errors and reads Studio SSE responses by event.
- Includes a Codex installer, online and offline smoke checks, and Windows CI tests.
