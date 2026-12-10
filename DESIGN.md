# StreamKeep YT — Fluent 2 dark desktop design (alpha)

Based on the owner-provided Fluent Design 2 reference (Claude Artisan catalog summary). The light reference is adapted to Windows 10/11 in dark mode. This is an original Fluent-inspired implementation, not Microsoft's WinUI library.

## Tokens

| Token | Dark value | Use |
|---|---|---|
| Background | #202020 | Window and navigation |
| Surface | #282828 | Main content |
| Card | #2D2D2D | Settings, channels, archives, statistics |
| Input | #242424 | Editable controls and log |
| Stroke | #454545 | Subtle separation |
| Control stroke | #757575 | Input and button boundaries |
| Text | #F5F5F5 | Primary copy |
| Muted | #BDBDBD | Secondary copy |
| Accent | #60CDFF | Primary action, focus, navigation |
| On accent | #10202A | Legible primary button label |
| Hover | #383838 | Neutral hover |
| Success | #6CCB9A | Completed/monitoring |
| Warning | #FCE100 | Retry and storage warnings |
| Danger | #FF99A4 | Recording/error indicators and stop action |

The palette uses neutral solid materials instead of blue-tinted dark surfaces. All ordinary text/status pairs on the primary surfaces and primary-button text are tested for at least 4.5:1 contrast; control outlines are tested for at least 3:1. These token checks do not constitute a full accessibility audit.

## Typography
- Segoe UI Variable Display / Segoe UI Variable when installed, Segoe UI fallback on Windows 10; system fallback otherwise.
- Cascadia Code / Consolas for logs.
- Desktop hierarchy: page title 26, brand 22, section title 15–20, body 13, secondary label 12. The web reference's 4rem heading is intentionally reduced for a compact desktop UI.
- Radius scale 4 / 8 / 12. Spacing 8 / 16 / 32 with smaller internal control adjustments.

## Layout and materials
- Left navigation with five real pages and visible selection; horizontal compact navigation below 768 logical layout pixels. Preserve the same internal page names for update-session restoration.
- Statistics on the channel dashboard; global start/stop, open-folder and tray controls.
- Grouped settings with persistent labels, scrollable content, explicit errors and keyboard navigation. Empty states for channels and recordings.
- Standard Windows title bar, window controls and dialogs. No fake translucent surfaces; this alpha uses solid material. Real Mica/Acrylic/Smoke, system high-contrast and reduced-motion behavior, accessibility and scaling at 100–200% require further evaluation and Windows testing. No decorative animation is added.
- Dark mode only for this increment; system/light themes and exact native WinUI controls are future work.
- Use only original or permissively licensed icon assets; no third-party graphics imported in this pass. Wait for the owner's icon references.
- Keep Nirlicnick's original creator credit, MIT license, settings and recording engine. Independent dependencies keep their own licenses.

## Validation
Local build only. Test palette contrast, responsive threshold and page restoration offline. The source and frozen GUI smoke tests visit all five pages and exercise both layout modes. Manually verify visuals, focus traversal, resizing, display scaling, tray restoration and notification behavior on Windows 10/11 before release.
