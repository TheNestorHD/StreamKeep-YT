# StreamKeep desktop roadmap

## Credits and license
Original functional StreamKeep: **Nirlicnick**, copyright 2025, MIT. Original project: https://github.com/nirlic/StreamKeep. Preserve LICENSE and attribution in the program, installer and future download website. This fork is developed by TheNestorHD and contributors.

## Development policy
- Continue in windows-desktop; main is the original baseline. Local Windows builds only. No GitHub Actions and no release or merge until local validation.
- Small changes with engine tests and actual GUI smoke tests before packaging.
- Keep recordings and partial files; do not update or restart during active recording, chat finalization, temporary reconnects or unconfirmed live status. Never interrupt a capture to apply an update.

## First increment (0.1.0 development, toward 0.2.0)
- Native Windows tray notifications for live detection, configurable, deduplicated by channel/video during a monitoring session; manual test.
- About page and original attribution.
- Read-only stable release check against this fork. No downloads, background installs or restarts yet.

## Second increment (staging and restart contract)
- Download stable installers only after explicit selection, with mandatory size and SHA-256 from GitHub. Cache verified installers in the per-user data directory, never overwrite running binaries. No installer execution yet.
- CaptureGate serializes live probing and recording with future update shutdown; only permits reserving a shutdown when every watched channel is confirmed offline. Wait for all worker threads to exit before installing.
- Preserve window mode (normal/maximized/minimized/tray), geometry, selected tab and whether monitoring was enabled. Snapshot at actual safe shutdown, not download time. A successful helper must write update-result.json with the expected new version; on restart restore window/monitoring and defer the success notice until visible. The notice survives a hidden session or an intervening restart until acknowledged. The helper must keep settings and recordings outside its installation operations.
- Future automatic apply must distinguish installed from portable copies, verify again immediately before execution, wait for the exact predecessor process to exit, hold an update lock, install silently without forced shutdown, and restart only after successful installation. Preserve startup shortcuts/preferences, record failure, recover or relaunch the previous version without success notice. Validate on two real locally built versions before enabling execution. Do not treat a downloaded installer as installed.
- Native Windows visual direction: see [DESIGN.md](DESIGN.md).

## Next increments
1. Platform adapter interface: detection, canonical stream identity, recording and chat as separate capabilities. Preserve YouTube behavior and existing channel settings. Add Twitch, Kick and TikTok individually; distinguish confirmed support from experimental support. Additional yt-dlp extractors may support video but not channel monitoring or chat.
2. Independent chat collectors: official services where feasible, credentials with explicit consent, no tokens in logs. Preserve raw data plus normalized event timestamps. Record capture gaps and media timeline, expose sync confidence and manual offset. Chat support is not automatically provided by yt-dlp.
3. Reliable recording: interruption and restart recovery, media validation, playback and chat sync, clips while recording. Validate each platform against authorized broadcasts.
4. Updater: clean-room implementation inspired by ytm-rust design (GPLv3; do not copy code). Stable release selection, exact installer asset, required digest verification, safe staging, explicit opt-in, installed/portable distinction, no installation while monitoring or recording, controlled shutdown and relaunch, failure log and rollback/recovery. Consider signed release verification. Update yt-dlp separately with the same recording guard.
5. Website: GitHub Pages, screenshots from the tested app, releases and checksums, clear compatibility matrix, install instructions, privacy, original credits and license.

The update staging and restart-state foundation are implemented; installer execution/relaunch helper, multi-platform recording, cross-platform chat and website remain pending.

## Third increment — Fluent 2 dark UI
- Centralized dark palette and typography tokens, original Fluent-inspired controls, responsive sidebar/compact navigation, grouped settings, dashboard and archive empty states.
- No changes to the capture engine, installer execution policy or update-session schema. No new dependencies or imported icon assets.
- Dark solid material is deliberate; true native Mica/WinUI and full accessibility validation remain future work. See DESIGN.md for tokens and testing.

## Archive status correction
Reconcile saved files and metadata with exact worker activity; update library on start, finalization and exit. Preserve video success independently of chat shutdown. Regression tests included.

## Downloader completion signal
Use yt-dlp's documented after_move stage as a structured, attempt-local signal; refresh archive independently of chat finalization. Check exact final file, preserve natural process-exit verification and keep the capture gate unchanged. Offline regression tests included; real broadcast validation pending.
