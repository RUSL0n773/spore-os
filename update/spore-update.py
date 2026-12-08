#!/usr/bin/env python3
import os, sys, json, time, shutil, tempfile, subprocess

ETC_CFG = "/etc/spore/update.json"
OPT_DIR = "/opt/spore"
DEFAULT_REPO = "https://github.com/RUSL0n773/spore-os"
DEFAULT_BRANCH = "main"

def load_cfg():
    cfg = {"version": "0.0.2", "repo_url": DEFAULT_REPO, "branch": DEFAULT_BRANCH}
    try:
        if os.path.exists(ETC_CFG):
            cfg.update(json.load(open(ETC_CFG, "r", encoding="utf-8")))
    except Exception: pass
    return cfg

def parse_ver(v):
    return tuple(int(p) if p.isdigit() else 0 for p in str(v).lstrip("v").split("."))

def check_remote():
    cfg = load_cfg()
    clean = cfg["repo_url"].rstrip("/").removesuffix(".git")
    raw = subprocess.check_output(["curl", "-fsSL", "--max-time", "10", f"{clean}/raw/{cfg['branch']}/version.json?t={int(time.time())}"], text=True)
    remote = json.loads(raw)
    cur_v, rem_v = cfg.get("version", "0.0.2"), remote.get("version", "0.0.2")
    return {"current": cur_v, "remote": rem_v, "update_available": parse_ver(rem_v) > parse_ver(cur_v), "manifest": remote, "repo_url": cfg["repo_url"], "branch": cfg["branch"]}

def apply_live_update(force=False, update_void=True):
    if os.geteuid() != 0:
        os.execvp("sudo", ["sudo", "-E", sys.executable] + sys.argv)
    info = check_remote()
    if not info["update_available"] and not force:
        print(f"SPORE OS is up to date (v{info['current']})."); return 0

    print("STEP:15:Скачивание файлов SPORE OS...", flush=True)
    tmp_dir = tempfile.mkdtemp(prefix="spore-upd-")
    try:
        subprocess.run(["git", "clone", "--depth=1", "-b", info["branch"], info["repo_url"], tmp_dir], check=True)
        print("STEP:40:Синхронизация системных модулей /opt/spore...", flush=True)
        os.makedirs(OPT_DIR, exist_ok=True)
        subprocess.run(["rsync", "-a", "--delete", "--exclude=.git", "--exclude=*.pyc", "--exclude=__pycache__", f"{tmp_dir}/", f"{OPT_DIR}/"], check=True)

        if update_void:
            print("STEP:65:Обновление системных пакетов Void Linux (xbps)...", flush=True)
            subprocess.run(["xbps-install", "-Suy"], check=False)

        pkgs = info["manifest"].get("xbps_packages") or []
        if pkgs:
            print(f"STEP:85:Установка новых пакетов: {', '.join(pkgs)}...", flush=True)
            subprocess.run(["xbps-install", "-Sy"] + pkgs, check=False)

        if os.path.isdir(f"{OPT_DIR}/applications"):
            os.makedirs("/usr/share/applications", exist_ok=True)
            for fn in os.listdir(f"{OPT_DIR}/applications"):
                if fn.endswith(".desktop"):
                    shutil.copy2(f"{OPT_DIR}/applications/{fn}", f"/usr/share/applications/{fn}")
        if os.path.exists(f"{OPT_DIR}/icons/ensure_icons.py"):
            subprocess.run(["python3", f"{OPT_DIR}/icons/ensure_icons.py"], check=False)
        subprocess.run(["gtk-update-icon-cache", "-f", "-t", "/usr/share/icons/hicolor"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["chown", "-R", "root:root", OPT_DIR], check=False)
        subprocess.run(["chmod", "-R", "a+rX", OPT_DIR], check=False)
        open("/usr/local/bin/xflock4", "w").write("#!/bin/sh\nexec python3 /opt/spore/lock/spore-lock.py\n")
        os.chmod("/usr/local/bin/xflock4", 0o755)
        if os.path.exists("/etc/runit/1"):
            r1 = open("/etc/runit/1", encoding="utf-8", errors="ignore").read()
            if "Welcome to Void!" in r1:
                open("/etc/runit/1", "w", encoding="utf-8").write(r1.replace("Welcome to Void!", "Welcome to SPORE OS (rusl0n • Fern)!"))
        for root, _, files in os.walk("/home"):
            for fn in files:
                if fn == "config.jsonc" and "fastfetch" in root:
                    fp = os.path.join(root, fn)
                    import re; open(fp, "w", encoding="utf-8").write(re.sub(r"0\.0\.\d+(?:\.\d+)?", info["remote"], open(fp, encoding="utf-8").read()))
        print("STEP:95:Обновление паспорта системы...", flush=True)
        cfg = load_cfg(); cfg["version"] = info["remote"]
        os.makedirs(os.path.dirname(ETC_CFG), exist_ok=True)
        open(ETC_CFG, "w", encoding="utf-8").write(json.dumps(cfg, indent=2))
        open("/etc/os-release", "w", encoding="utf-8").write(
            f'NAME="SPORE OS"\nID="spore"\nID_LIKE="void"\nPRETTY_NAME="SPORE OS v{info["remote"]}"\nVERSION_ID="{info["remote"]}"\nHOME_URL="{info["repo_url"]}"\n'
        )
        print("STEP:100:Готово!", flush=True)
        return 0
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

if __name__ == "__main__":
    if "--check" in sys.argv:
        try: print(json.dumps(check_remote(), ensure_ascii=False))
        except Exception as e: print(json.dumps({"error": str(e)}))
        sys.exit(0)
    sys.exit(apply_live_update(force=("--force" in sys.argv), update_void=("--no-void" not in sys.argv)))
