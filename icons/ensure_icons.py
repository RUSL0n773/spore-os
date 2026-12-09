#!/usr/bin/env python3
import os
import subprocess
from pathlib import Path

HOME = Path.home()
THEME_DIR = HOME / ".local/share/icons/spore"
PLACES_DIR = THEME_DIR / "scalable/places"
GTK_INI = HOME / ".config/gtk-3.0/settings.ini"
SYNC_SCRIPT = Path("/opt/spore/icons/sync_icons.py")
SIZES = (16, 24, 32, 48, 64)

def render_places_pngs():
    if not PLACES_DIR.is_dir():
        return
    from concurrent.futures import ThreadPoolExecutor
    tasks = []
    for svg in PLACES_DIR.glob("*.svg"):
        if svg.is_symlink() or not svg.name.isascii():
            continue
        stem = svg.stem
        st_m = svg.stat().st_mtime
        for sz in SIZES:
            out_dir = THEME_DIR / f"{sz}x{sz}/places"
            out_dir.mkdir(parents=True, exist_ok=True)
            out_png = out_dir / f"{stem}.png"
            if not out_png.exists() or st_m > out_png.stat().st_mtime:
                tasks.append((str(sz), str(svg), str(out_png)))
    if tasks:
        with ThreadPoolExecutor(max_workers=6) as ex:
            list(ex.map(lambda t: subprocess.run(
                ["rsvg-convert", "-w", t[0], "-h", t[0], t[1], "-o", t[2]],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False
            ), tasks))

def fix_icons(force=False):
    need_sync = force
    need_cache = force

    # 1. Чистим мусорные не-ASCII файлы
    if PLACES_DIR.is_dir():
        for f in PLACES_DIR.iterdir():
            if not f.name.isascii():
                f.unlink(missing_ok=True)
                need_cache = True

    folder_svg = PLACES_DIR / "folder.svg"
    home_svg = PLACES_DIR / "user-home.svg"
    cache_file = THEME_DIR / ".icon-theme.cache"
    if not cache_file.exists():
        cache_file = THEME_DIR / "icon-theme.cache"

    # 2. Восстанавливаем авторские иконки, если их нет или папки обновились позже них
    if not home_svg.exists():
        need_sync = True
    elif folder_svg.exists() and folder_svg.stat().st_mtime > home_svg.stat().st_mtime + 1:
        need_sync = True

    if need_sync and SYNC_SCRIPT.exists():
        subprocess.run(
            ["python3", str(SYNC_SCRIPT)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False
        )
        need_cache = True

    # 3. Синхронизируем PNG 16..64px для xfdesktop из перекрашенных SVG в scalable/places
    folder_48 = THEME_DIR / "48x48/places/folder.png"
    if folder_svg.exists() and (not folder_48.exists() or folder_svg.stat().st_mtime > folder_48.stat().st_mtime):
        render_places_pngs()
        need_cache = True

    # 4. Обновляем кэш GTK-иконок
    if THEME_DIR.is_dir():
        if not cache_file.exists():
            need_cache = True
        elif PLACES_DIR.exists() and PLACES_DIR.stat().st_mtime > cache_file.stat().st_mtime:
            need_cache = True

    if need_cache and THEME_DIR.is_dir():
        subprocess.run(
            ["gtk-update-icon-cache", "-f", "-t", str(THEME_DIR)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False
        )

    # 5. Фиксируем gtk-icon-theme-name=spore в settings.ini
    GTK_INI.parent.mkdir(parents=True, exist_ok=True)
    lines = GTK_INI.read_text(encoding="utf-8").splitlines() if GTK_INI.exists() else ["[Settings]"]
    found = False
    changed = False
    for i, line in enumerate(lines):
        if line.strip().startswith("gtk-icon-theme-name"):
            found = True
            if line.strip() != "gtk-icon-theme-name=spore":
                lines[i] = "gtk-icon-theme-name=spore"
                changed = True
    if not found:
        lines.append("gtk-icon-theme-name=spore")
        changed = True
    if changed:
        GTK_INI.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 6. Проверяем xfconf
    cur = subprocess.run(
        ["xfconf-query", "-c", "xsettings", "-p", "/Net/IconThemeName"],
        capture_output=True, text=True
    ).stdout.strip()
    if cur != "spore":
        subprocess.run(
            ["xfconf-query", "-c", "xsettings", "-p", "/Net/IconThemeName", "-s", "spore"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False
        )
        subprocess.run(["pkill", "-HUP", "xfsettingsd"], check=False)


def ensure_notifyd():
    try:
        subprocess.run(["pkill", "-9", "-x", "xfce4-notifyd"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        res = subprocess.run(["pgrep", "-f", "[s]pore-notifyd.py"], stdout=subprocess.DEVNULL)
        if res.returncode != 0:
            subprocess.Popen(
                ["python3", "/opt/spore/viget/spore-notifyd.py"],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                start_new_session=True, close_fds=True
            )
    except Exception:
        pass

if __name__ == "__main__":
    fix_icons(force=True)
