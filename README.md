# ⚡ ADM Pro — Advanced Download Manager Pro

A powerful, modern download manager for Windows with a **built-in web browser**, media sniffing, and multi-site video downloader support. Built with Python + PyQt5 + Qt WebEngine.

**Repository:** [https://github.com/thehunterk51-cell/adm_pro](https://github.com/thehunterk51-cell/adm_pro)
**Latest release:** [v1.2](https://github.com/thehunterk51-cell/adm_pro/releases)

---

## ✨ Features

### Downloads
- **Multi-connection downloads** — files are split into segments and downloaded in parallel for maximum speed, with resume support
- **Global speed limiter** — cap your download speed from the settings
- **Smart auto-categorization** — downloads are sorted into folders (Videos / Audio / Documents / ...)
- **Clipboard monitoring** — the app detects download links you copy anywhere and offers to start the download with a single click
- **Download scheduler** — define an active time window; downloads pause automatically outside it
- **Task persistence** — active tasks survive app restarts and resume where they stopped
- **Proxy support** (HTTP / SOCKS5) and an **SSL verification toggle**

### Built-in Web Browser (Qt WebEngine)
- **Ad blocker** — powered by uBlock Origin filter lists, auto-updated in the background
- **Link & media sniffer** — every download detected in the browser is captured in the Sniffer page
- **Floating "Download Video" badge** — an IDM-style button appears over any playing video; click it to download the video directly (direct links, HLS/DASH manifests, or page URLs handled automatically via yt-dlp)

### Video Downloaders
| Site | Page | Engine |
|------|------|--------|
| YouTube | YouTube Downloader (qualities + MP3) | y2mate |
| OK.RU / Odnoklassniki | OK.RU Downloader (all formats + MP3) | yt-dlp |
| VK Video / vkvideo.ru / vk.com | VK Downloader (all formats + MP3) | yt-dlp |

### UI & Extras
- **"Aurora" theme** — modern dark interface with vibrant gradients and glowing accents (v1.2 redesign)
- System tray: minimize to tray, quick open from tray menu
- Bilingual installer (English / Arabic)

---

## 📥 Installation

1. Download the latest installer from the **[Releases page](https://github.com/thehunterk51-cell/adm_pro/releases)**.
2. Run `ADM_Pro_Setup_v1.2.exe` (admin rights are required) and follow the wizard.
3. Launch **Advanced Download Manager Pro** from the Start Menu or desktop shortcut.

> **ffmpeg:** required for audio/video processing (MP3 conversion, merged streams). The app checks for it on startup and shows a warning with a download link if it is missing: <https://ffmpeg.org/download.html>

---

## 🐍 Run from Source

```bash
git clone https://github.com/thehunterk51-cell/adm_pro.git
cd adm_pro
pip install -r requirements.txt
python adm_pro.py
```

Missing dependencies are installed automatically on first launch.

**Requirements:**
- Windows 10/11 (64-bit)
- Python 3.8+
- ffmpeg (for media processing)

---

## 🔨 Build from Source

**Executable (PyInstaller):**

```bash
python -m PyInstaller --noconfirm adm_pro.spec
# Output: dist\ADM_Pro\ADM_Pro.exe
```

**Installer (Inno Setup 6):**

```bash
"C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer.iss
# Output: ADM_Pro_Setup_v1.2.exe
```

---

## 🚀 Usage Tips

- Paste any URL into the **Downloads** page URL bar — media sites (YouTube, VK, OK.RU, etc.) are detected automatically and handled by yt-dlp.
- While browsing in the built-in browser, a **floating badge** appears over any playing video — click it to download the video without leaving the page.
- Use the **Sniffer** page to review all links and media detected while browsing, then download or copy them.
- Configure proxy, speed limit, schedule, and folder categorization in **Settings**.

---

## 📜 Changelog

### v1.2 (2026-08-28)
**New:**
- VK Video downloader page — supports `vkvideo.ru`, `vk.com` and `vk.ru` links (same engine as OK.RU, yt-dlp based)
- IDM-style floating **"Download Video"** badge over playing videos in the built-in browser

**Improved:**
- Full UI redesign — **"Aurora" theme**: vibrant cyan → indigo → violet → pink gradients, glowing cards, refined sidebar, tables and buttons
- Reliable in-page script injection via **QWebEngineScript** — the video badge now works on every page, including Trusted-Types CSP sites and SPA navigations
- World-agnostic download bridge (DOM attribute channel) — click events are never lost

**Fixed:**
- Video badge not appearing over YouTube videos (Trusted Types `innerHTML` rejection + unreliable injection)

### v1.1 (2026-08-27)
- Initial public release
- Multi-connection downloads, built-in browser with ad blocker & sniffer
- YouTube and OK.RU downloader pages
- Download scheduler, proxy support, speed limiter, tray integration
- Clipboard link monitoring

---

## 🙏 Acknowledgements

- [yt-dlp](https://github.com/yt-dlp/yt-dlp) — video format extraction engine
- [uBlock Origin](https://github.com/gorhill/uBlock) — ad-blocking filter lists
- [PyQt5](https://www.riverbankcomputing.com/software/pyqt/) / Qt WebEngine — desktop UI framework
- [PyInstaller](https://pyinstaller.org/) & [Inno Setup](https://jrsoftware.org/isinfo.php) — packaging tools

---

**Made by THE_HUNTER** · Built with ❤️ and Python
