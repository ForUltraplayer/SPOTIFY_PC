<h1 align="center">Spotify-ex (SPOTIFY_PC)</h1>

<p align="center">
  <strong>Windows Spotify integration built on SpotX, Spicetify, and ivLyrics with Hangul readings and YouTube playback</strong>
</p>

<p align="center">
  <a href="https://github.com/ForUltraplayer/SPOTIFY_PC/releases/latest"><img src="https://img.shields.io/github/v/release/ForUltraplayer/SPOTIFY_PC?label=Release&color=22c55e" alt="Latest Release"></a>
  <img src="https://img.shields.io/badge/Platform-Windows%2011%20x64-0078D4" alt="Windows 11 x64">
  <img src="https://img.shields.io/badge/Stack-SpotX%20%C2%B7%20Spicetify%20%C2%B7%20ivLyrics-1DB954" alt="SpotX, Spicetify, ivLyrics">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-GPL--3.0--or--later-blue" alt="GPL-3.0-or-later License"></a>
</p>

<p align="center">
  <a href="README.md">한국어</a> · English<br>
  <a href="#highlights">Highlights</a> ·
  <a href="#installation">Installation</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="#desktop-lyrics-overlay">Overlay</a> ·
  <a href="#troubleshooting">Troubleshooting</a> ·
  <a href="#reference">Reference</a> ·
  <a href="#development">Development</a> ·
  <a href="#disclaimer">Disclaimer</a>
</p>

---

An all-in-one Windows installer that displays Korean (Hangul) pronunciation for Japanese songs inside the Spotify desktop lyrics view. It fetches readings from Haneum and Namuwiki, aligns them line by line against Spotify lyrics, and plays YouTube links alongside Spotify tracks with Android **Myspoti-ex** extension support.

