import os
import re
import sys
import json
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import platform
import urllib.request
import shutil
import zipfile
import tarfile
import tempfile

# ---------------------------------------------------------------------------
# Simple gray theme palette
# ---------------------------------------------------------------------------
BG          = "#e4e4e7"   # window background (neutral gray)
CARD        = "#e4e4e7"   # panel background (same gray, flat look)
CARD_BORDER = "#d4d4d8"   # subtle divider
INPUT_BG    = "#ffffff"   # entry background
FG          = "#27272a"   # primary text
FG_MUTED    = "#71717a"   # secondary text
ACCENT      = "#dc2626"   # download button red
ACCENT_HOV  = "#b91c1c"
BLUE        = "#2563eb"   # focus / info accent
BLUE_HOV    = "#1d4ed8"
GREEN       = "#16a34a"
GREEN_HOV   = "#15803d"
GRAY        = "#d4d4d8"   # secondary buttons
GRAY_HOV    = "#a1a1aa"
DISABLED_BG = "#e4e4e7"
DISABLED_FG = "#a1a1aa"

UI_FONT = "Segoe UI" if platform.system().lower() == "windows" else "DejaVu Sans"

GITHUB_LATEST_RELEASE_API = "https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest"


class FlatButton(tk.Button):
    """Flat modern button with hover effect."""

    def __init__(self, master, text, command=None, bg=GRAY, hover=GRAY_HOV,
                 fg=FG, font=None, width=None, **kw):
        kw.setdefault("highlightthickness", 0)
        kw.setdefault("padx", 22)
        kw.setdefault("pady", 10)
        super().__init__(
            master, text=text, command=command, cursor="hand2",
            bg=bg, fg=fg, activebackground=hover, activeforeground=fg,
            relief="flat", bd=0,
            font=font or (UI_FONT, 11),
            width=width,
            **kw,
        )
        self._bg = bg
        self._hover = hover
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

    def _on_enter(self, _):
        if self["state"] == "normal":
            self.configure(bg=self._hover)

    def _on_leave(self, _):
        self.configure(bg=self._bg)

    def set_enabled(self, enabled):
        self.configure(state="normal" if enabled else "disabled")
        self.configure(bg=self._bg if enabled else DISABLED_BG,
                       fg=FG if enabled else DISABLED_FG)


class YTDownApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("YouTube Downloader")
        self.geometry("560x380")
        self.resizable(False, False)
        self.configure(bg=BG)

        # Platform detection
        self.is_windows = platform.system().lower() == "windows"
        self.yt_dlp_filename = "yt-dlp.exe" if self.is_windows else "yt-dlp_linux"
        self.github_asset_name = self.yt_dlp_filename  # asset name on GitHub releases

        # FFmpeg setup
        self.ffmpeg_url_win = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip"
        self.ffmpeg_url_linux = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-linux64-gpl.tar.xz"

        # Workspace resolution: default is Desktop/yt-dlp-GUI, but if this
        # script already lives inside an installed workspace (the yt-dlp
        # binary sits beside it), its own folder is the workspace.
        home_dir = os.path.expanduser("~")
        desktop_dir = os.path.join(home_dir, "Desktop")
        default_dir = os.path.join(desktop_dir, "yt-dlp-GUI")
        script_dir = os.path.dirname(os.path.abspath(__file__))
        if script_dir != default_dir and os.path.exists(os.path.join(script_dir, self.yt_dlp_filename)):
            self.base_dir = script_dir
        else:
            self.base_dir = default_dir
        os.makedirs(self.base_dir, exist_ok=True)

        self.yt_dlp_path = os.path.join(self.base_dir, self.yt_dlp_filename)

        # FFmpeg paths
        self.ffmpeg_bin_dir = os.path.join(self.base_dir, "ffmpeg_bin")
        self.ffmpeg_exe_name = "ffmpeg.exe" if self.is_windows else "ffmpeg"
        self.ffmpeg_path = os.path.join(self.ffmpeg_bin_dir, self.ffmpeg_exe_name)
        self.ffprobe_path = os.path.join(self.ffmpeg_bin_dir, "ffprobe.exe" if self.is_windows else "ffprobe")

        self.ico_src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "yt-dlp-gui.ico")
        self.ico_path = os.path.join(self.base_dir, "yt-dlp-gui.ico")

        self.process = None

        self.setup_ui()
        self._apply_window_icon()
        self.ensure_yt_dlp()
        self.ensure_ffmpeg()
        self.create_output_dirs()
        self._move_self_to_base_dir()
        self.create_shortcuts()

    # ------------------------------------------------------------------
    # Icon handling
    # ------------------------------------------------------------------
    def _apply_window_icon(self):
        """Use the .ico file for the window icon and copy it beside the app."""
        try:
            if os.path.exists(self.ico_src) and os.path.abspath(self.ico_src) != os.path.abspath(self.ico_path):
                shutil.copy2(self.ico_src, self.ico_path)
            if self.is_windows and os.path.exists(self.ico_path):
                self.iconbitmap(self.ico_path)
        except Exception as e:
            print(f"Note: could not apply icon: {e}")

    def _copy_icon(self):
        """Make sure the .ico lives next to the script for shortcut use."""
        try:
            if os.path.exists(self.ico_src) and os.path.abspath(self.ico_src) != self.ico_path:
                shutil.copy2(self.ico_src, self.ico_path)
        except Exception as e:
            print(f"Note: could not copy icon: {e}")

    # ------------------------------------------------------------------
    # Self-move & shortcuts
    # ------------------------------------------------------------------
    def _move_self_to_base_dir(self):
        """Copies the script AND its .ico to the workspace folder, removes the original script."""
        src = os.path.abspath(__file__)
        dst = os.path.join(self.base_dir, os.path.basename(__file__))
        if os.path.abspath(src) == os.path.abspath(dst):
            self._copy_icon()
            return
        try:
            self._copy_icon()          # copy the .ico to the workspace
            shutil.copy2(src, dst)     # copy the .py to the workspace
            os.remove(src)             # remove the original script
            self.after(0, lambda: messagebox.showinfo("Application Moved",
                f"This script has been moved to:\n{self.base_dir}\n\nYou can now safely run the copy in that folder."))
        except Exception as e:
            print(f"Note: Could not delete original script: {e}")
            self.after(0, lambda: messagebox.showwarning("Move Incomplete",
                f"Script copied to:\n{self.base_dir}\n\nThe original file could not be deleted due to permissions.\n\nYou can manually delete it."))

    def create_shortcuts(self):
        """Creates platform-specific desktop shortcuts using the .ico icon."""
        desktop = os.path.join(os.path.expanduser("~"), "Desktop")
        script_name = os.path.basename(__file__)
        script_path = os.path.join(self.base_dir, script_name)

        if self.is_windows:
            self._create_windows_shortcut(desktop, script_path)
        else:
            self._create_linux_shortcut(desktop, script_path)

    def _create_windows_shortcut(self, desktop, script_path):
        """Creates a real .lnk shortcut with the .ico as its icon (PowerShell)."""
        lnk_path = os.path.join(desktop, "YouTube Downloader.lnk")
        ps_script = (
            f"$ws = New-Object -ComObject WScript.Shell; "
            f"$sc = $ws.CreateShortcut('{lnk_path}'); "
            f"$sc.TargetPath = 'pythonw.exe'; "
            f"$sc.Arguments = '\"{script_path}\"'; "
            f"$sc.WorkingDirectory = '{self.base_dir}'; "
            f"$sc.IconLocation = '{self.ico_path}'; "
            f"$sc.Description = 'YouTube Downloader'; "
            f"$sc.Save()"
        )
        try:
            subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_script],
                check=True, capture_output=True, timeout=30,
            )
            self._set_status("Windows shortcut created.", GREEN)
        except Exception:
            # Fallback: plain .bat (no icon support)
            bat_path = os.path.join(desktop, "YouTubeDownloader.bat")
            bat_content = f"@echo off\nstart pythonw \"{script_path}\"\n"
            try:
                with open(bat_path, "w") as f:
                    f.write(bat_content)
                self._set_status("Windows shortcut created (.bat fallback, no icon).", GREEN)
            except Exception as e:
                self._set_status(f"Shortcut creation warning: {e}", "#f59e0b")

    def _create_linux_shortcut(self, desktop, script_path):
        shortcut_path = os.path.join(desktop, "YouTubeDownloader.desktop")
        content = f"""[Desktop Entry]
Version=1.0
Type=Application
Name=YouTube Downloader
Comment=Download YouTube videos and audio
Exec=python3 "{script_path}"
Icon={self.ico_path}
Terminal=false
StartupNotify=false
Categories=AudioVideo;Network;
"""
        try:
            with open(shortcut_path, "w") as f:
                f.write(content)
            os.chmod(shortcut_path, 0o755)
            self._set_status("Linux shortcut created.", GREEN)
        except Exception as e:
            self._set_status(f"Shortcut creation warning: {e}", "#f59e0b")

    # ------------------------------------------------------------------
    # yt-dlp management
    # ------------------------------------------------------------------
    def _fetch_latest_release(self):
        """Poll GitHub for the latest yt-dlp release metadata."""
        req = urllib.request.Request(
            GITHUB_LATEST_RELEASE_API,
            headers={"User-Agent": "yt-dlp-gui-updater",
                     "Accept": "application/vnd.github+json"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def download_latest_yt_dlp(self):
        """Download the newest yt-dlp release binary and replace the local one."""
        self._set_status("Polling GitHub for latest yt-dlp release...", BLUE)
        release = self._fetch_latest_release()
        version = release.get("tag_name", "latest")
        asset_url = None
        for asset in release.get("assets", []):
            if asset.get("name") == self.github_asset_name:
                asset_url = asset.get("browser_download_url")
                break
        if not asset_url:
            raise Exception(f"Asset '{self.github_asset_name}' not found in release {version}.")

        tmp_path = self.yt_dlp_path + ".tmp"
        urllib.request.urlretrieve(asset_url, tmp_path)
        if not self.is_windows:
            os.chmod(tmp_path, 0o755)
        os.replace(tmp_path, self.yt_dlp_path)
        self._set_status(f"yt-dlp updated to {version}.", GREEN)
        return version

    def _check_yt_dlp_health(self):
        """Run yt-dlp --version to check for errors; returns (ok, message)."""
        if not os.path.exists(self.yt_dlp_path):
            return False, "yt-dlp binary is missing."
        try:
            result = subprocess.run(
                [self.yt_dlp_path, "--version"],
                capture_output=True, text=True, timeout=30,
            )
            if result.returncode != 0:
                err = (result.stderr or result.stdout or "").strip()
                return False, f"yt-dlp reported an error: {err[:200]}"
            return True, result.stdout.strip()
        except Exception as e:
            return False, f"Could not run yt-dlp: {e}"

    def ensure_yt_dlp(self):
        """Ensure a working, up-to-date yt-dlp binary exists."""
        if os.path.exists(self.yt_dlp_path):
            ok, msg = self._check_yt_dlp_health()
            if ok:
                self._set_status(f"yt-dlp ready ({msg}).", GREEN)
                return
            # Binary exists but is broken/out of date -> update it.
            self._set_status("yt-dlp check failed, updating from latest release...", BLUE)
        else:
            self._set_status("Downloading latest yt-dlp...", BLUE)

        self.download_btn.set_enabled(False)

        def _do_update():
            try:
                version = self.download_latest_yt_dlp()
                self.after(0, lambda: self._set_status(f"yt-dlp ready ({version}).", GREEN))
            except Exception as e:
                err = str(e)
                self.after(0, lambda: self._set_status(f"yt-dlp download failed: {err}", "#ef4444"))
            finally:
                self.after(0, lambda: self.download_btn.set_enabled(True))

        threading.Thread(target=_do_update, daemon=True).start()

    # ------------------------------------------------------------------
    # FFmpeg management
    # ------------------------------------------------------------------
    def ensure_ffmpeg(self):
        """Downloads and extracts only ffmpeg and ffprobe if not present."""
        if os.path.exists(self.ffmpeg_path):
            return

        url = self.ffmpeg_url_win if self.is_windows else self.ffmpeg_url_linux
        self._set_status("Downloading FFmpeg tools...", BLUE)
        self.download_btn.set_enabled(False)

        def _do_download():
            try:
                with tempfile.TemporaryDirectory() as tmpdir:
                    archive_path = os.path.join(tmpdir, "ffmpeg_archive")
                    urllib.request.urlretrieve(url, archive_path)

                    if self.is_windows:
                        with zipfile.ZipFile(archive_path, 'r') as zip_ref:
                            zip_ref.extractall(tmpdir)
                    else:
                        with tarfile.open(archive_path, 'r:xz') as tar_ref:
                            tar_ref.extractall(tmpdir)

                    found_bin = False
                    for root, dirs, files in os.walk(tmpdir):
                        if "bin" in dirs:
                            bin_path = os.path.join(root, "bin")
                            if os.path.exists(os.path.join(bin_path, self.ffmpeg_exe_name)):
                                os.makedirs(self.ffmpeg_bin_dir, exist_ok=True)
                                needed_files = [self.ffmpeg_exe_name,
                                                "ffprobe.exe" if self.is_windows else "ffprobe"]
                                for needed in needed_files:
                                    source_file = os.path.join(bin_path, needed)
                                    if os.path.exists(source_file):
                                        shutil.copy2(source_file, self.ffmpeg_bin_dir)
                                found_bin = True
                                break

                    if not found_bin:
                        raise Exception("Could not locate FFmpeg binaries in the archive.")

                    if not self.is_windows:
                        os.chmod(self.ffmpeg_path, 0o755)
                        if os.path.exists(self.ffprobe_path):
                            os.chmod(self.ffprobe_path, 0o755)

                self.after(0, lambda: self._set_status("FFmpeg tools ready.", GREEN))
            except Exception as e:
                err = str(e)
                self.after(0, lambda: self._set_status(f"FFmpeg setup failed: {err}", "#ef4444"))
            finally:
                self.after(0, lambda: self.download_btn.set_enabled(True))

        threading.Thread(target=_do_download, daemon=True).start()

    def create_output_dirs(self):
        """Creates the required folder structure."""
        os.makedirs(os.path.join(self.base_dir, "output", "audio"), exist_ok=True)
        os.makedirs(os.path.join(self.base_dir, "output", "video"), exist_ok=True)

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------
    def setup_ui(self):
        self.configure(bg=BG)

        root = tk.Frame(self, bg=BG, padx=32, pady=26)
        root.pack(fill="both", expand=True)

        # ---- Title ----
        tk.Label(root, text="YouTube Downloader",
                 font=(UI_FONT, 18, "bold"), fg=FG, bg=BG).pack(anchor="w")
        tk.Label(root, text="Paste a link and download audio or video.",
                 font=(UI_FONT, 10), fg=FG_MUTED, bg=BG).pack(anchor="w", pady=(2, 20))

        # ---- Link input ----
        link_row = tk.Frame(root, bg=BG)
        link_row.pack(fill="x", pady=(0, 16))
        link_row.grid_columnconfigure(0, weight=1)

        self.link_var = tk.StringVar()
        self.link_entry = tk.Entry(link_row, textvariable=self.link_var,
                                   bg=INPUT_BG, fg=FG, insertbackground=FG,
                                   relief="flat", font=(UI_FONT, 11),
                                   highlightthickness=1,
                                   highlightbackground=CARD_BORDER,
                                   highlightcolor=BLUE)
        self.link_entry.grid(row=0, column=0, sticky="ew", ipady=8, padx=(0, 10))

        self.paste_btn = FlatButton(link_row, text="Paste",
                                    command=self.paste_clipboard,
                                    bg=GRAY, hover=GRAY_HOV, fg=FG, width=8)
        self.paste_btn.grid(row=0, column=1)

        # ---- Format ----
        self.mode_var = tk.StringVar(value="audio")
        radio_kw = dict(variable=self.mode_var, bg=BG, fg=FG,
                        activebackground=BG, activeforeground=FG,
                        selectcolor=INPUT_BG, highlightthickness=0,
                        font=(UI_FONT, 11), cursor="hand2")
        fmt_row = tk.Frame(root, bg=BG)
        fmt_row.pack(fill="x", pady=(0, 22))
        tk.Radiobutton(fmt_row, text="Audio (MP3)", value="audio", **radio_kw).pack(side="left", padx=(0, 20))
        tk.Radiobutton(fmt_row, text="Video (MP4)", value="video", **radio_kw).pack(side="left")

        # ---- Actions: four equal-width buttons ----
        btn_row = tk.Frame(root, bg=BG)
        btn_row.pack(fill="x")
        for i in range(4):
            btn_row.grid_columnconfigure(i, weight=1, uniform="btn")

        btn_kw = dict(font=(UI_FONT, 11, "bold"), padx=8, pady=11)

        self.download_btn = FlatButton(btn_row, text="Download",
                                      command=self.start_download,
                                      bg=ACCENT, hover=ACCENT_HOV, fg="white", **btn_kw)
        self.download_btn.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self.stop_btn = FlatButton(btn_row, text="Stop",
                                  command=self.stop_download,
                                  bg="#52525b", hover="#3f3f46", fg="white", **btn_kw)
        self.stop_btn.grid(row=0, column=1, sticky="ew", padx=(0, 8))
        self.stop_btn.set_enabled(False)

        self.clear_btn = FlatButton(btn_row, text="Clear",
                                   command=self.clear_link,
                                   bg="#ffffff", hover="#e4e4e7", fg=FG,
                                   highlightthickness=1,
                                   highlightbackground=CARD_BORDER,
                                   highlightcolor=BLUE, **btn_kw)
        self.clear_btn.grid(row=0, column=2, sticky="ew", padx=(0, 8))

        open_btn = FlatButton(btn_row, text="Open Folder",
                             command=lambda: self._open_folder(
                                 os.path.join(self.base_dir, "output", self.mode_var.get())),
                             bg=BLUE, hover=BLUE_HOV, fg="white", **btn_kw)
        open_btn.grid(row=0, column=3, sticky="ew")

        # ---- Status row (status left, settings cog bottom right) ----
        status_row = tk.Frame(root, bg=BG)
        status_row.pack(fill="x", pady=(18, 0))

        self.status_label = tk.Label(status_row, text="Ready",
                                     font=(UI_FONT, 10), fg=FG_MUTED, bg=BG)
        self.status_label.pack(side="left")

        self.settings_btn = FlatButton(status_row, text="\u2699",
                                       command=self._open_settings,
                                       bg=GRAY, hover=GRAY_HOV, fg=FG,
                                       font=(UI_FONT, 13), padx=10, pady=4)
        self.settings_btn.pack(side="right")

        style = ttk.Style()
        style.theme_use("clam")

    def _set_status(self, text, color=FG_MUTED):
        """Thread-safe status update."""
        self.after(0, lambda: self.status_label.configure(text=text, fg=color))

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def paste_clipboard(self):
        try:
            text = self.clipboard_get()
            self.link_var.set(text)
        except tk.TclError:
            messagebox.showwarning("Clipboard", "Clipboard is empty or inaccessible.")

    def clear_link(self):
        """Clear the link field."""
        self.link_var.set("")
        self.link_entry.focus_set()

    # ------------------------------------------------------------------
    # Settings: move workspace
    # ------------------------------------------------------------------
    def _open_settings(self):
        """Settings popup allowing the user to change the app/workspace location."""
        win = tk.Toplevel(self)
        win.title("Settings")
        win.configure(bg=BG)
        win.resizable(False, False)
        win.transient(self)

        tk.Label(win, text="App & Workspace Location",
                 font=(UI_FONT, 13, "bold"), fg=FG, bg=BG).pack(
            anchor="w", padx=20, pady=(18, 4))
        tk.Label(win,
                 text="A new folder named like the current workspace will be created "
                      "inside the chosen location. Everything is copied there, verified, "
                      "the old folder removed, the desktop shortcuts updated, and the app "
                      "restarted from the new location. Existing files in the chosen "
                      "location are left untouched.",
                 font=(UI_FONT, 10), fg=FG_MUTED, bg=BG,
                 wraplength=400, justify="left").pack(anchor="w", padx=20, pady=(0, 14))

        row = tk.Frame(win, bg=BG)
        row.pack(fill="x", padx=20, pady=(0, 16))
        row.grid_columnconfigure(0, weight=1)

        self.settings_path_var = tk.StringVar(value=self.base_dir)
        entry = tk.Entry(row, textvariable=self.settings_path_var,
                         bg=INPUT_BG, fg=FG, insertbackground=FG,
                         relief="flat", font=(UI_FONT, 10),
                         highlightthickness=1,
                         highlightbackground=CARD_BORDER,
                         highlightcolor=BLUE)
        entry.grid(row=0, column=0, sticky="ew", ipady=6, padx=(0, 8))

        browse_btn = FlatButton(row, text="Browse...",
                                command=self._browse_new_location,
                                bg=GRAY, hover=GRAY_HOV, fg=FG, width=9)
        browse_btn.grid(row=0, column=1)

        btn_row = tk.Frame(win, bg=BG)
        btn_row.pack(anchor="e", padx=20, pady=(0, 18))

        cancel_btn = FlatButton(btn_row, text="Cancel",
                                command=win.destroy,
                                bg=GRAY, hover=GRAY_HOV, fg=FG, width=9)
        cancel_btn.pack(side="left", padx=(0, 8))

        move_btn = FlatButton(btn_row, text="Move & Restart",
                              command=lambda: self._start_migration(win, self.settings_path_var.get()),
                              bg=BLUE, hover=BLUE_HOV, fg="white", width=13)
        move_btn.pack(side="left")

    def _browse_new_location(self):
        chosen = filedialog.askdirectory(title="Choose new workspace location",
                                         initialdir=os.path.expanduser("~"))
        if chosen:
            self.settings_path_var.set(chosen)

    def _start_migration(self, win, new_dir):
        chosen = os.path.abspath(new_dir.strip())
        cur = os.path.abspath(self.base_dir)

        if not chosen:
            messagebox.showwarning("Settings", "Please choose a location.", parent=win)
            return

        # The workspace becomes a NEW folder inside the chosen location,
        # named after the current workspace folder (e.g. <chosen>/yt-dlp-GUI).
        target = os.path.join(chosen, os.path.basename(cur))

        if target == cur:
            messagebox.showwarning("Settings", "That is already the current workspace.", parent=win)
            return
        if target.startswith(cur + os.sep):
            messagebox.showwarning("Settings",
                                   "The new location cannot be inside the current workspace.",
                                   parent=win)
            return

        win.destroy()
        self._set_status("Moving workspace...", BLUE)
        threading.Thread(target=self._migrate_workspace,
                         args=(target,), daemon=True).start()

    @staticmethod
    def _tree_manifest(root):
        """Map of relative path -> file size for everything under root."""
        manifest = {}
        for base, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for name in files:
                path = os.path.join(base, name)
                try:
                    manifest[os.path.relpath(path, root)] = os.path.getsize(path)
                except OSError:
                    pass
        return manifest

    def _migrate_workspace(self, target):
        """Mirror the workspace into a new folder, verify, remove the old one, restart."""
        try:
            os.makedirs(target, exist_ok=True)
            shutil.copytree(self.base_dir, target, dirs_exist_ok=True)

            # Verify the mirror: every workspace file must exist in the new
            # folder with a matching size. Extra files already present in the
            # chosen location are ignored (they are left untouched).
            old_manifest = self._tree_manifest(self.base_dir)
            new_manifest = self._tree_manifest(target)
            missing = [name for name, size in old_manifest.items()
                       if new_manifest.get(name) != size]
            if missing:
                raise Exception("Verification failed: these files were not copied correctly: "
                                + ", ".join(missing[:5]))

            # Move verified -> remove the old workspace
            old_removed = True
            try:
                shutil.rmtree(self.base_dir)
            except Exception as e:
                old_removed = False
                print(f"Note: could not remove old workspace: {e}")

            new_script = os.path.join(target, os.path.basename(__file__))
            self.after(0, lambda: self._post_migration_popup(target, new_script, old_removed))
        except Exception as e:
            err = str(e)
            self.after(0, lambda: self._migration_failed(err))

    def _migration_failed(self, error):
        self._set_status("Move failed.", "#ef4444")
        messagebox.showerror("Move Failed", f"The workspace could not be moved:\n\n{error}")

    def _update_desktop_shortcuts(self, new_dir, new_script):
        """Rewrite the desktop shortcut entries to point at the new workspace."""
        desktop = os.path.join(os.path.expanduser("~"), "Desktop")
        saved_base, saved_ico = self.base_dir, self.ico_path
        try:
            self.base_dir = new_dir
            self.ico_path = os.path.join(new_dir, os.path.basename(saved_ico))
            if self.is_windows:
                self._create_windows_shortcut(desktop, new_script)
            else:
                self._create_linux_shortcut(desktop, new_script)
        except Exception as e:
            print(f"Note: could not update desktop shortcuts: {e}")
        finally:
            self.base_dir, self.ico_path = saved_base, saved_ico

    def _post_migration_popup(self, new_dir, new_script, old_removed):
        # Point the desktop shortcut entries at the new workspace first.
        self._update_desktop_shortcuts(new_dir, new_script)

        msg = f"Workspace moved successfully to:\n{new_dir}"
        if not old_removed:
            msg += ("\n\nNote: the old folder could not be fully removed. "
                    "You can delete it manually.")
        msg += "\n\nDesktop shortcuts have been updated.\n"
        msg += "The app will now restart from the new location."
        messagebox.showinfo("Move Complete", msg)
        self._restart_app(new_script)

    def _restart_app(self, new_script):
        """Launch the app from its new workspace and close this instance."""
        try:
            subprocess.Popen([sys.executable, new_script],
                             cwd=os.path.dirname(new_script))
        except Exception as e:
            messagebox.showerror("Restart Failed",
                                 f"Could not restart automatically:\n{e}")
            return
        self.destroy()

    def parse_link(self, text):
        youtube_regex = (
            r'(https?://)?(www\.)?'
            r'(?:youtu\.be/|(?:www\.|m\.)?youtube\.com/(?:watch\?v=|embed/|v/|shorts/|live/))'
            r'([a-zA-Z0-9_-]{11})'
        )
        match = re.search(youtube_regex, text)
        if match:
            return f"https://www.youtube.com/watch?v={match.group(3)}"
        return None

    def start_download(self):
        raw_text = self.link_var.get().strip()
        clean_link = self.parse_link(raw_text)

        if not clean_link:
            messagebox.showwarning("Invalid Link",
                "Could not find a valid YouTube link.\n"
                "Please paste only the YouTube URL.")
            return

        self.link_var.set(clean_link)
        self.download_btn.set_enabled(False)
        self.stop_btn.set_enabled(True)
        self._set_status("Downloading...", BLUE)

        threading.Thread(target=self.run_download, args=(clean_link,), daemon=True).start()

    def stop_download(self):
        if self.process is not None:
            try:
                self.process.kill()
            except Exception:
                pass
            self.process = None
            self._set_status("Stopped.", "#ef4444")
            self.download_btn.set_enabled(True)
            self.stop_btn.set_enabled(False)
            self.after(1000, lambda: self._set_status("Ready", FG_MUTED))

    def run_download(self, link, is_retry=False):
        mode = self.mode_var.get()
        output_dir = os.path.join(self.base_dir, "output", mode)
        os.makedirs(output_dir, exist_ok=True)

        cmd = [self.yt_dlp_path]

        # Add FFmpeg location flag
        if os.path.exists(self.ffmpeg_path):
            cmd.extend(["--ffmpeg-location", self.ffmpeg_bin_dir])

        if mode == "audio":
            cmd.extend(["-x", "--audio-format", "mp3"])
        else:
            cmd.extend(["--merge-output-format", "mp4", "--remux-video", "mp4",
                        "-S", "vcodec:h264,lang,quality,res,fps,hdr:12,acodec:aac"])

        cmd.extend(["-o", os.path.join(output_dir, "%(title)s.%(ext)s"), link])

        try:
            self.process = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                            stderr=subprocess.PIPE, text=True)
            stdout, stderr = self.process.communicate()
            returncode = self.process.returncode
            output = ((stdout or "") + "\n" + (stderr or "")).strip()
            self.process = None

            if returncode == 0:
                self._set_status("Complete!", GREEN)
                self.after(0, lambda: messagebox.showinfo(
                    "Success", f"Download complete!\n\nFile saved to:\n{output_dir}"))
                self.after(0, lambda: self._open_folder(output_dir))
                return

            # ---- Failure handling ----
            is_404 = ("404" in output) or ("HTTP error 404" in output) or ("not found" in output.lower() and "unable to download" in output.lower())

            if is_404 and not is_retry:
                # yt-dlp is out of date -> check it, then update to latest release and retry once.
                self._set_status("404 detected — yt-dlp is out of date. Checking...", "#f59e0b")
                ok, msg = self._check_yt_dlp_health()
                if not ok:
                    print(f"yt-dlp health check: {msg}")
                try:
                    version = self.download_latest_yt_dlp()
                    self.after(0, lambda: messagebox.showwarning(
                        "yt-dlp Updated",
                        f"yt-dlp returned a 404 error — it needed an update.\n\n"
                        f"Updated to version {version} from the latest GitHub release.\n"
                        f"Retrying the download..."))
                    threading.Thread(target=self.run_download, args=(link, True), daemon=True).start()
                    return
                except Exception as e:
                    self._set_status(f"Update failed: {e}", "#ef4444")
                    self.after(0, lambda: messagebox.showerror(
                        "Download Failed",
                        "yt-dlp returned a 404 error and the update from GitHub also failed.\n\n"
                        f"{e}"))
                    return

            # Non-404 failure (or retry also failed): report honestly.
            self._set_status("Failed.", "#ef4444")
            snippet = output[-600:] if output else "Unknown error."
            self.after(0, lambda: messagebox.showerror(
                "Download Failed",
                f"yt-dlp exited with code {returncode}.\n\n{snippet}"))

        except Exception as e:
            err = str(e)
            self._set_status("Failed.", "#ef4444")
            self.after(0, lambda: messagebox.showerror("Error", err))
        finally:
            self.process = None
            self.after(0, lambda: self.download_btn.set_enabled(True))
            self.after(0, lambda: self.stop_btn.set_enabled(False))

    def _open_folder(self, path):
        try:
            if self.is_windows:
                os.startfile(path)
            else:
                subprocess.run(["xdg-open", path])
        except Exception as e:
            print(f"Could not open folder: {e}")


if __name__ == "__main__":
    app = YTDownApp()
    app.mainloop()