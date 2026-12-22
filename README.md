# YTDLP Studio

**Magyar** · [English description](README.en.md)

**Magyar és angol nyelvű, ingyenes, telepítés nélkül használható videó- és hangletöltő Windowsra**, a
[yt-dlp](https://github.com/yt-dlp/yt-dlp) alapjaira építve. Parancssori ismeret nélkül
tölthetsz le videót, zenét vagy feliratot – akár csak egy kiválasztott részletet.

**Telefonra is:** az Android-változat (Android 10 vagy újabb) a
[YTDLP Studio Android](https://github.com/X1wer/YTDLP-Studio-Android) oldalon érhető el,
APK-fájlként a [Kiadások](https://github.com/X1wer/YTDLP-Studio-Android/releases/latest) között.

![YTDLP Studio](docs/screenshots/main-light.png)

> Csak olyan tartalmat tölts le, amelyhez jogod van (pl. saját, nyílt licencű vagy a
> szolgáltatás által engedélyezett tartalom). A program DRM-védelmet nem kerül meg.

## Funkciók

- **Videó letöltése** MP4, MKV vagy WebM formátumban, választható minőséggel (4K-ig, ha
  elérhető), újrakódolás nélkül. MP4-nél azonos felbontáson a legjobban lejátszható kodeket
  választja. Becsült fájlméret már letöltés előtt.
- **Csak hang**: MP3, M4A, AAC, Opus, FLAC, WAV vagy az eredeti hangsáv átkódolás nélkül,
  borítóképpel és metaadatokkal.
- **Csak felirat**: SRT vagy VTT.
- **Feliratok**: eredeti (feltöltött), automatikus (beszédfelismerés) és a YouTube által
  automatikusan fordított feliratok; több nyelv egyszerre; külön fájlba vagy a videóba
  ágyazva, nyelvi címkével.
- **Többnyelvű hangsávok** (pl. szinkronok): egy vagy több sáv; több sáv egy MKV-fájlba
  nyelvi címkével, hang módban pedig külön fájlokba. „AI-szinkron” címkét csak akkor mutat,
  ha a YouTube így jelöli.
- **Időbeli vágás**: idővonal két végponttal, kézzel írható időpontok, fejezetválasztó,
  előnézet-lejátszóból kijelölhető kezdő- és végpont. Csak a kért szakasz töltődik le;
  gyors (újrakódolás nélküli) vagy pontos vágás; a feliratok időzítése is igazodik.
- **Lejátszási listák és csatornák**: listanézet kijelöléssel, kereséssel, almappával és
  sorszámozással.
- **Letöltési sor**: „Letöltés most” vagy „Hozzáadás a sorhoz”; haladás, sebesség,
  hátralévő idő, megszakítás, újrapróbálás, kész fájl és mappa megnyitása. A be nem fejezett
  letöltések kilépéskor megmaradnak: a következő indításkor a program megkérdezi, folytassa-e
  őket (a félig letöltött fájlnál onnan folytatja, ahol abbamaradt, ha lehet).
- **Az összetevők frissítése** a programból, egy gombnyomással: yt-dlp (Stable vagy Nightly),
  Deno és FFmpeg, a hivatalos GitHub-kiadásokból, SHA-256 ellenőrzéssel, csere előtti
  próbafuttatással és az előző verzió visszaállításának lehetőségével. Hetente egyszer magától is
  megnézi, van-e újabb (csak szól, magától nem telepít; kikapcsolható).
- **Magyar és angol felület** (Beállítások → Nyelv / Language; alapból a Windows nyelve szerint).
- **Állítható méret** gyengénlátóknak: Beállítások → *Méret (betűk és gombok)*, 100–200%; a
  betűk, a gombok és az ikonok együtt nőnek (csak a képernyőn elférő méret választható).
- Világos/sötét téma, DPI-skálázás, érthető hibaüzenetek, részletes napló.
- **Portable**: nem kell Python, FFmpeg vagy más telepítés; USB-meghajtóról is fut, a
  beállításokat a saját `data` mappájába menti. Nincs reklám, követőkód vagy telemetria.

## Indítás (portable verzió)

1. Töltsd le a legfrissebb `YTDLPStudio-<verzió>-Windows-x64-portable.zip` fájlt a
   [Kiadások (Releases)](https://github.com/X1wer/YTDLP-Studio/releases) oldalról.
2. Csomagold ki egy **írható** mappába (pl. `Dokumentumok\YTDLPStudio` vagy pendrive).
   Ne a ZIP-ből közvetlenül indítsd.
3. Indítsd el a `YTDLPStudio.exe` fájlt. (Az első indításkor a Windows SmartScreen
   figyelmeztethet, mert a program nincs digitálisan aláírva: „További információ” →
   „Futtatás mindenképp”.)

A mappa tartalma:

```text
YTDLPStudio.exe        a program
_internal\             a program futtatókörnyezete (Python, Qt) – ne töröld
bin\                   yt-dlp.exe, ffmpeg.exe, ffprobe.exe, deno.exe
licenses\              licencek és harmadik féltől származó összetevők
data\                  beállítások, napló, gyorsítótár (első indításkor jön létre)
README.md, CHANGELOG.md, VERSIONS.txt
```

## Használat

1. **Link beillesztése** – másold ki a videó vagy lejátszási lista linkjét, majd kattints a
   **Beillesztés** gombra (vagy húzd a linket az ablakra, vagy írd be és nyomj Entert).
2. **Elemzés** – a program lekéri a videó adatait (cím, hossz, minőségek, hangsávok,
   feliratok). Ez néhány másodperc; közben a gomb „Mégse” lesz.
3. **Mit szeretnél letölteni?** – válaszd a *Videó*, *Csak hang* vagy *Csak felirat* módot,
   majd a formátumot és a minőséget. Ritkább beállítások a *További beállítások* alatt.
4. **Hangsávok, feliratok** – jelöld be a kívánt nyelveket (keresővel, típusszűrővel).
   Ha nem jelölsz hangsávot, az eredeti hang kerül a fájlba.
5. **Vágás (opcionális)** – kapcsold be a *Csak egy részlet letöltése* kapcsolót, és húzd a
   végpontokat vagy írd be az időket (pl. `00:15:30` – `01:42:00`).
6. **Letöltés most** (azonnal indul) vagy **Hozzáadás a sorhoz** (sorra kerülve indul).
7. A jobb oldali **Letöltések** panelen nyisd meg a kész fájlt (▶) vagy a mappáját.

Billentyűk: `Enter` – elemzés, `Ctrl+L` – linkmező, `Ctrl+Enter` – Letöltés most,
`F5` – újraelemzés.

**Nagyobb betűk és gombok:** **Beállítások** → *Méret (betűk és gombok)* → pl. *150%* →
**Mentés**, majd az újraindítás után az egész ablak nagyobb. Visszaállítás ugyanitt: *100% (normál)*.

**Félbemaradt letöltések:** ha letöltés közben vagy várakozó letöltésekkel lépsz ki, a következő
indításkor a **Letöltések** panel tetején megjelenik a *Félbemaradt letöltések* sáv: **Folytatás**
(a letöltések újra elindulnak) vagy **Elvetés** (törlődnek a listából, a félkész fájlokkal együtt).

**Az összetevők frissítése:** **Eszközök és frissítés** → **Frissítések keresése**. A program
megmutatja, melyik összetevőből (yt-dlp, Deno, FFmpeg) van újabb, és mekkora a letöltés (az
FFmpeg kb. 200 MB). A **Frissítés** gomb mindet egyszerre frissíti, sorban. Mindegyiket a hivatalos
kiadásból tölti le, SHA-256-tal ellenőrzi, és csere előtt kipróbálja (az FFmpeg például készít egy
egy másodperces próbavideót); ha bármi nem sikerül, a régi változat marad. Az előző változat
megmarad (az FFmpegé kb. 350 MB), és a sor melletti **Előző verzió** gombbal visszaállítható.
Futó letöltés közben nem frissít. Hetente egyszer, induláskor magától is keres: ha talál újabbat,
a főablak tetején szól (**Megnézem** / **Később**); ez ugyanitt kikapcsolható. Ha a RepoShelf
frissíti a programot, az új csomagban lévő (a kiadáskor legfrissebb) összetevők kerülnek a helyükre.

## Gyakori hibák

| Üzenet | Teendő |
|---|---|
| *Hozzáférés megtagadva (403)* / *YouTube-ellenőrzés sikertelen* | **Eszközök és frissítés** → Frissítések keresése → Frissítés (szükség esetén a yt-dlp Nightly csatornája). |
| *A YouTube ellenőrzést kér* (robotellenőrzés) | A program magától kivár, majd újrapróbálja (lásd lent). Ha tartósan fennáll, frissítsd az összetevőket. |
| *A YouTube nem adja ki a fordított feliratot* | A videó letöltődik, csak a fordított felirat marad el. Ez a programból nem oldható meg (lásd lent) – válaszd az eredeti nyelvű vagy az automatikus feliratot. |
| *Korhatáros videó* | Bejelentkezett böngésző sütijei szükségesek (Beállítások → Böngészősütik). |
| *A kért formátum nem érhető el* | Válassz „Legjobb elérhető” minőséget vagy másik formátumot. |
| *Hiányzik: ffmpeg / yt-dlp* | Csomagold ki újra a teljes ZIP-et; a `bin` mappának a program mellett kell lennie. |
| *Nincs írási jogosultság* | Válassz másik mentési mappát, vagy ne a `Program Files` mappából futtasd. |

Részletek: **Napló** gomb, illetve `data\logs\ytdlp-studio.log`.

### Robotellenőrzés és „túl sok kérés” – mit csinál a program?

A YouTube hálózatonként (IP-címenként) korlátozza, hány kérést fogad el rövid idő alatt.
Sok egymás utáni elemzés vagy letöltés után ideiglenesen „robotellenőrzést” kér, vagy
429-es („túl sok kérés”) hibát ad. Ez általában néhány perc–óra alatt magától megszűnik.

- **Kevesebb kérés:** egy letöltés – feliratokkal együtt – csak az elemzéskor kérdezi le a
  YouTube-ot; maga a letöltés az elemzés adataiból dolgozik. Lejátszási listáknál a program
  rövid szüneteket tart a kérések között.
- **Automatikus várakozás:** korlátozáskor a letöltési sor 15 percig nem indít új letöltést
  (a panelen visszaszámláló és „Folytatás most” gomb látszik), utána magától folytatódik, és
  az érintett letöltést egyszer újrapróbálja.

**Miért nem lehet az ellenőrzést a programban (vagy egy felugró ablakban) elvégezni?**
A YouTube a letöltőprogramoknak nem küld kitölthető ellenőrzést (például képes feladványt),
csak elutasítja a kérést egy hibakóddal vagy egy „Sign in to confirm you're not a bot”
üzenettel – nincs mit megjeleníteni. A böngészőben azért nem jön elő a probléma, mert a
YouTube saját lejátszója minden kérésnél automatikusan igazolja magát belső jelekkel, amelyeket
a letöltőprogramok nem kapnak meg; ezek utánzása a YouTube védelmének megkerülése lenne, amit
a program nem tesz. Egy beépített böngészőablakban sem jelenne meg semmi, és a Google oda nem
engedi a bejelentkezést. A program ezért csak kivár, kevesebb kérést küld, és érthetően jelzi a
helyzetet. (Korhatáros videókhoz a Beállításokban megadható egy bejelentkezett böngésző –
Firefox ajánlott –, amelynek sütijeit a yt-dlp a lekéréshez olvassa; a program nem menti el őket.)

**Automatikusan fordított feliratok:** a YouTube ezeket jelenleg csak a saját lejátszójában
jeleníti meg, letöltésre nem adja ki. A válasza ugyan „túl sok kérés” (429), de várakozás után
is ugyanez jön, ezért a program ilyenkor nem várakoztatja a sort: a videót letölti, a hiányzó
feliratot a letöltési kártyán (lenyitva) érthetően jelzi. A feliratlistában a „fordítás” típusú
elemeknél ez már letöltés előtt látszik. Az eredeti nyelvű és az automatikus
(beszédfelismeréses) felirat letölthető.

## Ismert korlátozások

- A YouTube automatikusan fordított feliratainak letöltését a szolgáltató jelenleg gyakran
  429-es hibával elutasítja (2026 novemberében tesztelve); az eredeti és az automatikus
  (beszédfelismeréses) feliratok működnek.
- Gyors vágásnál a kép a legközelebbi kulcskockánál kezdődhet (néhány tized másodperc);
  a pontos vágás a részletet újrakódolja (lassabb). WebM pontos vágása különösen lassú.
- Élő közvetítés vágása nem támogatott; élő adás letöltése a közvetítés végéig tart.
- Az előnézet-lejátszó a videó alacsony felbontású változatát játssza le; ha egy oldalon
  nem érhető el, a „Megnyitás böngészőben” gomb használható.
- Chrome/Edge újabb verzióinál a sütik titkosítása miatt a böngészősütik olvasása
  sikertelen lehet; Firefox ajánlott.
- A program nincs digitálisan aláírva (SmartScreen-figyelmeztetés lehetséges).

## Buildelés forrásból

Követelmény: Windows 10/11 x64, **Python 3.11–3.13 (64 bites)**, internetkapcsolat.

```powershell
build\build_windows.cmd
```

vagy PowerShellből: `powershell -ExecutionPolicy Bypass -File build\build_windows.ps1`

A szkript:
1. letölti a legfrissebb hivatalos **yt-dlp**, **Deno** és **FFmpeg** (FFmpeg-Builds, win64-gpl)
   kiadást, és SHA-256-tal ellenőrzi őket (a már letöltötteket újrahasznosítja);
2. projektlokális `.build-venv` környezetbe telepíti a PyInstallert és a PySide6-ot;
3. lefuttatja az automatikus teszteket (`-SkipTests` kapcsolóval kihagyható);
4. elkészíti a `dist\YTDLPStudio\` portable mappát és a
   `dist\YTDLPStudio-<verzió>-Windows-x64-portable.zip` csomagot (+ `.sha256`).

`-OfflineTools`: a `bin\` mappában lévő eszközöket használja, letöltés nélkül.
GitHub Actions: a `.github/workflows/build-windows.yml` ugyanezt futtatja Windows-runneren.

### Forrásból futtatás és tesztek

```powershell
python -m venv .build-venv
.build-venv\Scripts\python -m pip install -r build\requirements-build.txt
.build-venv\Scripts\python start.py
cd tests
..\.build-venv\Scripts\python -m unittest discover -s .
..\.build-venv\Scripts\python live_check.py      # valós hálózati ellenőrzés (kb. 3 perc)
```

Forrásból futtatáshoz a `yt-dlp.exe`, `ffmpeg.exe`, `ffprobe.exe` és `deno.exe` a `bin\`
mappába kell (a buildszkript letölti őket).

## Projektszerkezet

```text
src/ytstudio/        forráskód
  core.py            metaadatok értelmezése, formátumválasztás, yt-dlp-argumentumok
  engine.py          elemzés, letöltés, haladás, feliratok, vágás, véglegesítés
  subtitles.py       SRT/VTT vágás és időeltolás
  updater.py         összetevők frissítése: yt-dlp, Deno, FFmpeg (SHA-256, próba, visszaállítás)
  errors.py          magyar hibamagyarázatok
  langs.py           nyelvnevek, ISO 639-2 kódok
  settings.py        portable mappák és beállítások
  ui/                Qt-felület (főablak, sor, párbeszédablakok, vezérlők, téma, ikonok)
assets/              ikon
tests/               automatikus tesztek, minták, élő ellenőrzés
build/               buildszkriptek, PyInstaller-leírás, ikongenerátor
docs/                licencek, tesztjelentés, képernyőképek
dist/                kész portable mappa és ZIP (build után)
```

## Függőségek és licencek

| Összetevő | Szerep | Licenc |
|---|---|---|
| YTDLP Studio | a program | MIT |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | videóadatok és letöltés | Unlicense |
| [FFmpeg](https://ffmpeg.org/) ([FFmpeg-Builds, korábban BtbN](https://github.com/FFmpeg-Builds/FFmpeg-Builds)) | összefűzés, konvertálás, vágás | GPL v3 |
| [Deno](https://deno.com/) | YouTube JavaScript-ellenőrzései | MIT |
| [Qt 6 / PySide6](https://doc.qt.io/qtforpython/) | grafikus felület, előnézet | LGPL v3 |
| Python 3.11 | futtatókörnyezet | PSF |
| PyInstaller | csomagolás | GPL + bootloader-kivétel |

A teljes licencszövegek és a forrásokra vonatkozó tájékoztatás a `licenses` mappában
(forrásban: `docs/licenses`) található. A csomagban lévő FFmpeg pontos forrása (az FFmpeg forrása
a build commitjánál és a build teljes receptje) minden kiadás oldalán, a ZIP mellett letölthető
(`FFmpeg-source-….tar.gz`, `FFmpeg-Builds-recipe-….tar.gz`); a részleteket a
`licenses\FFmpeg-SOURCE.txt` írja le. A program nem küld adatot a felhasználó tudta
nélkül: hálózati kérés csak a megadott linkekhez, az előnézeti képekhez és a GitHub kiadási
oldalaihoz történik – ez utóbbi kérésre, valamint a heti frissítéskereséskor (induláskor, legfeljebb
hetente egyszer; az **Eszközök és frissítés** ablakban kikapcsolható). A kéréshez a program csak a
saját nevét és verzióját küldi.

A YTDLP Studio saját kódja MIT-licencű (`LICENSE`).
