#!/usr/bin/env python3
import os, re, json

ICF = os.path.expanduser("~/.config/xfce4/desktop/icons.screen0.yaml")

def sync_and_clean_yaml():
    if not os.path.exists(ICF):
        return
    try:
        txt = open(ICF, "r", encoding="utf-8").read()
        parts = txt.split("\n- level:")
        if len(parts) > 2:
            # Оставляем шапку (parts[0]) и ТОЛЬКО последний актуальный блок (- level: + parts[-1])
            txt = parts[0] + "\n- level:" + parts[-1]
        lines = txt.splitlines()
        cleaned = []
        i = 0
        while i < len(lines):
            line = lines[i]
            m_key = re.match(r'^(\s{4})("[^"]+"|[^:]+):\s*$', line)
            if m_key and i + 2 < len(lines) and "row:" in lines[i + 1]:
                indent = m_key.group(1)
                raw_k = m_key.group(2)
                try:
                    real_path = json.loads(raw_k) if raw_k.startswith('"') else raw_k
                except Exception:
                    real_path = raw_k.strip('"')
                block = [line]
                j = i + 1
                while j < len(lines) and lines[j].startswith(indent + "  "):
                    block.append(lines[j])
                    j += 1
                if "/spore-build/" in real_path:
                    i = j
                    continue
                cleaned.extend(block)
                i = j
                continue
            cleaned.append(line)
            i += 1
        out = "\n".join(cleaned) + "\n"
        tmp = ICF + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(out)
        os.replace(tmp, ICF)
    except Exception:
        pass

if __name__ == "__main__":
    sync_and_clean_yaml()
