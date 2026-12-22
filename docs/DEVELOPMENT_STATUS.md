# Fejlesztési állapot és további lehetőségek

**Aktuális verzió: 0.5.0** (2026-12-22). A változások a `CHANGELOG.md`-ben, a tesztek
eredménye a `docs/TEST_REPORT.md`-ben olvasható.

## Architektúra röviden

- `core.py` – tiszta logika (nincs I/O): yt-dlp JSON → modellek, formátumválasztók,
  argumentumlisták, méretbecslés. Minden felhasználói érték ellenőrzött; parancssor-sztring
  nem készül (nincs shell injection), a fájlnevek a yt-dlp `--windows-filenames`
  szabályaival és saját mappanév-tisztítással készülnek (nincs path traversal).
- `engine.py` – folyamatkezelés: elemzés, `DownloadTask` (saját munkamappa, haladás,
  feliratok, helyi vágás, beágyazás, ütközésmentes véglegesítés), Windows Job Object.
- `updater.py` – az összetevők (yt-dlp, Deno, FFmpeg) frissítése a hivatalos GitHub-kiadásokból:
  SHA-256, csere előtti próba, `.bak` mentés és visszaállítás, heti keresés ütemezése.
- `ui/` – PySide6-felület; a hosszú műveletek háttérszálon futnak, a felület csak Qt-jelzéseket
  kap, így letöltés közben sem fagy le.

## További fejlesztési lehetőségek
1. Kódaláírás (SmartScreen-figyelmeztetés megszüntetése) – tanúsítvány szükséges (a felhasználó
   döntése szerint egyelőre nincs).
2. Automatikusan fordított YouTube-feliratok: a YouTube jelenleg 429-cel elutasítja őket; ha a
   yt-dlp új megoldást ad (pl. PO-token támogatás), a program frissítés után automatikusan
   profitál belőle.
