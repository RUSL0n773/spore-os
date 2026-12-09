#!/usr/bin/env python3
import os
import shutil
import subprocess

BASE_SRC = "/opt/spore/icons"
THEME_BASE = os.path.expanduser("~/.local/share/icons/spore")

MAP = {
    "emblems/emblem-documents.svg": (("emblems",), ("emblem-documents",)),
    "emblems/emblem-downloads.svg": (("emblems",), ("emblem-downloads",)),
    "emblems/emblem-new.svg": (("emblems",), ("emblem-new",)),
    "emblems/emblem-mail.svg": (("emblems",), ("emblem-mail",)),
    "emblems/emblem-package.svg": (("emblems",), ("emblem-package",)),
    "emblems/emblem-photos.svg": (("emblems",), ("emblem-photos",)),
    "emblems/emblem-synchronizing.svg": (("emblems",), ("emblem-synchronizing", "emblem-generic")),
    "emblems/emblem-system.svg": (("emblems",), ("emblem-system",)),
    "emblems/emblem-urgent.svg": (("emblems",), ("emblem-urgent",)),
    "emblems/emblem-web.svg": (("emblems",), ("emblem-web",)),
    "emblems/emblem-unreadable.svg": (("emblems",), ("emblem-unreadable", "emblem-noread", "emblem-nowrite")),
    "emblems/emblem-readonly.svg": (("emblems",), ("emblem-readonly",)),
    "emblems/emblem-default.svg": (("emblems",), ("emblem-default", "emblem-OK")),
    "emblems/emblem-important.svg": (("emblems",), ("emblem-important", "emblem-danger")),
    "emblems/emblem-favorite.svg": (("emblems",), ("emblem-favorite", "emblem-art")),
    "emblems/emblem-shared.svg": (("emblems",), ("emblem-shared",)),
    "emblems/emblem-symbolic-link.svg": (("emblems",), ("emblem-symbolic-link",)),
    "computer/computer.svg": (
        ("devices", "places"),
        ("computer", "computer-symbolic", "gnome-fs-client", "system", "preferences-desktop-display"),
    ),
    "home/user-home.svg": (
        ("places",),
        ("user-home", "folder-home", "user-home-symbolic", "folder-home-symbolic", "go-home", "go-home-symbolic", "gnome-fs-home"),
    ),
    "desktop/user-desktop.svg": (
        ("places",),
        ("user-desktop", "desktop", "gnome-fs-desktop", "user-desktop-symbolic", "folder-desktop"),
    ),
    "network/network-workgroup.svg": (
        ("places",),
        ("network-workgroup", "network-server", "folder-remote", "gnome-fs-network", "network-workgroup-symbolic"),
    ),
    "disks/drive-harddisk.svg": (
        ("devices", "places"),
        ("drive-harddisk", "drive-harddisk-solidstate", "drive-harddisk-usb", "drive-removable-media", "drive-removable-media-usb", "drive-multidisk", "media-flash", "media-removable"),
    ),
    "recent/document-open-recent.svg": (
        ("places", "actions", "status"),
        ("document-open-recent", "folder-recent", "appointment-soon", "preferences-system-time", "document-open-recent-symbolic"),
    ),
    "trash/user-trash.svg": (
        ("places",),
        ("user-trash", "gnome-fs-trash-empty", "user-trash-symbolic"),
    ),
    "trash/user-trash-full.svg": (
        ("places",),
        ("user-trash-full", "gnome-fs-trash-full", "user-trash-full-symbolic"),
    ),
    "mimetypes/application-x-zerosize.svg": (
        ("mimetypes",),
        ("application-x-zerosize", "empty", "text-x-generic-template"),
    ),
    "mimetypes/text-x-generic.svg": (
        ("mimetypes",),
        ("text-x-generic", "text-plain", "application-octet-stream", "application-x-generic", "unknown", "text-x-log"),
    ),
    "mimetypes/x-office-document.svg": (
        ("mimetypes",),
        ("x-office-document", "application-msword", "application-vnd.openxmlformats-officedocument.wordprocessingml.document", "application-vnd.oasis.opendocument.text", "text-rtf"),
    ),
    "mimetypes/x-office-spreadsheet.svg": (
        ("mimetypes",),
        ("x-office-spreadsheet", "text-csv", "application-vnd.ms-excel", "application-vnd.openxmlformats-officedocument.spreadsheetml.sheet", "application-vnd.oasis.opendocument.spreadsheet", "application-x-sqlite3", "application-vnd.sqlite3"),
    ),
    "mimetypes/application-pdf.svg": (
        ("mimetypes",),
        ("application-pdf", "x-office-drawing"),
    ),
    "mimetypes/text-x-markdown.svg": (
        ("mimetypes",),
        ("text-x-markdown", "text-markdown", "text-x-readme"),
    ),
    "mimetypes/text-html.svg": (
        ("mimetypes",),
        ("text-html", "application-xml", "text-xml", "application-x-yaml", "text-x-toml", "text-x-ini", "text-css", "application-x-desktop"),
    ),
    "mimetypes/text-x-script.svg": (
        ("mimetypes",),
        ("text-x-script", "application-x-shellscript", "text-x-python", "text-x-python3", "application-json", "application-javascript", "text-x-csrc", "text-x-makefile"),
    ),
    "mimetypes/application-x-executable.svg": (
        ("mimetypes",),
        ("application-x-executable", "application-x-sharedlib", "application-x-object", "application-x-ms-dos-executable"),
    ),
    "mimetypes/application-x-archive.svg": (
        ("mimetypes",),
        ("application-x-archive", "application-zip", "application-x-compressed-tar", "application-x-tar", "application-x-gzip", "application-x-7z-compressed", "application-x-rar", "package-x-generic"),
    ),
    "mimetypes/application-x-cd-image.svg": (
        ("mimetypes",),
        ("application-x-cd-image", "application-x-raw-disk-image", "media-optical"),
    ),
    "mimetypes/image-x-generic.svg": (
        ("mimetypes",),
        ("image-x-generic", "image-png", "image-jpeg", "image-svg+xml", "image-webp", "image-gif"),
    ),
    "mimetypes/video-x-generic.svg": (
        ("mimetypes",),
        ("video-x-generic", "video-mp4", "video-x-matroska", "video-webm", "video-x-msvideo"),
    ),
    "mimetypes/audio-x-generic.svg": (
        ("mimetypes",),
        ("audio-x-generic", "audio-mpeg", "audio-x-wav", "audio-flac", "audio-ogg"),
    ),
    "mimetypes/font-x-generic.svg": (
        ("mimetypes",),
        ("font-x-generic", "font-ttf", "font-otf", "font-woff", "application-x-font-ttf", "application-x-font-otf"),
    ),
}


