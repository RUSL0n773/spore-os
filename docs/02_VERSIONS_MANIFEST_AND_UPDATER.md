# SPORE OS — Формат versions.json и Диспетчер обновлений

## Манифест versions.json (корень репозитория)
```json
{
  "latest": "0.0.3",
  "releases": [
    {
      "version": "0.0.3",
      "codename": "Lichen",
      "name": "SPORE OS 0.0.3 «Lichen»",
      "branch": "v0.0.3",
      "size": "1.8 GB",
      "sfs_url": "https://github.com",
      "requirements": { "ram": "2 GB", "disk": "12 GB" },
      "desc": { "ru": "Стабильный релиз", "en": "Stable release", "de": "Stabile Version" }
    }
  ]
}
```

## Диспетчер обновлений внутри ОС
Читает `versions.json`, сверяет `VERSION_ID` из `/etc/os-release` и при обновлении переключает `/opt/spore` на нужный Git-тег, доустанавливает дельту пакетов и запускает `deploy.sh "$USER"` без потери данных пользователя.
