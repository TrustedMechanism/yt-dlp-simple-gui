# YT-DLP Simple GUI

An accessible and simple front end for yt-dlp. It provides a clean, minimal window for downloading YouTube videos and audio with no command line required. All dependencies are detected and downloaded automatically on first run.

## Features

- Paste any YouTube link and download it as Audio (MP3) or Video (MP4)
- Automatic download of yt-dlp and FFmpeg on first run
- yt-dlp is kept up to date: when YouTube returns a 404 error the app detects that the bundled yt-dlp is out of date, downloads the latest release from GitHub, and retries the download automatically
- Download errors are reported honestly, with the actual yt-dlp output shown instead of a false success message
- Stop button to cancel a download in progress
- Clear button to reset the link field
- Open Folder button to jump straight to the output directory
- Settings menu to move the app and its workspace to any location on the computer, with verified copy, old folder cleanup, desktop shortcut updates, and an automatic restart
- Desktop shortcut with a custom application icon on both Windows and Linux
- Output is organized into separate audio and video folders

## Dependencies

The app requires two external tools, both of which it downloads and manages automatically:

- **yt-dlp** - the download engine, fetched from the official GitHub releases page (latest version)
- **FFmpeg** - used for audio extraction and video merging, fetched from the BtbN FFmpeg-Builds releases

Nothing needs to be installed by hand. On first run the app creates its workspace, downloads the correct binary for the operating system, and extracts FFmpeg. It also verifies that the existing yt-dlp binary works, and replaces it with the latest release if it is broken or outdated.

Python 3 with tkinter is required (standard on most Linux distributions and included with the official Python installer for Windows).

## Installation

There is no installer. To install:

1. Install Python 3 if it is not already present.
2. Download `YoutubeDownloader.py` and `yt-dlp-gui.ico` into the same folder.
3. Run the script once. On first run the app installs itself: it copies the script and icon into a new folder on the Desktop called `yt-dlp-GUI`, removes the original script copy, downloads yt-dlp and FFmpeg into that folder, creates the output directories, and creates a desktop shortcut with the application icon.

After the first run, everything lives inside the `yt-dlp-GUI` folder on the Desktop.

## Running

- **Windows:** double-click the "YouTube Downloader" shortcut on the Desktop, or run `pythonw YoutubeDownloader.py` from the workspace folder.
- **Linux:** double-click the "YouTube Download GUI" desktop entry, or run `python3 YoutubeDownloader.py` from the workspace folder.

To download, paste a link (or click Paste), choose Audio or Video, and click Download. The output folder opens automatically when the download finishes.

## Moving the app

Open the settings menu (gear icon, bottom right) and choose a new location. The app creates a new folder named after the current workspace inside the chosen location, copies everything there, verifies the copy, removes the old folder, updates the desktop shortcut, and restarts from the new location. Files already present in the chosen location are left untouched.

## Cross-platform support

The app runs on Windows and Linux and adapts automatically:

- Downloads the correct yt-dlp binary (`yt-dlp.exe` on Windows, `yt-dlp_linux` on Linux) and the correct FFmpeg archive (zip on Windows, tar.xz on Linux)
- Creates the appropriate desktop shortcut type: a `.lnk` shortcut with icon on Windows (created via PowerShell, with a `.bat` fallback) and a `.desktop` entry with icon on Linux
- Opens output folders with the native file manager on each platform
- Handles file permissions on Linux automatically

## Output locations

Downloads are saved to:

- `yt-dlp-GUI/output/audio` for MP3 files
- `yt-dlp-GUI/output/video` for MP4 files

## Notes

- The app is only a front end. Downloads are subject to YouTube's terms of service and the copyright of the content.
- If the workspace is moved or renamed manually, run the script from its new folder; the app treats the folder it lives in as its workspace.