import os, json, time, shutil, subprocess

REPO_URL = "https://github.com/RUSL0n773/spore-os"
VOID_MIRROR = "https://repo-default.voidlinux.org/current"

BASE_PKGS = [
    "base-system", "grub", "grub-x86_64-efi", "efibootmgr", "os-prober",
    "xorg-minimal", "xf86-video-amdgpu", "xf86-video-intel", "xf86-video-nouveau", "xf86-video-vesa",
    "xfwm4", "xfdesktop", "xfce4-session", "xfce4-settings", "Thunar", "tumbler", "gvfs",
    "xfce4-terminal", "picom", "lightdm", "lightdm-gtk-greeter", "lightdm-webkit2-greeter", "elogind", "polkit", "dbus",
    "python3", "python3-gobject", "python3-xlib", "python3-Pillow", "python3-psutil",
    "cairo", "pango", "librsvg", "xcursorgen", "xsetroot", "xprop", "xdotool", "xss-lock",
    "pipewire", "alsa-pipewire", "wireplumber", "NetworkManager", "bluez", "font-ibm-plex-ttf", "font-inter-ttf", "noto-fonts-ttf", "noto-fonts-emoji", "dejavu-fonts-ttf", "xrdb", "xrandr", "wmctrl", "xwininfo", "xclip", "setxkbmap", "feh", "flameshot", "librsvg-utils", "sassc", "papirus-icon-theme", "brightnessctl", "udisks2", "xdg-utils", "python3-cairo", "python3-dbus", "python3-evdev", "python3-pyxdg", "python3-requests", "curl", "git", "rsync"
]

def is_uefi():
    return os.path.isdir("/sys/firmware/efi")

def detect_gpus():
    gpus, has_nv, has_amd, has_intel = [], False, False, False
    try:
        out = subprocess.check_output(["lspci"], text=True, stderr=subprocess.DEVNULL)
        for line in out.splitlines():
            low = line.lower()
            if any(k in low for k in ("vga", "3d controller", "display controller")):
                name = line.split(":", 2)[-1].strip()
                gpus.append(name)
                if "nvidia" in low: has_nv = True
                if "amd" in low or "ati" in low or "radeon" in low: has_amd = True
                if "intel" in low: has_intel = True
    except Exception:
        pass
    return {"list": gpus, "nvidia": has_nv, "amd": has_amd, "intel": has_intel, "hybrid": len(gpus) > 1}

def list_disks():
    try:
        out = subprocess.check_output(["lsblk", "-J", "-b", "-o", "NAME,SIZE,MODEL,TYPE,RM"], text=True)
        data = json.loads(out)
    except Exception:
        return []
    res = []
    for d in data.get("blockdevices", []):
        name = d.get("name", "")
        if d.get("type") != "disk" or name.startswith(("loop", "zram", "sr", "fd")):
            continue
        gb = round(int(d.get("size", 0)) / (1024 ** 3), 1)
        if gb < 4.0:
            continue
        model = (d.get("model") or "Disk").strip()
        res.append({"dev": f"/dev/{name}", "name": name, "size_gb": gb, "model": model})
    return res

_LOG_CB = None
def _log(msg):
    if _LOG_CB:
        _LOG_CB(msg)

def _run(cmd, env=None):
    _log("$ " + " ".join(str(c) for c in cmd))
    p = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in p.stdout:
        line = line.strip()
        if line:
            _log("  " + line)
    if p.wait() != 0:
        raise RuntimeError(f"Ошибка команды: {' '.join(cmd)}")

def partition_and_mount(dev, uefi, cb):
    subprocess.run(["umount", "-R", "/mnt"], stderr=subprocess.DEVNULL)
    cb(5, "Разметка диска GPT...")
    _run(["parted", "-s", dev, "mklabel", "gpt"])
    part_prefix = f"{dev}p" if ("nvme" in dev or "mmcblk" in dev) else dev
    if uefi:
        _run(["parted", "-s", dev, "mkpart", "ESP", "fat32", "1MiB", "513MiB"])
        _run(["parted", "-s", dev, "set", "1", "esp", "on"])
        _run(["parted", "-s", dev, "mkpart", "primary", "ext4", "513MiB", "100%"])
        time.sleep(1)
        efi_p, root_p = f"{part_prefix}1", f"{part_prefix}2"
        _run(["mkfs.vfat", "-F32", efi_p])
        _run(["mkfs.ext4", "-F", root_p])
        _run(["mount", root_p, "/mnt"])
        os.makedirs("/mnt/boot/efi", exist_ok=True)
        _run(["mount", efi_p, "/mnt/boot/efi"])
        return efi_p, root_p
    else:
        _run(["parted", "-s", dev, "mkpart", "BIOS", "1MiB", "3MiB"])
        _run(["parted", "-s", dev, "set", "1", "bios_grub", "on"])
        _run(["parted", "-s", dev, "mkpart", "primary", "ext4", "3MiB", "100%"])
        time.sleep(1)
        root_p = f"{part_prefix}2"
        _run(["mkfs.ext4", "-F", root_p])
        _run(["mount", root_p, "/mnt"])
        return None, root_p

