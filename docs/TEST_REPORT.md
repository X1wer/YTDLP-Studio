# YTDLP Studio – tesztjelentés

## 0.5.0 (2026-12-22) – az FFmpeg és a Deno frissítése a programból, heti keresés, az FFmpeg forrása

| Ellenőrzés | Eredmény |
|---|---|
| Automatikus tesztek | ✅ **99/99** (21 új: `test_updater.py` +13, `test_tools_dialog.py` 8; `QT_QPA_PLATFORM=offscreen`) |
| Kiadások értelmezése | ✅ Deno (`denoland/deno`), FFmpeg (`FFmpeg-Builds/FFmpeg-Builds` – korábban `BtbN/FFmpeg-Builds`, ugyanaz a tároló, a régi név alatti cím is elfogadott): a legnagyobb sorszámú napi build, a `-shared` és a `latest` kimarad; idegen letöltési cím elutasítva; az ellenőrzőösszeg-fájl két formátuma (sha256sum és a Deno PowerShell-listája) |
| Csere és visszaállítás (teszt) | ✅ az `ffmpeg.exe` és az `ffprobe.exe` együtt cserélődik és áll vissza; sikertelen próbánál, a csere utáni hibánál és hiányos csomagnál mindkét régi fájl marad, félkész mentés nem marad; kevés szabad helynél letöltés sem indul |
| Csere előtti próba a valódi FFmpeggel és Denóval (teszt, hálózat nélkül) | ✅ H.264/AAC próbavideó + MP3, ffprobe visszaolvasás; Deno `eval`; rossz eszköznél (ffprobe helyén ffmpeg) a próba elbukik |
| Felület (teszt) | ✅ egy gomb keres, egy gomb frissít (sorrend: yt-dlp, Deno, FFmpeg); egy összetevő hibája után a többi frissül, a hiba látszik; offline: érthető üzenet, a dátum nem mentődik; az „Előző verzió” gomb csak mentésnél látszik; frissítés közben az ablak nem zárható; heti keresés csak esedékesen és bekapcsolva; „Később” elrejti a sávot; angol felületen nem marad magyar szöveg |
| **Éles próba valódi letöltéssel** (a program másolatán, régebbi eszközökkel, valódi Windows-platformon, képernyőn kívüli ablakkal) | ✅ keresés: yt-dlp 2026.10.26, Deno 2.9.8, FFmpeg N-128691 → frissíthető mind (összesen 261,6 MB); **Frissítés**: 265 s alatt mind kész (yt-dlp 2026.12.12, Deno 2.9.9, FFmpeg N-130505), a régiek `.bak`-ként megmaradtak a verziójukkal; az FFmpeg **Előző verzió** gombja visszaállította az N-128691-et (és újra frissíthetőnek jelezte); a heti keresés a főablakban kiírta: „Frissítés érhető el – Újabb változat: FFmpeg (kb. 196,7 MB letöltés)” |
| Elrendezés | ✅ az éles próba képein a keresés utáni sorok összenyomódtak (a verziószám alja levágódott) – javítva (állandó sormagasság, az ablak nő a szöveggel); regressziós teszt, amely a javítás nélkül elbukik; képernyőkép magyarul és angolul |
| Élő hálózati próba, csak a frissítési lépések (`tests/live_check.py`, a YouTube-os lépések kihagyva) | ✅ **3/3**: yt-dlp 2026.12.12; Deno 2.9.8 → 2.9.9 → visszaállítva 2.9.8; FFmpeg N-128691 → N-130505 (206 MB) → visszaállítva – mind ideiglenes mappában |
| RepoShelf | ℹ️ a kiadás fájlneve és szerkezete nem változott; a program a `bin\`-be frissít (mint eddig a yt-dlp-t), a RepoShelf egy későbbi programfrissítéskor a csomag (kiadáskori, legfrissebb) eszközeit teszi vissza |
| Tesztfolyamat kilépése | ✅ az első CI-build megállt: a 99 teszt sikeres volt, de a tesztfolyamat kilépéskor véletlenszerűen összeomlott (0xC0000409, helyben kb. 60%-ban) – a tesztben a mockok hivatkozást tartottak a szülő nélküli Eszközök-ablakokra, ezért a Python a Qt leállása után bontotta le őket. Javítva (minden teszt végén lebontás); utána 12/12 és a teljes sor 5/5 futása tiszta. A programban a heti keresés szála kilépés közben már nem jelez a bezáródó ablaknak |
| Választógomb (bejelölve) | ✅ kör alakú keret és pont (eddig az 5 px-es keret és a 9 px-es sugár lekerekített négyzetet adott); világos és sötét témában, letiltva is látszik a választás (képernyőkép) |
| Helyi build (Windows PowerShell 5.1, Python 3.11.9, PyInstaller 6.22.3, yt-dlp 2026.12.12, Deno 2.9.9, FFmpeg N-130505) | ✅ 99/99 teszt a buildben; ZIP 239 MB, 143 fájl, `/` útvonalak; `--selftest` ok (0.5.0, mind a 4 eszköz). Két javítás kellett: a PS 5.1 a GitHub-válasz tömbjét egy elemként adta (változóba téve javítva); a helyi futtatás elérte a GitHub névtelen óránkénti korlátját (a CI a saját tokenjével kérdez) |
| FFmpeg pontos forrása | ✅ a build a legújabb napi FFmpeg-buildet (`autobuild-2026-12-21-12-44`) használja, rögzíti az FFmpeg commitját (`065ec55e1d…`) és a recept commitját (`ffcad35d07…`); letölti `FFmpeg-source-N-130505-g065ec55e1d.tar.gz` (18,8 MB) és `FFmpeg-Builds-recipe-ffcad35d07.tar.gz` (0,1 MB, benne a `scripts.d` a könyvtárak tárolóival és commitjaival), a főmappájukat ellenőrzi; a csomag `licenses\FFmpeg-SOURCE.txt` fájljában a nevük és SHA-256-juk egyezik |
| Valódi képernyőn, kattintással végzett próba | ❌ nem történt (a felhasználó gépén nem vettem el a fókuszt); az éles próba a valódi ablakkódot hajtotta végre, képernyőn kívül |

## 0.4.0 kiegészítés (2026-12-21) – állítható méret, megmaradó letöltési sor, szabványos ZIP

| Ellenőrzés | Eredmény |
|---|---|
| Automatikus tesztek | ✅ **78/78** (15 új: `test_scale.py`, `test_queue_persist.py`), a forrásból és a buildben is (`QT_QPA_PLATFORM=offscreen`) |
| Build (Windows PowerShell 5.1, Python 3.11.9, PyInstaller 6.22.3, yt-dlp 2026.12.12, Deno 2.9.9, FFmpeg N-130505 2026-12-21) | ✅ ZIP 239 MB, 142 fájl, mind `YTDLPStudio/…` alakú `/` útvonallal (a 0.3.0-s helyi buildben `\` volt); a Windows `Expand-Archive` mind a 142-t kibontja |
| A kész EXE önellenőrzése (`--selftest`, 150%, angol, virtuális Full HD képernyő) | ✅ nagyítás 1,5×, az ablak (1264×680) elfér a 1280×720 logikai területen, a nagyítás nem öröklődik a gyerekfolyamatokra, mind a 4 eszköz megvan |
| Méret 100/150/200% (forrásból, virtuális Full HD) | ✅ az ablak mindháromnál elfér; 1366×768-as képernyőn csak 100% és 125% választható (teszt) |
| Képernyőképek (valódi betűkkel, rejtett ablakból) | ✅ főablak 150%-on, Beállítások ablak, *Félbemaradt letöltések* sáv magyarul (100%) és angolul (125%) |
| Valós próba: letöltés közben kilépés → újraindítás → Folytatás (BBB, M4A) | ✅ kilépés 0,1 s alatt (eddig akár 8 s), a félkész `.part` fájl megmaradt, visszatöltve ugyanazzal a munkamappával, szüneteltetett sorral és sávval; folytatás után kész, a sorfájl és a munkamappa törlődött |
| Élő hálózati próba (`tests/live_check.py`) | ✅ **11/12**, 0 hiba, 1 külső (a YouTube az automatikusan fordított feliratot 429-cel elutasítja – ismert) |
| Második monitorra visszaállított ablak | ⚠️ a logika a visszaállított hely szerinti képernyőhöz igazít; a próbakörnyezet ezt nem utánozza hűen, valódi második monitoron nem ellenőrzött |
| Valódi képernyőn, kattintással végzett próba | ❌ nem történt (a felhasználó gépén nem vettem el a fókuszt); a felület képernyőképekkel és Qt-tesztekkel ellenőrizve |

Megjegyzés: az első élő próba (a régi teszttel) 3 hibát adott, egyik sem programhiba: az új FFmpeg a
németet `ger` kóddal írja az MKV-ba (`deu` helyett, mindkettő helyes); egy átmeneti hálózati időtúllépés;
és a megszakítás ellenőrzését egy korábbi sikertelen lépés (szándékosan megtartott) munkamappája
zavarta. A teszt most mindkét nyelvkódot elfogadja, és a megszakítást külön mappában ellenőrzi.

## 0.3.1 kiegészítés (2026-11-09) – feliratvágás

| Ellenőrzés | Eredmény |
|---|---|
| Automatikus tesztek | ✅ **63/63** (`QT_QPA_PLATFORM=offscreen`) |
| WebVTT `STYLE`/`REGION`/`NOTE` blokkok vágás után | ✅ az első feliratsor előttiek megmaradnak, a feliratok közötti `NOTE` elmarad; fejléc nélküli VTT-nél a `WEBVTT` sor a blokkok elé kerül. A teszt a régi kóddal elbukik. |
| Részletben üres felirat (valódi FFmpeg-gel) | ✅ a magyar felirat beágyazódik, az üres japán kimarad (nincs beágyazási hiba, nincs üres fájl), egy figyelmeztetés; *Csak felirat* módban „Ebben a részletben nincs felirat” hiba. A teszt a régi kóddal elbukik. |
| Éles YouTube-letöltés | ❌ nem tesztelt (a módosítás a letöltés utáni lépéseket érinti, ezeket a tesztek valódi FFmpeg-gel lefedik) |

## 0.3.0 kiegészítés (2026-11-09) – angol felület

| Ellenőrzés | Eredmény |
|---|---|
| Automatikus tesztek | ✅ **59/59** (Windows-asztalon és képernyő nélküli `QT_QPA_PLATFORM=offscreen` módban is) |
| Fordítás teljessége | ✅ minden fordítandó szövegnek (~485) van angol párja, a helyőrzők egyeznek, nincs gyorsbillentyűt okozó „&” |
| Angol felület végigjárása (teszt) | ✅ kezdőképernyő, videó (24 hangsáv, 174 felirat), mindhárom mód, vágás, lejátszási lista, letöltési sor és várakozási sáv, Beállítások, Eszközök, Napló, Részletek: **0 magyar szöveg** (ugyanez magyar módban 69 találatot ad, tehát a teszt érzékeny) |
| Képernyőkép (angol, világos és sötét) | ✅ |
| Nyelvváltás újraindítással | ✅ beállítás és újraindítás-kérdés bekötve; az újraindítást a kész EXE-vel ellenőrizni kell |

## 0.2.4 kiegészítés (2026-11-08)

A felhasználói visszajelzés szerint a böngészőben nem jelenik meg ellenőrzés, így az
„Ellenőrzés a böngészőben” funkció nem segített; eltávolítva.

| Ellenőrzés | Eredmény |
|---|---|
| Automatikus tesztek | ✅ **54/54** (a böngészős funkció tesztjei helyett: robotellenőrzésnél nincs hamis megoldási javaslat, csak magyarázat; fordított felirat 429 → „nem oldható meg” magyarázat, nincs várakoztatás; más felirat 429 → valódi korlátozásként kezelve; a feliratlistában a fordítások jelölése és súgója) |

## 0.2.3 kiegészítés (2026-11-08)

| Ellenőrzés | Eredmény |
|---|---|
| Automatikus tesztek | ✅ **56/56** (3 új: 429-es hibánál is felkínált böngészős ellenőrzés és a vezető ablak 429-es szövege; csak a hiányzó felirat újrapróbálása új feladatként, böngészővel, a videó újbóli letöltése nélkül; „Csak felirat” módban a 429 korlátozásként kerül besorolásra) |
| Képernyőkép | ✅ kész, de felirathibás kártya pajzs ikonnal és megoldási javaslattal; „Felirat újrapróbálása” vezető ablak |
| Bejelentkezett munkamenettel a YouTube kiadja-e a fordított feliratot | ❌ nem tesztelt (a felhasználó fiókjával nem próbáltam); a program ezt őszintén jelzi |

## 0.2.2 kiegészítés (2026-11-08)

| Ellenőrzés | Eredmény |
|---|---|
| Automatikus tesztek | ✅ **53/53** (3 új: lenyitható kártya valódi egérkattintással az állapotsorra, a „Technikai részletek” link a pontos yt-dlp-üzenetet adja át; pajzs gomb → böngészős újrapróbálás friss lekéréssel és a választott böngészővel; az „Ellenőrzés a böngészőben” ablak böngészőfüggő tanácsai és a beállítás mentése) |
| Hibatípusok | ✅ robotellenőrzés / túl sok kérés / bejelentkezés / sütihiba külön ismerve fel |
| Képernyőkép (világos és sötét) | ✅ lenyitott figyelmeztetés és hiba, várakozási sáv két gombbal, vezető ablak |
| Valós robotellenőrzés + böngészős igazolás | ❌ nem tesztelt: a teszt idején nem volt aktív korlátozás, és valódi felhasználói fiókkal nem próbáltam |

## 0.2.1 kiegészítés (2026-11-08)

Felhasználói hibajelentés: „AttributeError: 'NoneType' object has no attribute 'status'”
egy YouTube Shorts videó letöltésekor. A napló (`data\logs\ytdlp-studio.log`) szerint a
hiba a letöltési lista buboréksúgójában keletkezett, amikor az egérmutató a lista üres
része fölött állt meg (a Qt ilyenkor érvénytelen indexszel kéri a súgót). A letöltés
sikeres volt. Javítva mindkét listatípusban.

| Ellenőrzés | Eredmény |
|---|---|
| Automatikus tesztek | ✅ **50/50** (6 új: buboréksúgó-regresszió, korlátozás → várakozás + egyszeri automatikus újrapróbálás, hibatípus-besorolás, mentett elemzés használata és lejárt link esetén friss lekérés, kíméletes mód) |
| Valós: elemzés után letöltés (Me at the zoo, M4A + angol felirat) | ✅ a letöltés alatt **0** YouTube-oldallekérés (korábban 2 teljes lekérdezés feladatonként) |
| Valós: `--load-info-json` vágott részlettel (Big Buck Bunny) | ✅ |
| Automatikusan fordított magyar felirat (a hibajelentés videója) | ⚠️ továbbra is 429 – a YouTube elutasítja; a program figyelmeztet, a videó letöltődik |

---

# 0.2.0 – tesztjelentés

Dátum: 2026-11-08 · Gép: Windows 11 Pro 10.0.26200 x64 · Build-Python: 3.11.9 ·
PySide6/Qt 6.12.0 · yt-dlp 2026.10.26 (stable) · FFmpeg: BtbN win64-gpl · Deno 2.9.x

Jelölések: ✅ sikeres · ⚠️ külső korlátozás (nem a program hibája) · ❌ sikertelen

## 1. Automatikus tesztek (`tests/`, 44 db) – ✅ 44/44

| Modul | Db | Mit ellenőriz |
|---|---|---|
| `test_core.py` | 15 | időpont- és URL-ellenőrzés, valós YouTube-metaadat (24 hangsávos videó mintája): eredeti hangsáv felismerése, szinkron/AI-szinkron/narrált jelölés, felirattípusok (eredeti/automatikus/fordítás + forrásnyelv), lejátszási lista, formátumválasztók, MP4/MKV/WebM szabályok, `--encoding utf-8`, `--no-quiet`, vágás-argumentumok, felirat-ütközés kezelése, érvénytelen bemenetek elutasítása (injection-kísérletek), méretbecslés |
| `test_subtitles.py` | 6 | SRT/VTT vágás, időeltolás (kulcskocka-kompenzáció), VTT-fejléc és beágyazott időbélyegek, ékezetes fájlnév, CR-CR-LF sorvégek |
| `test_updater.py` | 4 | csak hivatalos letöltési cím, két SHA-256 forrás egyezése, verzió-összehasonlítás, telepítés + mentés + automatikus visszaállítás hibás frissítésnél + kézi visszaállítás |
| `test_engine.py` | 7 | teljes letöltési folyamat szimulált yt-dlp-vel **valódi FFmpeg-gel**: elemzés (videó/lista), magyar hibaüzenet (403), vágott videó beágyazott `hun`+`eng` felirattal, ütközésmentes „(2)” név a feliratokkal együtt, hangsávok külön fájlokba, nem végzetes feliratletöltési hiba, csak felirat (kézi + `.auto`), megszakítás < 5 s, helyi pontos vágás |
| `test_gui.py` | 11 | valódi Qt-ablak Windows-asztalon, egérkattintásokkal: üres állapot, hibás link magyar üzenete, **a minőségválasztó legördülő lista ténylegesen megnyílik** és a választás érvényesül, módváltás (Videó/Csak hang/Csak felirat) a releváns vezérlőkkel, **hangsávok jelölőnégyzetei** (több sáv → MKV kényszer), **keresés/szűrés nem törli a kijelölést**, felirattípus-szűrő és **felirat-jelölőnégyzetek**, vágási idővonal ↔ időmezők ↔ fejezetválasztó, Letöltés most / Hozzáadás a sorhoz, lejátszási lista (almappa, sorszám, nyelvek), sorkártyák és műveletek, futás közbeni témaváltás |

Futtatás: `cd tests` → `..\.build-venv\Scripts\python -m unittest discover -s .`
(a buildszkript a build előtt automatikusan lefuttatja, hiba esetén leáll).

## 2. Valós hálózati tesztek (`tests/live_check.py`) – a csomagolt yt-dlp/FFmpeg/Deno eszközökkel

Tesztanyag: *Big Buck Bunny* (Blender Foundation, CC BY 3.0), *Me at the zoo* (19 mp-es
nyilvános tesztanyag). A többnyelvű hangsáv ellenőrzéséhez egy 3 másodperces, utána azonnal
törölt részlet készült egy többnyelvű szinkronnal rendelkező nyilvános videóból.

Három futás történt ugyanazon a napon: **A** – a javítások előtt (16:xx), **B** – a végleges kóddal
(19:xx), **C** – külön a megszakítás ellenőrzése a javítás után. A B futás idejére a YouTube a
napi sok tesztkérés miatt ideiglenes robotellenőrzést kért ettől az IP-címtől; ezeket a
lépéseket a program helyesen, magyarul jelezte („A YouTube ideiglenesen robotnak nézte a
kéréseket…”), de a letöltés nem futott le.

| Ellenőrzés | A | B | Eredmény / mért érték |
|---|---|---|---|
| Elemzés (Big Buck Bunny) | ✅ | ✅ | 635 s, max. 2160p60 |
| Videórészlet MP4 360p, 01:00–01:10 | ✅ | ✅ | 10,03 s, 360p videósáv (+ beágyazott borítókép), 464 KB |
| WebM formátum érvényesül, 240p | ✅ | ✅ | `.webm`, AV1 + Opus |
| Csak hang MP3, 30 s részlet | ✅ | ✅ | 30,0 s MP3 |
| Feliratok beágyazva MKV-ba (en + de) | ✅ | ⚠️ robotellenőrzés | feliratsávok: `deu`, `eng` |
| Vágott részlet + felirat igazítása (00:05–00:12) | ✅ | ⚠️ robotellenőrzés | külön SRT, első felirat 00:00:00,318-nál |
| Csak felirat: YouTube automatikus magyar fordítás | ⚠️ 429 | ⚠️ 429 | a YouTube elutasítja; érthető figyelmeztetés |
| Több hangsáv egy MKV-ban (de + es, 3 s) | ✅ | ⚠️ robotellenőrzés | hangsávok: `deu`, `spa` (a fájl utána törölve) |
| Csatornalink → Videók lista | ✅ | ✅ | `@jawed` → „Videos” lista |
| Megszakítás 4K letöltés közben | ❌ → javítva, **C: ✅** | ⚠️ robotellenőrzés | C: azonnali leállás, 0 árva yt-dlp/FFmpeg, ideiglenes mappa törölve |
| Ékezetes mentési mappa | ✅ | ✅ | `Ékezetes ő ű mappa\Me at the zoo [jNQXAC9IVRw].m4a` |
| yt-dlp frissítés élesben (ideiglenes mappába) | ✅ | ✅ | GitHub-letöltés, SHA-256 OK, `--version` fut, előző verzió mentve |

Az **A** futás hibája (megszakítás után túl korán futó takarítás, a leállított FFmpeg még fogta
a fájlt) javítva lett: a takarítás rövid ideig újrapróbálkozik, és háttérszálon fut.

## 3. Valódi felületen végzett munkafolyamat (élő hálózattal) – ✅

A forrásból indított alkalmazásban, programozott egérkattintásokkal:
Beillesztés gomb (a vágólapon szöveg + link: „Nézd meg: https://…”) → a link kiemelése és
automatikus elemzés („Mégse” gomb az elemzés alatt) → videókártya bélyegképpel →
Minőség: 480p → vágás bekapcsolása, 00:02:00–00:02:15 → **Letöltés most** → a sorban
„Letöltés … %” → „Kész · 1,5 MB”, a fájl a célmappában:
`Big Buck Bunny … [aqz-KE-bpKQ] (00.02.00–00.02.15).mp4`.

## 4. Portable EXE

Build: `build\build_windows.ps1` (teljes, online futás) – ✅ kilépési kód 0.

| Lépés | Eredmény |
|---|---|
| yt-dlp 2026.10.26 | ✅ GitHub `digest` + `SHA2-256SUMS` egyezik, gyorsítótárból |
| Deno v2.9.8 ZIP | ✅ letöltve, SHA-256 OK |
| FFmpeg BtbN win64-gpl (N-128691, 2026-11-08) | ✅ letöltve (~200 MB), SHA-256 OK |
| Automatikus tesztek a build előtt | ✅ 44/44 |
| PyInstaller 6.22.3 onedir, verzióinfó, ikon | ✅ |
| Portable mappa | `dist\YTDLPStudio\` (≈ 550 MB kicsomagolva) |
| ZIP | `dist\YTDLPStudio-0.2.0-Windows-x64-portable.zip` (235 MB) + `.sha256` |

Ellenőrzés a kész csomaggal:

- ✅ **Indulás Python nélküli környezetben**: a mappa átmásolva ide:
  `%TEMP%\YTDLP próba ő ű\Hordozható mappa` (ékezetes, szóközös útvonal), indítás
  `PATH=C:\Windows\System32;C:\Windows` környezettel, `PYTHON*` változók nélkül.
  `YTDLPStudio.exe --selftest`: kilépési kód 0, ablak megnyílt, a négy eszköz verziója
  lekérdezhető (yt-dlp 2026.10.26, FFmpeg N-128691, FFprobe N-128691, Deno 2.9.8),
  Qt Multimedia betölthető. A betöltött modulok listája szerint a program kizárólag a saját
  `_internal\python311.dll` fájlját használja.
- ✅ **Portable adatkezelés**: a beállítások, a napló és a gyorsítótár a program saját
  `data\` mappájába került; a rendszerleíró adatbázist a program nem használja.
- ✅ **Grafikus indulás**: normál indításkor az ablak 1,1 mp alatt megjelent (rendszer szerinti
  sötét téma, sötét natív címsor, saját ikon), bezáráskor 0 kóddal kilépett
  (képernyőkép: `docs/screenshots/exe-dark.png`).

## 5. Nem tesztelt vagy korlátozottan tesztelt esetek

- **Tiszta, Python nélküli Windows-gép**: Windows Sandbox nem volt elérhető. Helyette a kész
  mappa ékezetes, szóközös útvonalra másolva, Python nélküli `PATH`-tal futott, és
  ellenőriztük, hogy csak a csomagolt `python311.dll`-t tölti be (lásd 4. pont).
- **Automatikusan fordított YouTube-feliratok**: a YouTube a teszt idején minden kérésre
  429-et adott (kézzel, a yt-dlp-vel közvetlenül is reprodukálva, késleltetéssel is). A program
  ezt érthető magyar figyelmeztetéssel jelzi, a videó letöltését nem akasztja meg.
- **Előnézet-lejátszó**: a lejátszó betöltése és a forrás-URL lejátszhatósága (FFmpeg-gel)
  ellenőrizve; a hang/kép lejátszását ember nem nézte végig.
- **GitHub Actions** workflow: nem futott (a tároló még nincs közzétéve).
- **Böngészősütik** (korhatáros videók): nem tesztelt (bejelentkezett fiókot igényel).
- **Nagyon nagy (több ezer elemes) lejátszási lista**: csak kis listával tesztelve; a lista
  nézet virtualizált (QListView), a flat-playlist elemzés nem tölti le az egyes videók adatait.
- **Nagy DPI**: valódi 150%-os monitor nem volt; 100%-on és `QT_SCALE_FACTOR=1.5`
  szimulációval ellenőrizve (képernyőképen: éles vektoros ikonok, arányos elrendezés).
- **Világos/sötét téma**: mindkettő képernyőképen ellenőrizve, a váltás újraindítás nélkül
  működik (GUI-teszt is).