def _atomic_copy(src_file, dst_file):
    if os.path.exists(dst_file) and not os.path.islink(dst_file):
        try:
            if os.path.getsize(src_file) == os.path.getsize(dst_file):
                with open(src_file, "rb") as f1, open(dst_file, "rb") as f2:
                    if f1.read() == f2.read():
                        return
        except Exception:
            pass
    tmp = dst_file + ".tmp_atom"
    shutil.copy2(src_file, tmp)
    os.replace(tmp, dst_file)

def sync():
    if not os.path.isdir(THEME_BASE):
        return
    for rel, (cats, names) in MAP.items():
        src = os.path.join(BASE_SRC, rel)
        if not os.path.exists(src):
            continue
        for cat in cats:
            sc_dir = os.path.join(THEME_BASE, f"scalable/{cat}")
            os.makedirs(sc_dir, exist_ok=True)
            for n in names:
                _atomic_copy(src, os.path.join(sc_dir, f"{n}.svg"))
        src_mtime = os.path.getmtime(src)
        for sz in (16, 24, 32, 48, 64):
            need_png = False
            for cat in cats:
                d = os.path.join(THEME_BASE, f"{sz}x{sz}/{cat}")
                for n in names:
                    p_png = os.path.join(d, f"{n}.png")
                    if not os.path.exists(p_png) or os.path.getmtime(p_png) < src_mtime:
                        need_png = True
                        break
                if need_png:
                    break
            tmp_p = f"/tmp/spore_sync_{sz}.png"
            if need_png:
                subprocess.run(["rsvg-convert", "-w", str(sz), "-h", str(sz), src, "-o", tmp_p], check=False)
            for cat in cats:
                d = os.path.join(THEME_BASE, f"{sz}x{sz}/{cat}")
                os.makedirs(d, exist_ok=True)
                for n in names:
                    _atomic_copy(src, os.path.join(d, f"{n}.svg"))
                    if need_png and os.path.exists(tmp_p):
                        _atomic_copy(tmp_p, os.path.join(d, f"{n}.png"))
            if os.path.exists(tmp_p):
                os.remove(tmp_p)

    idx_path = os.path.join(THEME_BASE, "index.theme")
    if os.path.exists(idx_path):
        txt = open(idx_path, encoding="utf-8").read()
        lines = txt.splitlines()
        new_dirs = []
        extra_sections = []
        for ctx, cap in (("devices", "Devices"), ("mimetypes", "MimeTypes"), ("actions", "Actions")):
            if ctx not in txt:
                for sz in (16, 24, 32, 48, 64):
                    new_dirs.append(f"{sz}x{sz}/{ctx}")
                    extra_sections.append(f"\n[{sz}x{sz}/{ctx}]\nSize={sz}\nContext={cap}\nType=Fixed")
                new_dirs.append(f"scalable/{ctx}")
                extra_sections.append(f"\n[scalable/{ctx}]\nSize=64\nContext={cap}\nType=Scalable\nMinSize=16\nMaxSize=256")
        if new_dirs:
            out_lines = []
            for l in lines:
                if l.startswith("Directories="):
                    l = l + "," + ",".join(new_dirs)
                out_lines.append(l)
            out_lines.extend(extra_sections)
            open(idx_path, "w", encoding="utf-8").write("\n".join(out_lines) + "\n")

if __name__ == "__main__":
    sync()