def install_packages_and_spore(cfg, cb):
    cb(18, "Загрузка базовой системы Void Linux...")
    os.makedirs("/mnt/var/db/xbps/keys", exist_ok=True)
    for k in os.listdir("/var/db/xbps/keys"):
        shutil.copy2(f"/var/db/xbps/keys/{k}", f"/mnt/var/db/xbps/keys/{k}")
    env = os.environ.copy()
    env["XBPS_ARCH"] = "x86_64"
    pkgs = list(BASE_PKGS)
    gpu = detect_gpus()
    pkgs += ["mesa-dri", "vulkan-loader"]
    if gpu["amd"]: pkgs += ["mesa-vulkan-radeon"]
    if gpu["intel"]: pkgs += ["mesa-vulkan-intel"]
    if gpu["nvidia"]: pkgs += ["void-repo-nonfree", "nvidia"]
    _run(["xbps-install", "-Sy", "-r", "/mnt", "-R", VOID_MIRROR] + pkgs, env=env)

    cb(58, "Скачивание SPORE OS с GitHub...")
    if os.path.exists("/mnt/opt/spore"):
        shutil.rmtree("/mnt/opt/spore")
    _run(["git", "clone", "--depth=1", REPO_URL, "/mnt/opt/spore"])
    shutil.rmtree("/mnt/opt/spore/.git", ignore_errors=True)
    _run(["chown", "-R", "root:root", "/mnt/opt/spore"])
    _run(["chmod", "-R", "a+rX", "/mnt/opt/spore"])

def configure_system(cfg, dev, efi_p, root_p, uefi, cb):
    cb(75, "Настройка системы, локалей и пользователя...")
    for fs in ("proc", "sys", "dev", "run"):
        os.makedirs(f"/mnt/{fs}", exist_ok=True)
        _run(["mount", "--rbind", f"/{fs}", f"/mnt/{fs}"])

    with open("/mnt/etc/hostname", "w") as f:
        f.write(cfg["hostname"] + "\n")
    os.makedirs("/mnt/etc/X11/xorg.conf.d", exist_ok=True)
    lays = cfg.get("xkb_layouts", "us,ru")
    with open("/mnt/etc/X11/xorg.conf.d/00-keyboard.conf", "w") as kf:
        kf.write(f'Section "InputClass"\n\tIdentifier "system-keyboard"\n\tMatchIsKeyboard "on"\n\tOption "XkbLayout" "{lays}"\n\tOption "XkbOptions" "grp:alt_shift_toggle"\nEndSection\n')
    loc = "ru_RU.UTF-8" if cfg["lang"] == "ru" else "en_US.UTF-8"
    with open("/mnt/etc/default/libc-locales", "a") as f:
        f.write(f"\n{loc} UTF-8\nen_US.UTF-8 UTF-8\n")
    _run(["chroot", "/mnt", "xbps-reconfigure", "-f", "glibc-locales"])

    pw_hash = subprocess.check_output(["openssl", "passwd", "-6", cfg["password"]], text=True).strip()
    user = cfg["username"]
    _run(["chroot", "/mnt", "groupadd", "-f", "autologin"])
    _run(["chroot", "/mnt", "useradd", "-m", "-G", "wheel,audio,video,storage,network,autologin", "-s", "/bin/bash", user])
    _run(["chroot", "/mnt", "usermod", "-p", pw_hash, user])
    _run(["chroot", "/mnt", "usermod", "-p", pw_hash, "root"])
    with open("/mnt/etc/sudoers.d/wheel", "w") as f:
        f.write("%wheel ALL=(ALL:ALL) ALL\n")
    av = cfg.get("avatar_path")
    if av and os.path.exists(av):
        face = f"/mnt/home/{user}/.face"
        shutil.copy2(av, face)
        _run(["chroot", "/mnt", "chown", f"{user}:{user}", f"/home/{user}/.face"])

