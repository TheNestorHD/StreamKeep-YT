# StreamKeep YT — Windows desktop preview 0.1.0

Fork of StreamKeep by Nirlicnick (MIT). The original scripts remain untouched; this independent preview replaces PowerShell watchers with Python workers that own their subprocesses. No certificate installation, runtime package installation or global process termination.

## Build (Windows x64)
Install Python 3.11/3.12 and Inno Setup 6 on the **build machine only**. Double-click **BUILD-WINDOWS.bat** in the repository root. It downloads missing tools, runs offline tests, and compiles the application and installer on your own PC. Run `BUILD-WINDOWS.bat --refresh` to refresh the tool binaries. Script execution policy is set only for the child build PowerShell sessions, not permanently. Alternatively, from PowerShell:

    powershell -NoProfile -ExecutionPolicy Bypass -File desktop/fetch-tools.ps1
    powershell -NoProfile -ExecutionPolicy Bypass -File desktop/build.ps1

GitHub Actions is not used for this branch.

The first command retrieves external binaries and records release tags and SHA-256 hashes. Specify tags or supply an independently verified tool directory using -ToolsDir. FFmpeg is an LGPL shared build; verify all redistribution obligations and corresponding source before public release. No dependencies are installed at runtime. No certificate or machine-wide policy change is necessary.

Outputs: build-output/StreamKeep-YT/StreamKeep-YT.exe (portable folder, keep _internal together) and out/StreamKeep-YT-0.1.0-Setup.exe (single installer). The GUI and subprocesses are configured to have no console windows. End users need neither Python nor FFmpeg installed separately.

## Usage
Add a YouTube channel URL or @handle. Choose a folder, resolution, polling interval and reserve space. Click Iniciar monitorización. Minimize to the system tray to continue monitoring. Optional login startup is available in the installer. Archive only content you have permission to record.

Recordings are grouped by channel and immutable video ID; timestamps and title appear in capture.json. Video and chat are separate concurrent yt-dlp processes. Metadata and thumbnails are kept. Open the inherited HTML chat viewer and load the chat JSON/JSON3. It supports manual time alignment, not automatic synchronization. Subtitle conversion/embedding is not included in this preview.

Partial files are preserved and yt-dlp attempts resume if the video is still live. Video and chat completion are separate. Low disk space stops downloads; no files are automatically deleted. DVR limits, removal, missing fragments, connectivity and platform/auth changes can prevent complete captures. A successful exit does not prove every live segment was retained. No access control bypass is implemented.

Config and rotating GUI logs: %LOCALAPPDATA%/StreamKeep-YT. Per-recording logs are beside the video. Closing stops owned processes; minimizing does not. Stop monitoring to change the channel list/settings.

## Validation before release
Build runs syntax checks, offline unit tests, and real GUI startup smoke tests on Windows (source and packaged executable). Installer-only builds also test the executable first. Smoke tests use an isolated configuration without recording or contacting YouTube; a failure or timeout blocks the installer. Still required: clean Windows install/uninstall; tray and startup; authorized live broadcast with DVR and chat; restart and network loss; disk reserve; unrelated yt-dlp process unaffected; long-run memory and disk benchmark; verify playback/chat timing; complete third-party redistribution notices. Future work: subtitle export, independent crash supervisor, automatic video/chat alignment, clip editor and retention policy.

## Development
See [ROADMAP.md](ROADMAP.md). The About tab credits Nirlicnick and checks stable releases manually; it never installs or restarts. Windows notifications use the existing system-tray backend and can be tested in Settings. They are deduplicated by channel/video during one monitoring session; Windows may suppress them according to its notification settings.

### Update staging
The About tab can prepare a newer stable release only when its exact installer asset, SHA-256 and byte size are available from GitHub. Preparation is a download and verification, never installation. Files are cached in `%LOCALAPPDATA%/StreamKeep-YT/updates`. The update shutdown gate and restore/notice contract are implemented for the next helper increment. The updater does not launch a setup or restart this preview. No recording, setting or archive is modified by preparing an update. Windows validation of hidden/minimized/maximized restoration and the future install-helper workflow remains required.

### Fluent-inspired dark UI
The desktop preview now uses the owner's Fluent 2 reference adapted to dark mode, with a responsive sidebar, centralized theme tokens, compact Windows-style controls and grouped settings. Native window controls remain unchanged; solid backgrounds are used instead of simulated transparency. See [DESIGN.md](DESIGN.md). The visual pass requires local Windows validation. GUI smoke tests exercise all pages and both navigation modes, and unit tests check token contrast.

### Archive status reconciliation
Library rows use actual nonempty final media/chat files, capture metadata and the exact active recording path. Old entries with a saved file but no successful completion marker show `Video guardado · captura sin confirmar`; this does not guarantee duration or playability. Inactive fragments show as interrupted. No existing archive files or metadata are modified by displaying their reconciled status. Refresh automatically on capture activity changes. Preserve natural video completion independently of chat shutdown.

### yt-dlp completion event
The video subprocess writes an `after_move` event via `--print-to-file` when the final media is moved into place. The monitor checks this file during its normal polling loop and immediately refreshes the corresponding archive row to show `Video guardado · finalizando` or `Video guardado · finalizando chat`. Successful video exit plus an existing final file remains the criterion for a completed capture. The event is separate from chat completion and does not authorize an update/restart; the capture gate remains locked until workers finish. A completed downloader is not proof of an uninterrupted full broadcast. Prior recordings without the event use the existing conservative file/metadata reconciliation.