Built on [SpotX](https://github.com/SpotX-Official/SpotX), [Spicetify](https://github.com/spicetify/cli), and [ivLyrics](https://github.com/ivLis-Studio/ivLyrics). Current public version: **`1.0.3`**. For the Android companion, see [SPOTIFY_ANDROID](https://github.com/ForUltraplayer/SPOTIFY_ANDROID).

> [!WARNING]
> **Unofficial hobby project**: Maintenance and updates are not guaranteed—please read the [Disclaimer](#disclaimer) first. Starting in `0.9.0`, the app was renamed to **Spotify-ex**; icons previously pinned to the taskbar or Start menu must be re-pinned from the new **Spotify-ex** shortcut.

> [!IMPORTANT]
> Launching from the regular Spotify shortcut disables Hangul pronunciation and YouTube playback. Always use the **Spotify-ex** desktop shortcut. From `0.7.11`, if Spotify's "open automatically after you log on" option is enabled, Windows startup also opens Spotify with Hangul lyrics once the shortcut has been launched at least once.

## Highlights

- **Haneum & Namuwiki line-by-line matching**: Applies fetched readings only when 85%+ of Japanese lines match. Caches matched sources for instant repeat playback, falls back by stripping `feat.`, searching lead artists, or looking up original songs for covers, and retries failed lookups up to 3 times (2 s apart).
- **Automatic pronunciation & sync control**: Converts missing lines with an on-device dictionary (off by default, following Haneum/Namuwiki conventions). Readings generated because a source site failed to respond are re-queried after 10 minutes (backing off up to 24 hours). Includes per-track lyric sync adjustment in seconds with undo.
- **YouTube links in playlists**: Play YouTube links alongside Spotify tracks, import/export playlists (including Myspoti-ex mobile lists), switch between audio streaming and video player, and share the existing playbar, ivLyrics view, and Spotify volume curve with loudness normalization.
- **Myspoti-ex extensions on PC**: Install extensions from the same store under **확장 관리** in the profile menu. Supports ISRC forwarding, WebView2 login extensions (Mornye, FLAC Bridge, etc.), Tidal-style DASH playback, WMF Progressive AAC → PCM WAV decoding, and playbar source/quality/reason diagnostics.
- **All-in-one installer & auto-update**: Bundles Python and Node so Spotify, SpotX, and Python need not be pre-installed. Checks for updates every 4 hours, rolls back on failed/interrupted installs, adds song-title copy actions, and switches helper/UI/installer text to English on non-Korean Spotify/Windows setups.

## Installation

No pre-installation of Spotify, SpotX, or Python is required.

1. Download `SpotifyHangul-1.0.3-Setup.exe` from [GitHub Releases](https://github.com/ForUltraplayer/SPOTIFY_PC/releases/tag/v1.0.3) and run it with a **plain double-click (not as administrator)**.
2. Choose an install folder (default: `%LOCALAPPDATA%\Programs\SpotifyHangul`).
3. The installer downloads the official Spotify files (~150 MB).

The EXE is not code-signed.

## Quick Start

1. Launch Spotify using the **Spotify-ex** desktop shortcut.
2. Open the **ivLyrics** view inside Spotify.
3. Enable original lyrics and Hangul pronunciation in ivLyrics settings.

Per-song source URL overrides and automatic pronunciation settings live under **한글 발음 자료** in the top-right profile menu.

## Desktop Lyrics Overlay

The desktop lyrics overlay is installed separately:

1. Download and install the modified build with playback buttons (`lyrics-plus-overlay_…_x64-setup.exe`) from [ivLyrics-overlay fork releases](https://github.com/ForUltraplayer/ivLyrics-overlay/releases/latest).
2. Enable **General > Desktop overlay** (**일반 > 데스크탑 오버레이 사용**) in ivLyrics settings.

While enabled, the overlay launches automatically when opening lyrics or clicking 「가사 열기」 on a YouTube track. The upstream overlay repository declares no license—see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for component notices.

## Troubleshooting

### Update and Uninstall

- **Automatic updates**: The shortcut checks for new versions on launch if at least 4 hours have passed since the previous check. It asks before downloading, closes Spotify, installs, and relaunches. Trigger manually via 「업데이트 확인」 in the profile menu.
- **Manual install / update**: Close Spotify and the overlay, then rerun `SpotifyHangul-1.0.3-Setup.exe` into the same folder.
- **Uninstall**: Windows Settings > Apps > Installed apps > **Spotify-ex**. Your existing Spotify install and pronunciation cache remain intact.

Spotify's own auto-update is blocked to preserve patches; Spotify client versions update through new installer releases.

### When Install or Launch Fails

- **Do not run as administrator**: Using "Run as administrator" or the Compatibility tab flag causes installation to fail at the Spicetify step. PCs where all apps run elevated (for example, with UAC disabled) may fail the same way; this is not handled yet.
- **Extensions tab stuck on "Reading…" or installs failing**: Check whether an ad blocker or security tool filters loopback (`127.0.0.1`) connections. AdGuard works enabled from `0.9.1`; for other tools, exclude `127.0.0.1` from filtering.
- **Reporting issues**: Open an [issue](https://github.com/ForUltraplayer/SPOTIFY_PC/issues). For install failures, attach `failure.txt` from the `.SpotifyHangul-update-…` folder next to your install directory (`%LOCALAPPDATA%\Programs` by default). It may include your Windows username—remove it first if preferred.

## Reference

<details>
<summary><strong>Known issues, tested environment &amp; stored data</strong></summary>

- **Tested environment**: Windows 11 x64 / Spotify 1.3.9.2055 / Spicetify 2.46.7 / ivLyrics 7.1.17
- **Pronunciation cache**: `%LOCALAPPDATA%\ivLyricsHangul\` (up to 500 songs, 30 days; kept across update/uninstall)
- **Known issues**:
  - Songs without online Hangul pronunciation will not display any.
  - Automatic pronunciation may not match how kanji are actually sung.
  - YouTube video mode cannot drop below the video player's minimum volume, so very low slider positions may sound louder than Spotify tracks.
  - Spotify or Spicetify updates can break compatibility.
  - First launch on a separate clean PC, Windows 10, Windows ARM64, and coexistence with the Store edition are untested.
- **Detailed docs (Korean)**: [YouTube links](docs/YOUTUBE_LINKS.md) · [Operations](docs/OPERATIONS.md) · [Verification](docs/VERIFICATION.md) · [Integration](docs/SPOTX_INTEGRATION.md) · [Distribution prep](docs/DISTRIBUTION_PLAN.md)

</details>

<details>
<summary><strong>Upgrading from older versions</strong></summary>

- `0.6.0`, `0.6.1`, and `0.6.3` upgrade directly without intermediate versions. The first upgrade from `0.6.3` downloads ~150 MB of official Spotify files again.
- `0.7.3` and earlier download silently every 8 hours without prompting and apply before the next launch.
- From `0.7.0`, the updater selects only GitHub releases not marked as prerelease.
- The desktop overlay bundled with `0.7.0` is removed from the install folder during update; a separately installed overlay is left untouched.

</details>

<details>
<summary><strong>Changelog (0.7.2 – 1.0.3)</strong></summary>

- `1.0.3`: Spotify 1.3.14.3042, Spicetify 2.47.0, and latest SpotX (`33feb06`); existing installs re-download and re-patch Spotify on update, and ivLyrics stays on 7.1.17
- `1.0.2`: automatic re-lookup of readings generated while Namuwiki or Haneum did not answer (after 10 minutes, up to 24 hours apart while failing); bundled yt-dlp 2026.12.12
- `1.0.1`: bundled Node.js 24.24.0, yt-dlp 2026.12.06, yt-dlp-ejs 0.9.0 and extension runner 2.4.1-hangul.6; async extension scan, 20 diagnostic reasons, hybrid settings save and immediate Hangul reading re-lookup; PatternedBlowfish runner decryption relay, dynamic codec detection and Windows Media Foundation Progressive AAC to PCM WAV decoding
- `1.0.0`: Hangul pronunciation settings save automatically (checkboxes at once, URL on Enter, blur, or close) and the Save button is removed; extension stream first-URL validation against internal addresses; fallback to mirror when the official Spotify installer download fails
- `0.9.10`: ivLyrics version cap lifted (upstream restored LGPL-2.1; this release stays on 7.1.17); extension runtime updated to Java security update 21.0.13.1+2
- `0.9.9`: better Hangul lookup—long-vowel mark (`ー`) recognition, "Title(Artist)" pages first, titles without bracketed suffixes, romanized titles (e.g. Gira Gira) matched against the artist's song list, one-time re-lookup of older automatic readings
- `0.9.8`: ivLyrics 7.1.17 (last LGPL-2.1 release) and yt-dlp 2026.11.23; later ivLyrics versions excluded due to license change
- `0.9.7`: ivLyrics 7.1.14; fixed Spotify playbar showing paused while an extension is playing
- `0.9.6`: Spotify 1.3.9.2055, latest SpotX (`d85794f`), Spicetify 2.46.7, ivLyrics 7.1.13, and Node.js 24.22.3 (existing installs re-download and re-patch Spotify on update)
- `0.9.5`: Spotify 1.3.8.620, latest SpotX (`e94afec`), and ivLyrics 7.1.6 (existing installs re-download and re-patch Spotify on update)
- `0.9.4`: fixed "The Spotify installer has an unexpected file size" after official installer replacement by falling back to a mirror verified by size, SHA-256, and Spotify signature
- `0.9.3`: fixed shuffle in mixed lists (follows Spotify shuffle, plays every song once before reshuffling; Smart Shuffle shuffles only the mixed list's own tracks with a one-time notice)
- `0.9.2`: ivLyrics 7.1.2
- `0.9.1`: fixed the Extensions tab staying on "Reading…" and extension installs failing when AdGuard or similar tools filter loopback connections
- `0.9.0`: renamed to Spotify-ex (shortcuts and Start menu recreated, old ones cleaned up; pinned icons must be re-pinned)
- `0.9.0`: English UI for Hangul settings, lyric sync, YouTube screens, helper, and installer messages when Spotify is not in Korean
- `0.8.1`: fixed Spotify going black and stopping playback after long sessions (unclosed playback-state responses leaked 120 handles/minute)
- `0.8.1`: fixed lyrics pages leaking memory and shuffle/Connect failing during YouTube playback on non-Korean Spotify
- `0.8.0`: Spotify tracks in YouTube/Spotify mixed playlists play through extensions too, forwarding each track's ISRC for better match rates
- `0.8.0`: WebView2 sign-in support for extensions requiring login (Mornye, FLAC Bridge) and Tidal-style DASH audio playback
- `0.8.0`: quality line explains why no extension played a track, plus "Search again" in playback details
- `0.8.0`: import list files exported from Myspoti-ex; fixed extension manager closing when switching tabs
- `0.7.12`: Android Myspoti (Myspoti-ex) extensions on PC via **확장 관리**, with active source/quality/picker/reason in the playbar
- `0.7.12`: fixed updates failing while Spotify is running
- `0.7.11`: auto-launch with Hangul lyrics at Windows startup when Spotify's login auto-start is enabled (after using the shortcut once)
- `0.7.11`: ivLyrics 7.0.18; suppressed ivLyrics' own ineffective update prompt
- `0.7.10`: fixed installs failing on non-Korean Windows locales
- `0.7.8`: fixed "Installation failed" on PCs with long Windows usernames
- `0.7.8`: English installer/updater UI on non-Korean Windows and immediate validation of unusable install folders (includes `0.7.7` pre-release)
- `0.7.6`: improved auto-update reliability even when the release repository URL changes
- `0.7.5`: applied YouTube loudness normalization to audio mode so it matches Spotify tracks
- `0.7.5`: aligned volume slider curve between YouTube audio/video and Spotify tracks
- `0.7.5`: shared volume level across Spotify tracks and YouTube links
- `0.7.4`: prompt before updating, show download progress, install, and relaunch
- `0.7.4`: show installed version and manual update check in the profile menu
- `0.7.4`: auto-launch the installed desktop overlay when opening lyrics or 「가사 열기」 on YouTube tracks while **Desktop overlay** is on
- `0.7.3`: launch cleanly without helper errors on double-launch or right after install
- `0.7.3`: removed PowerShell window flash on launch and sped up Spotify startup
- `0.7.3`: fixed "Failed to fetch" and YouTube module load failures with network filters such as AdGuard
- `0.7.3`: fixed missing thumbnails for YouTube video IDs containing "ad"
- `0.7.2`: fixed first YouTube audio playback failure (waits for playable stream URL, retries once on failure)
- `0.7.2`: aligned automatic pronunciation with Haneum/Namuwiki conventions (long vowels dropped, sokuon as `ㅅ`)

</details>

## Development

<details>
<summary><strong>Tests, build &amp; project layout</strong></summary>

Requires Python and Node.js.

```powershell
python -m pip install --target vendor -r requirements.txt
python -m unittest discover -s . -p "test_*.py"
node --test (Get-ChildItem test_*.cjs).Name
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/test_installer.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/test_bootstrap.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/test_auto_update.ps1
```

From `0.7.2`, the installer no longer bundles the desktop overlay and builds from the repository plus public downloads alone. Use a fresh candidate directory under `work/`:

```powershell
python scripts/build_spotx_adapter.py
python scripts/fetch_distribution_inputs.py
npm ci --ignore-scripts --prefix tests/ui
python scripts/check_compatibility.py
python scripts/prepare_release.py --output-dir work/release-candidates/candidate-1
python scripts/build_installer.py --output-dir work/release-candidates/candidate-1
```

| Path | Role |
|---|---|
| `bridge.py` | Local helper (source lookup, matching) |
| `phonetics.py` | Automatic pronunciation |
| `hangul-lyrics.js` | Spicetify extension |
| `start.ps1`, `stop.ps1` | Start / stop |
| `installer/` | NSIS installer |
| `scripts/` | Release and build scripts |
| `overlay/` | Independent WPF prototype source (excluded from product) |

See [docs/RELEASE.md](docs/RELEASE.md) for the release workflow and [docs/DEPENDENCIES.md](docs/DEPENDENCIES.md) for `components.json` versioning, digests, and ivLyrics maintenance (Korean).

</details>

## Disclaimer

- This is an unofficial hobby project, provided as is without any warranty. Maintenance, updates, and issue replies happen when time allows and may stop without notice. Spotify changes can break features at any time.
- This project is not affiliated with, endorsed by, or sponsored by Spotify AB. Spotify is a trademark of Spotify AB.
- The installer applies SpotX patches to the official Spotify client and blocks its automatic updates. Modifying the client and blocking ads may violate the [Spotify Terms of Use](https://www.spotify.com/us/legal/end-user-agreement/), and Spotify may restrict accounts that do so. Use it at your own risk.
- Lyrics and Hangul readings belong to their respective rights holders. This project does not distribute lyrics; they are only looked up and cached on your own PC.
- YouTube playback is subject to the YouTube Terms of Service.
- Parts will be taken down upon request from a rights holder. Please reach out via [Issues](https://github.com/ForUltraplayer/SPOTIFY_PC/issues).

## Credits and License

Built on [SpotX](https://github.com/SpotX-Official/SpotX), [Spicetify](https://github.com/spicetify/cli), and [ivLyrics](https://github.com/ivLis-Studio/ivLyrics). Original code in this repository is licensed under [GPL-3.0-or-later](LICENSE). See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for bundled components. This does not grant any right to redistribute lyrics.