def finish_boot_and_grub(cfg, dev, root_p, uefi, cb):
    cb(88, "Настройка служб и загрузчика GRUB...")
    for srv in ("dbus", "elogind", "polkitd", "NetworkManager", "lightdm"):
        dst = f"/mnt/etc/runit/runsvdir/default/{srv}"
        if not os.path.lexists(dst):
            os.symlink(f"/etc/sv/{srv}", dst)

    os.makedirs("/mnt/etc/spore", exist_ok=True)
    with open("/mnt/etc/spore/update.json", "w") as f:
        json.dump({"version": "0.0.3", "repo_url": "https://github.com/RUSL0n773/spore-os", "branch": "main"}, f, indent=2)

    if cfg.get("autologin"):
        lconf = "/mnt/etc/lightdm/lightdm.conf"
        if os.path.exists(lconf):
            txt = open(lconf).read()
            txt = txt.replace("#autologin-user=", f"autologin-user={cfg['username']}")
            txt = txt.replace("#autologin-user-timeout=0", "autologin-user-timeout=0")
            open(lconf, "w").write(txt)

    if os.path.exists("/mnt/opt/spore/deploy.sh"):
        _run(["chroot", "/mnt", "/opt/spore/deploy.sh", cfg["username"]])

    if uefi:
        _run(["chroot", "/mnt", "grub-install", "--target=x86_64-efi", "--efi-directory=/boot/efi", "--bootloader-id=SPORE OS"])
    else:
        _run(["chroot", "/mnt", "grub-install", "--target=i386-pc", dev])
    _run(["chroot", "/mnt", "grub-mkconfig", "-o", "/boot/grub/grub.cfg"])
    cb(100, "Установка завершена!")


def inspect_disk(dev):
    info = {"dev": dev, "model": dev, "total_gb": 0.0, "used_gb": 0.0, "free_gb": 0.0,
            "parts": [], "can_split": False, "max_split_gb": 0, "split_reason": "No partitions"}
    try:
        data = json.loads(subprocess.check_output(["lsblk", "-J", "-b", "-o", "NAME,PATH,MODEL,SIZE,FSUSED,FSTYPE"], text=True))
    except Exception:
        return info
    for d in data.get("blockdevices", []):
        if f"/dev/{d.get('name')}" != dev:
            continue
        info["model"] = (d.get("model") or dev).strip()
        info["total_gb"] = round(int(d.get("size", 0)) / (1024 ** 3), 1)
        ub = 0
        for ch in (d.get("children") or []):
            sz = round(int(ch.get("size", 0)) / (1024 ** 3), 1)
            u = int(ch.get("fsused") or 0); ub += u
            info["parts"].append({"path": ch.get("path"), "size_gb": sz, "used_gb": round(u / (1024 ** 3), 1), "fstype": (ch.get("fstype") or "raw").lower()})
        info["used_gb"] = round(ub / (1024 ** 3), 1)
        info["free_gb"] = round(max(0.0, info["total_gb"] - info["used_gb"]), 1)
        if info["parts"]:
            last = info["parts"][-1]
            avail = max(0.0, last["size_gb"] - last["used_gb"] - 6.0)
            if last["fstype"] in ("ext4", "ntfs") and avail >= 15.0:
                info["can_split"], info["max_split_gb"] = True, int(avail)
                info["split_reason"] = f"{last['path']} ({last['fstype'].upper()})"
            else:
                info["split_reason"] = f"{last['fstype'].upper()}"
    return info

