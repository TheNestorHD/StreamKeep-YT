# Visual direction — Windows desktop

The next visual pass will use the owner's reference screenshots and icon assets. Until then, retain the existing usable UI; no large toolkit migration without evaluating stability, footprint and packaging.

## Native Windows feel
- Windows 10 and 11 support. Prefer system light/dark preference, Segoe UI, standard window controls and familiar keyboard navigation.
- Clear sidebar or navigation tabs: channels, recordings, settings, logs and about. Consistent spacing and typography, compact controls, native file dialogs and notification area.
- Normal, maximized, minimized and hidden-to-tray are distinct states. Updates must not summon a hidden window or show a notification dialog until the window becomes visible.
- Status is communicated by icon and text, not only color. Respect scaling (100–200%), high contrast, focus visibility and reduced motion.
- Prefer vector icons with a documented permissive license (MIT, BSD, Apache-2.0 or CC0 where appropriate). Check upstream license and attribution for each asset; preserve notices. Avoid copying proprietary Windows graphics or third-party brand assets without permission. Original app icon can be MIT.
- Preserve original StreamKeep creator credit (Nirlicnick) in About, README, installer and download site. Original MIT license remains; independent tools retain their own licenses.
- Use actual screenshots from local tested builds for the website, not speculative mockups.
