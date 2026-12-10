# StreamKeep desktop roadmap

## Credits and license
Original functional StreamKeep: **Nirlicnick**, copyright 2025, MIT. Original project: https://github.com/nirlic/StreamKeep. Preserve LICENSE and attribution in the program, installer and future download website. This fork is developed by TheNestorHD and contributors.

## Development policy
- Continue in windows-desktop; main is the original baseline. Local Windows builds only. No GitHub Actions and no release or merge until local validation.
- Small changes with engine tests and actual GUI smoke tests before packaging.
- Keep recordings and partial files; do not update or restart during active recording.

## First increment (0.1.0 development, toward 0.2.0)
- Native Windows tray notifications for live detection, configurable, deduplicated by channel/video during a monitoring session; manual test.
- About page and original attribution.
- Read-only stable release check against this fork. No downloads, background installs or restarts yet.

## Next increments
1. Platform adapter interface: detection, canonical stream identity, recording and chat as separate capabilities. Preserve YouTube behavior and existing channel settings. Add Twitch, Kick and TikTok individually; distinguish confirmed support from experimental support. Additional yt-dlp extractors may support video but not channel monitoring or chat.
2. Independent chat collectors: official services where feasible, credentials with explicit consent, no tokens in logs. Preserve raw data plus normalized event timestamps. Record capture gaps and media timeline, expose sync confidence and manual offset. Chat support is not automatically provided by yt-dlp.
3. Reliable recording: interruption and restart recovery, media validation, playback and chat sync, clips while recording. Validate each platform against authorized broadcasts.
4. Updater: clean-room implementation inspired by ytm-rust design (GPLv3; do not copy code). Stable release selection, exact installer asset, required digest verification, safe staging, explicit opt-in, installed/portable distinction, no installation while monitoring or recording, controlled shutdown and relaunch, failure log and rollback/recovery. Consider signed release verification. Update yt-dlp separately with the same recording guard.
5. Website: GitHub Pages, screenshots from the tested app, releases and checksums, clear compatibility matrix, install instructions, privacy, original credits and license.

The full updater, multi-platform recording, cross-platform chat and download website are not implemented in this increment.