def split_and_mount(dev, spore_gb, uefi, cb):
    subprocess.run(["umount", "-R", "/mnt"], stderr=subprocess.DEVNULL)
    cb(5, f"Выделение {spore_gb} ГБ под SPORE OS...")
    info = inspect_disk(dev)
    last = info["parts"][-1]
    new_last_gb = int(last["size_gb"] - spore_gb)
    if last["fstype"] == "ext4":
        _run(["e2fsck", "-fy", last["path"]])
        _run(["resize2fs", last["path"], f"{new_last_gb}G"])
    elif last["fstype"] == "ntfs":
        _run(["ntfsresize", "-f", "-s", f"{new_last_gb}G", last["path"]])
    part_num = "".join(ch for ch in last["path"].replace(dev, "") if ch.isdigit())
    _run(["parted", "-s", dev, "resizepart", part_num, f"{new_last_gb}GiB"])
    _run(["parted", "-s", dev, "mkpart", "SPORE", "ext4", f"{new_last_gb}GiB", "100%"])
    time.sleep(1)
    part_prefix = f"{dev}p" if ("nvme" in dev or "mmcblk" in dev) else dev
    root_p = f"{part_prefix}{int(part_num) + 1}"
    _run(["mkfs.ext4", "-F", root_p])
    _run(["mount", root_p, "/mnt"])
    efi_p = None
    if uefi:
        for p in info["parts"]:
            if p["fstype"] in ("vfat", "fat32") and p["size_gb"] <= 2.0:
                efi_p = p["path"]
                os.makedirs("/mnt/boot/efi", exist_ok=True)
                _run(["mount", efi_p, "/mnt/boot/efi"])
                break
    return efi_p, root_p

_MSG = {
    "ru": ("Разметка диска GPT...", "Выделение раздела под SPORE OS...", "Загрузка базовой системы Void Linux...",
           "Скачивание SPORE OS с GitHub...", "Настройка системы, локалей и пользователя...",
           "Настройка служб и загрузчика GRUB...", "Установка завершена!"),
    "en": ("Partitioning disk (GPT)...", "Allocating partition for SPORE OS...", "Downloading Void Linux base system...",
           "Cloning SPORE OS from GitHub...", "Configuring system, locales and user...",
           "Configuring services and GRUB bootloader...", "Installation complete!"),
    "de": ("Festplatte wird partitioniert (GPT)...", "Partition für SPORE OS wird erstellt...", "Void Linux Basissystem wird geladen...",
           "SPORE OS wird von GitHub geklont...", "System, Sprachen und Benutzer werden eingerichtet...",
           "Dienste und GRUB-Bootloader werden eingerichtet...", "Installation abgeschlossen!")
}

def run_install(cfg, cb, log_cb=None, dry_run=False):
    global _LOG_CB
    _LOG_CB = log_cb
    M = _MSG.get(cfg.get("lang", "ru"), _MSG["ru"])
    def tr_cb(pct, msg):
        mapping = {
            "Разметка диска GPT...": M[0],
            "Загрузка базовой системы Void Linux...": M[2],
            "Скачивание SPORE OS с GitHub...": M[3],
            "Настройка системы, локалей и пользователя...": M[4],
            "Настройка служб и загрузчика GRUB...": M[5],
            "Установка завершена!": M[6],
        }
        if msg.startswith("Выделение "):
            msg = M[1]
        else:
            msg = mapping.get(msg, msg)
        cb(pct, msg)

    if dry_run:
        steps = [
            (10, M[0], [f"$ parted -s {cfg['disk']} mklabel gpt", "$ mkfs.ext4 -F /dev/vda2", "  Filesystem UUID: 8f3a-91c2 OK"]),
            (35, M[2], ["$ xbps-install -Sy -r /mnt base-system xorg-minimal xfwm4 picom", "  Downloading glibc-2.39... 100%", "  Downloading linux6.12... 100%"]),
            (65, M[3], ["$ git clone --depth=1 https://github.com/RUSL0n773/spore-os /mnt/opt/spore", "  Receiving objects: 100% (done)", "  Installing avatar -> /home/" + cfg["username"] + "/.face"]),
            (88, M[5], ["$ chroot /mnt useradd -m " + cfg["username"], "$ chroot /mnt grub-install --bootloader-id='SPORE OS'", "  Installation finished. No error reported."]),
            (100, M[6], ["[OK] SPORE OS v0.0.3 'Lichen' ready."])
        ]
        for pct, msg, logs in steps:
            cb(pct, msg)
            for l in logs:
                _log(l)
                time.sleep(0.25)
        return
    uefi = is_uefi()
    if cfg.get("split_gb"):
        efi_p, root_p = split_and_mount(cfg["disk"], cfg["split_gb"], uefi, tr_cb)
    else:
        efi_p, root_p = partition_and_mount(cfg["disk"], uefi, tr_cb)
    install_packages_and_spore(cfg, tr_cb)
    configure_system(cfg, cfg["disk"], efi_p, root_p, uefi, tr_cb)
    finish_boot_and_grub(cfg, cfg["disk"], root_p, uefi, tr_cb)
