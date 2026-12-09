#!/bin/sh
set -e
USER_NAME="${1:-}"

# --- 1. Брендинг SPORE OS (GRUB, /etc/os-release, консоль) ---
cat << 'OSREL' > /etc/os-release
NAME="SPORE OS"
ID="spore"
ID_LIKE="void"
PRETTY_NAME="SPORE OS 0.0.3 (Lichen)"
VERSION="0.0.3"
VERSION_ID="0.0.3"
HOME_URL="https://github.com"
OSREL
cp /etc/os-release /usr/lib/os-release 2>/dev/null || true

if [ -f /etc/default/grub ]; then
    sed -i 's|^GRUB_DISTRIBUTOR=.*|GRUB_DISTRIBUTOR="SPORE OS"|' /etc/default/grub
    grep -q '^GRUB_DISTRIBUTOR=' /etc/default/grub || echo 'GRUB_DISTRIBUTOR="SPORE OS"' >> /etc/default/grub
fi

# --- 2. Системные бинарники-обёртки ---
cat << 'LOCK' > /usr/local/bin/xflock4
#!/bin/sh
exec python3 /opt/spore/lock/spore-lock.py
LOCK
chmod +x /usr/local/bin/xflock4

if [ ! -f /usr/local/bin/spore-picom ]; then
    cat << 'PICOM' > /usr/local/bin/spore-picom
#!/bin/sh
pkill -x picom 2>/dev/null || true
sleep 0.2
exec picom --backend glx --vsync -b
PICOM
    chmod +x /usr/local/bin/spore-picom
fi

# --- 3. Тема экрана входа LightDM WebKit2 Greeter ---
if [ -d /opt/spore/greeter ] && [ -d /usr/share/lightdm-webkit/themes ]; then
    rm -rf /usr/share/lightdm-webkit/themes/spore
    cp -r /opt/spore/greeter /usr/share/lightdm-webkit/themes/spore
    if [ -f /etc/lightdm/lightdm.conf ]; then
        sed -i 's|^#*greeter-session=.*|greeter-session=lightdm-webkit2-greeter|' /etc/lightdm/lightdm.conf
        sed -i 's|^#*user-session=.*|user-session=xfce|' /etc/lightdm/lightdm.conf
    fi
    if [ -f /etc/lightdm/lightdm-webkit2-greeter.conf ]; then
        sed -i 's|^webkit_theme.*|webkit_theme = spore|' /etc/lightdm/lightdm-webkit2-greeter.conf
    fi
fi

# --- 4. Настройка профиля пользователя и /etc/skel ---
setup_home() {
    H="$1"
    U="$2"
    mkdir -p "$H/.config/autostart" "$H/.config/spore" "$H/.cache/spore" "$H/.icons" "$H/.themes"

    # Копируем дефолтные конфиги SPORE (обои, тема, блокировка)
    if [ -d /opt/spore/skel_defaults ]; then
        cp -rn /opt/spore/skel_defaults/* "$H/.config/spore/" 2>/dev/null || true
    fi

    # Копируем автозапуск виджетов, панели, уведомлений и блокировщика
    if [ -d /opt/spore/deploy/autostart ]; then
        cp -f /opt/spore/deploy/autostart/*.desktop "$H/.config/autostart/"
    fi

    # Отключаем стандартную панель Xfce4, чтобы не мешала SPORE Bar
    cat << 'XFPANEL' > "$H/.config/autostart/xfce4-panel.desktop"
[Desktop Entry]
Hidden=true
XFPANEL

    # Создаём ~/.xprofile для запуска first-run, иконок и локера
    cat << 'XPROF' > "$H/.xprofile"
unset XCURSOR_THEME
python3 /opt/spore/icons/ensure_icons.py &
python3 /opt/spore/spore-first-run.py &
XPROF
    chmod +x "$H/.xprofile"

    # Симлинки на иконки и темы SPORE
    [ -d /opt/spore/icons ] && ln -sfn /opt/spore/icons "$H/.icons/spore"
    [ -d /opt/spore/spore-theme ] && ln -sfn /opt/spore/spore-theme "$H/.themes/spore-a"

    if [ -n "$U" ]; then
        chown -R "$U:$U" "$H"
    fi
}

setup_home "/etc/skel" ""
if [ -n "$USER_NAME" ] && [ -d "/home/$USER_NAME" ]; then
    setup_home "/home/$USER_NAME" "$USER_NAME"
fi
