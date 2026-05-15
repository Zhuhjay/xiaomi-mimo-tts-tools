# Changelog

## 0.1.0 - 2026-05-16

### Added

- Added a local Web Studio with built-in voice synthesis, voice design, voice clone upload, audio playback, download, request history, access token support, rate limits, and kill switch support.
- Added a Web Studio screenshot under `docs/screenshots/web-studio.png` and referenced it from README.
- Added a mobile Web Studio screenshot under `docs/screenshots/web-studio-mobile.png` and documented responsive mobile support.
- Added CLI commands:
  - `mimo-tts voices`
  - `mimo-tts synth`
  - `mimo-tts design`
  - `mimo-tts clone`
- Added Python client APIs for built-in voices, voice design, voice clone from file, and voice clone from uploaded bytes.
- Added `.env` loading for local development and deployment.
- Added debug mode through `--debug` and `MIMO_TTS_DEBUG=1`.

### Changed

- Rewrote README in UTF-8 Chinese and expanded installation, CLI, Web, Python, singing, prompt, security, and troubleshooting documentation.
- Reorganized README into a cleaner publishing layout with a feature overview table, screenshot-first flow, compact quick start, collapsible examples, troubleshooting table, and compliance notes.
- Expanded README kill switch documentation with Windows PowerShell, Windows CMD, macOS/Linux/WSL, absolute path, environment variable, Docker, and multi-instance notes.
- Added legal/compliance guidance and an AI-assisted completion statement to README.
- Improved mobile Web Studio panel header wrapping so compact action buttons do not overflow narrow screens.
- Fixed visible mojibake in built-in Chinese voice names.
- Expanded `.gitignore` to reduce the chance of committing API keys, certificates, generated audio, logs, and private voice samples.

### Fixed

- Improved MiMo API response parsing so API error envelopes and unexpected JSON shapes report useful, sanitized response previews.
- Added Web terminal logs for synthesis request, success, and failure events.
- Documented how to debug `choices[0].message.audio.data` missing responses.

### Verified

- Unit tests cover CLI argument handling, `.env` parsing, client response handling, Web form parsing, rate limits, kill switch behavior, and helper functions.
