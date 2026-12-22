# OnTheSpot-B0NK3RS-Build (angepasste Version von OnTheSpot) – Changelog

Alle Arbeiten vom 3. November bis 22. Dezember 2026 auf einen Blick. Ab 2.5.0 heißt das Projekt **OnTheSpot-B0NK3RS-Build** (Fork von `ots-downloader/onthespot`, GitHub: `B0NK3RSx86/OnTheSpot-B0NK3RS-Build`). Grundlage war der Quellcode `onthespot-2.0.3.zip` (OnTheSpot 2.0.3, Web-App mit FastAPI-Backend und React-Oberfläche).

Neueste Version zuerst. „Behoben“ bedeutet Fehler, die schon im Original-Quellcode steckten.

---

## Build-Übersicht

Die Dateien stehen als Dateikarten im Chat „OnTheSpot customized“ zum Download. Mit der Prüfsumme (SHA-256) lässt sich jede Datei eindeutig zuordnen.

Unter Windows prüfen: `certutil -hashfile Datei SHA256` · am Mac: `shasum -a 256 Datei`

**Download-Hinweis:** Die Chat-App lässt `.exe`-Dateien nicht herunterladen. Herunterladbar sind nur die Zip-Dateien: alle Mac-Versionen (Builds 4–8), die Windows-Version 2.0.4 als Zip (Build 8b) und alles ab 2.1.0. Die einzelnen Windows-Exe-Dateien der Builds 1–8 lassen sich nicht mehr herunterladen. Ab 2.1.0 werden alle Builds nur noch als Zip geliefert und mit Versionsnummer archiviert.

| # | Datum | Version | Inhalt | Dateien und SHA-256 |
|---|---|---|---|---|
| 23 | 22.12.2026 | **2.5.2** (aktuell) | Windows: Spotify-Downloads funktionieren wieder (falsche Spotify-Bibliothek in den Windows-Builds 2.5.0/2.5.1); Mac nur Versionsnummer | Windows-Ordner-Zip `fcd5d97a224e35e5dc6e469ab009ab3f052e9966bcda679f31e3aecdc441194e` · Windows-Zip `5bc3f3869aef1e47e9f81114be70b4562132b305654a2a6384d535f3594383e0` · Exe `5c358e4fe28ea78c5c38716230790f4e3423202ce7f533e82b10fc5369137900` · Mac-Intel-Zip `31489a024ee9a8de3ea1a097c8027f13122313600ef799f93edfe5f95076ac7f` · Mac-Apple-Silicon-Zip `c193f573a870ace90ce3a3915edbbdc5aaa50578b3a6d0eaf5450fb7f1d5ba4c` · latest.json `3b6fe89a2606701aa4d04de7624b83269faba485977259b34280a6edc22271ab` · Quellcode-Zip `f7e91c77f6cdabb5a66c79bdd57a4b78401af2b193e7cf1e7ad00a0ae23e9ed3` |
| 22 | 04.12.2026 | **2.5.1** | Neues Logo erscheint nach dem Update sofort im App-Fenster und Browser-Tab (altes Logo blieb im Zwischenspeicher); Mac-Anleitung: Programmsymbol in Finder/Dock auffrischen | Windows-Ordner-Zip `92d1a795fc6e77e5935d4012f804f611922536b513c8c48d92690bc933f5d9c3` · Windows-Zip `829c81fe722047654b34d724739351af7a7c27d3f67354446b33fe5b6898ba68` · Exe `953af4466935d6dd99571eb187b1274aa4b3fc26add918da83c1e0a9c107a6cb` · Mac-Intel-Zip `f9cd79a7353c37e05303300fb4056d003e573a7acb6e6b320e09da09df8bd7b2` · Mac-Apple-Silicon-Zip `f0f7a0d89ecca6dfc522cee91b34c16d1ee00da2fce2a26d3f7b2930039736a5` · latest.json `75a65fb862c879ea9b5d47b4b7b6c6a0b42da8fda43e06375c2c0d4474eae249` · Quellcode-Zip `a4b6448ec90a3ec881ec95a02bbe22d8c04afe1d7b4190a7b30704d3cb62a24f` |
| 21 | 04.12.2026 | **2.5.0** Mac-Nachlieferung (Windows-Zips unverändert aus Build 20) | Mac: App startete nicht („No module named 'onthespot.main'“), Zugriffsrechte der Programmordner korrigiert; Versionsnummer bleibt 2.5.0 (auf Wunsch) | Mac-Intel-Zip `8277c4c6caa0effc6611fec677cfccc80bc2423d03cec063b5e9fedc2d9f8e3e` · Mac-Apple-Silicon-Zip `5dde6ad0b8673ce79298a9a3a43abb25a68f494ed5d38718f726b78c5e5f6d48` · Quellcode-Zip `c1f6d8a68c6378db4be39e24cd027e15cec0b897b6aa8661905eb4928bb21599` · latest.json `611ca0ab932aa6bc7fa8aa12ce412db2ce17c48f91f588cc6f7403571fb43b06` · Windows-Ordner-Zip `5452f70a6c1e76f78fb8aadc2fde5ef6a1abab43d361e4eff9e3e5e8f136a997` und Windows-Zip `433e8b541de7748f6808ad2545492135979790d4f0626655188e34ef33d68f42` wie Build 20 |
| 20 | 04.12.2026 | **2.5.0** OnTheSpot-B0NK3RS-Build (Mac-Zips fehlerhaft, ersetzt durch Build 21) | Online-Update aus dem eigenen GitHub-Repository, Anzeige der Original-Version mit Download-Knopf, neues blaues Logo und Farbschema, „B0NK3RS Build“ neben der Versionsnummer, Tidal-Anmeldung korrigiert, Lizenzdateien in jedem Paket | Windows-Ordner-Zip `5452f70a6c1e76f78fb8aadc2fde5ef6a1abab43d361e4eff9e3e5e8f136a997` · Windows-Zip `433e8b541de7748f6808ad2545492135979790d4f0626655188e34ef33d68f42` · Exe `f227af21bd7feeed3ac2dc9540d1946dda4c11f020b668a2fc4c2942545b023e` · Mac-Intel-Zip `1b1546abb9689aaede4c5528be690bb9d9a7317865adc30b2b535fe3610d9ef8` · Mac-Apple-Silicon-Zip `bbae6ab1b34cc350aa719b89921f80365d257d07177d3ffb60e9104291153bb0` · latest.json `36f021b0e70d7e942dc20e89484374d691eca56c593d935e5acd4be2761f2593` · Quellcode-Zip `10646151782c0c43688cd2eda00e44ca08284b9f834d2b03160090f6311983ee` |
| 19 | 01.12.2026 | **2.4.0** | Backup & Restore unter Diagnostics: Einstellungen/Sicherung exportieren und importieren, Windows ↔ macOS, Anmeldedaten optional passwortgeschützt; Crunchyroll-Anmeldung; Oberfläche aufgeräumt | Windows-Ordner-Zip `cebf30ee6922d29f0aea6b1e017535e93687e0fa4858818646de0a942dee11cf` · Windows-Zip `3afb5746e070a3570691afcd10b1c2d598fee6e13c91108f2079eb4c93a2a735` · Exe `d5b64cc4d5424257ba00564bb1ead8ac1a4429982a1aace4e0afb3da45ecd130` · Mac-Intel-Zip `516587e630b0828e3ca6c8d676277d01b9783f5c8e76d74076f3012f83e5f66f` · Mac-Apple-Silicon-Zip `277fe3262f1b6ee2f71ab56bece4484315377ef1c8a30076e22e59aa87414476` · Quellcode-Zip `7b60fc363570dea6b4eecb9beffcc3cf66630c17f88d782d0fd3315d88cf8ba0` |
| 18 | 01.12.2026 | **2.3.2** Sicherheitsprüfung | Schutz gegen Fernsteuerung durch fremde Webseiten, Export-Fehler behoben, toter Code entfernt; Versionsnummer bleibt 2.3.2 | Windows-Ordner-Zip `86c52733c2acb1bf93f221e41ee4c005841944c62f7db50e3516e6487362fc81` · Windows-Zip `183c932148466a99d190131b5136156b778407585b19f3b5ce5a70b54ed1224d` · Exe `0d5ac1867fed4188930a1bada409d194ff27071313ff8c2fd049678cc45cf488` · Mac-Intel-Zip `11d248fc0f4ffcd9cc496f894415b2e81a704cf862c508dd69a24d7e8d544e9f` · Mac-Apple-Silicon-Zip `12a5e4b1377b2e14605d317f30c9e05f4d153cc901c5c467e8756e087c2d9132` · Quellcode-Zip `56d51e96170e751de6e04fa53f54dd2e27ef2db1d40d615b566299d73b155d8f` |
| 17 | 01.12.2026 | **2.3.2** Windows-Nachlieferung | Nur Windows: Update aus Zip mit eigenem Statusfenster „OnTheSpot update“, ohne Programmkopie, schneller; Versionsnummer bleibt 2.3.2 | Windows-Ordner-Zip `34e73cd41c415dabc20952ecc80ad3c53e5a9e9b21f5db8815e323b48851eaa9` · Windows-Zip `265d4a95d2cd5cc17cf223447c481220b52a744419e7df477341f48890b1733c` · Exe `d9628e29676d6f0966e66f9fccf8dfb511b736a54185dd0342e1b3bb9bddb990` · Quellcode-Zip `35cdfce9a238cf183e2be10cc910d31f21224b927bbadc1ff14a4f5647ba5054` (Mac-Zips unverändert aus Build 16) |
| 16 | 30.11.2026 | **2.3.2** | Grünes OnTheSpot-Logo im Fenster, in der Taskleiste und oben in der Oberfläche; Konten melden sich beim Start gleichzeitig an | Windows-Ordner-Zip `808547173e678c006c44e72e7420bdda0717256812e44b7dfaeda16887208d57` · Windows-Zip `02b643836c36e2bdcfd47f7d48f5719f988f56e5c7e3bab15a8f3f637c44e3dc` · Exe `eb340f4f7a4568a85a79fe0f51509649ade65b29129eb78b3eb1f73b52e911c6` · Mac-Intel-Zip `fa44b7b12c9162dac61ff5c58c5368319c715b56cce6e16c21e7dde5010fafcf` · Mac-Apple-Silicon-Zip `c94dbd6be049275b66d36fab50c419206435b21cc39a43674212d8d99d93acab` · Quellcode-Zip `af9fe560c6e5ab7a980b18fee248f3e479cf750dcc27a98b80fe547f9546b074` |
| 15 | 30.11.2026 | 2.3.1 | Mac: Start aus schreibgeschützter Kopie (App Translocation) wird erkannt und erklärt | Mac-Apple-Silicon-Zip `ab303386ddcaaeb7d400e5329732374ffc848289b7947f16698122da77785a16` · Mac-Intel-Zip `addfe1b7237c5d71e60b018099a057d4cb1e906e39f3aac95a35dae6f3b4f151` · Windows-Ordner-Zip `354e8ca1f96d24b062d9edbdc8e1942e88cd409a79d71ed3c931ca5b03bf2f1e` · Windows-Zip `46824ad752d473b2df14bb0545761dac2fa5d6b60f96cb3ffa6388fcf2595005` · Exe `bc88291e48e7f3202fd77f8015145a08c6a848bd33091cd6e676a60a851ee6c7` · Quellcode-Zip `59a4639d243f96a2d9ca7602b528e6bae24590fe14a25573213828faa19026bf` |
| 14 | 26.11.2026 | 2.3.0 | Eigenes App-Fenster, das sich beim Beenden mitschließt; Hinweis auf Spotify Client ID/Secret; Update mit Fortschrittsanzeige, klaren Fehlern und Protokoll, Ordner-Version schneller | Windows-Ordner-Zip `8e6ac5ab045c64f3334fcc40f1c68fc09a2059c4c47664aa9352ad0072738699` · Windows-Zip `d29c082f94d29af3ec225d2fe9de132e502aaddd881efbba360b719d7dbb9e18` · Exe `45d1f3c084423b4d051c6a937f54b301a4e9cbef727dd4a7fe44b96a714ec2f2` · Mac-Intel-Zip `3dd85f10fa8eac2ba4d39a190a4c90251ef079f1dad34b37f018ae6d9773b56e` · Mac-Apple-Silicon-Zip `c4b97fb6d7a1674aaae2eb4caf16d28adccd40b0a96d6e0033be06877fa5292e` · Quellcode-Zip `4bd7bc1ff1e33e9e8fa3901af17a20860cb1a11f96026bac4511aa61802f0bd1` |
| 13 | 20.11.2026 | 2.2.1 | Neu: Mac mit Apple-Chip (M1/M2/M3/M4); Update erkennt Intel- und Apple-Mac-Zips | Mac-Apple-Silicon-Zip `a55b08bcaed597fa9007e9e0476286a9a140f464c162693edb5b15c26a07d4f4` · Mac-Intel-Zip `7e9c80afc70cbaff81c08a641db151344887c12f130c70bcad9973d28c72cdd0` · Windows-Ordner-Zip `ac7a3946853d52d6fa2f0e7101e701d6334d0cf46b1b1277bb0d29a40e9e7373` · Windows-Zip `2a792a5febd98c9a91d97e0d2f29a56cd80bbf23d9b05ce1e68401f58c8241a1` · Exe `17fb4a943dca560684f11334bdc652b083b610a8bf791fedcbdd9d42afb93880` · Quellcode-Zip `01aa92b7edf844b860f729f3ffa7fa253e0ef84eee422c1f28c7c52bbbb85998` |
| 12 | 18.11.2026 | 2.2.0 | Update über eine lokale Datei inkl. Rückkehr zur vorherigen Version, Online-Prüfung nur noch als Hinweis, Explizit-Kennzeichnung 🅴 korrigiert | Windows-Ordner-Zip `fa44038c230a59696d122c30659f43711348943bd3577920677f10d59419f3b1` · Windows-Zip `6e9fc15267d15d12c43d05b1d2c0cd8c337e5985a4253cffb8eb4eb39dce2cc8` · Exe `a7373d62efda3dc6d1ea8cbd3a63af3daae0c1273c00e253be5c5cf8803f5b6c` · Mac-Zip `d33839680b44b385107d1886c567ce3d045837527f7cf538403fed82618bf172` · Quellcode-Zip `2d177f666ab1ce7631c18674f2e48cc613f4ed927536f96286c8c18eaa4b372e` |
| 11 | 13.11.2026 | 2.1.2 | „Â“ in Formatnamen behoben, MP3 als CBR gekennzeichnet, „Target Format“, „Connected Services“, keine Formatauswahl mehr in der Queue | Windows-Ordner-Zip `c5b55dc3ce3eeee1fd57f93dd4e45a2e6ca258c4ef0e6e8ef8718b1bbc290714` · Windows-Zip `9f6b9d94f2c597ba3e792c83bc3a417634ebfee331e002faa10ce83512478791` · Exe `89a2069b7853e09aa0e04c640c983baead7ddfbbe1ec6b0b2c6c8487c4debdfc` · Mac-Zip `b36fa64de459fc102f07518b79465f4efe27a1e30b2cbd3c3c2576ceb77048aa` · Quellcode-Zip `2ae562b7225a6180a9bbc3abd90c758c8def1d743fce3c6be3a0d9c52aed4a18` |
| 10 | 12.11.2026 | 2.1.1 | Konten erscheinen nach dem Start ohne F5, Event Log aufgeräumt, klare Meldung bei DRM-geschützten Tracks, Spotify „Original“ als .ogg | Windows-Ordner-Zip `c8a85cdf91fb920df86f4f5ea20d980ec33545615f36b0a4a8b037dcb220c203` · Windows-Zip `569ed6a7a489adec702fc6b1e2d662dd041ced9e32ed7167406cbfe0df1e84f6` · Exe `b34207e867629ec5fb9e8059edf45401bff05c6c4a72167f09ea7c58009248f0` · Mac-Zip `5966ed2b2a8064b9dd6f331d4d24f79bae95a2fcb3963f8688c3d41ff7652035` · Quellcode-Zip `4b51abe1678eb20e4574e5ecfcbf5b602e75b3aedce9999b54761819252e483b` |
| 9 | 12.11.2026 | 2.1.0 | Vorschau, Formatauswahl + DJ-Profile, History/Logs unbegrenzt, Beenden-Knopf, Ein-Durchlauf-Umwandlung | Windows-Ordner-Zip `49a53259972ccd2906fb2e86ca1026df62f527cf5a36a2b614c41a37c468e1c9` · Windows-Zip `f0509e5e7143834c5ad49b177ba03a6c61bf287debf0268dc9dae7deb92ecd22` · Exe `35d17e9436a9c45c112bc1bd86ca9fd187b1bd51d09290ef11f25c1391ceeb5a` · Mac-Zip `e3c10f80fe0853e9f57016dee1f50121e936e0d406d6d4c86c25dca5e83d835c` |
| 8b | 07.11.2026 | 2.0.4 | Build 8 als Zip verpackt | Windows-Zip `feb7db67f2e3f0f5dff1da3de0269ac3b88b465ff40350e0812b049c8b7908eb` |
| 8 | 05.11.2026 | 2.0.4 | Versionsnummer 2.0.4 | Exe `b852c5b65f5cd67ca544750bb09b1b405a3b10b4a2a2b64b9865d442eb40e2ef` · Mac-Zip `b8769d4086ac0ef25dacc2fff2e03bc127019ef0aa4bdea9120ce9df59fbde7c` |
| 7 | 05.11.2026 | 2.0.3.5 | Versionsnummer 2.0.3.5 (danach verworfen) | Exe `5474f4fde72974ec240e70b6cda941d3a2f27f5d7b7309eeecd76bb3e3ee44bd` · Mac-Zip `5518375d207752d17b3b593fc5be48c1337a142f50437292788a00abd9a86cbb` |
| 6 | 05.11.2026 | 2.0.3 | Queue bleibt erhalten, Pause/Stopp/Resume, Sortierung, Ordner öffnen | Exe `28054a1b68c942d650c9248762f21526a0ab13e0118cda79b92853855e941457` · Mac-Zip `cfacf6030b945c29fee6ce7a86adfbab298a1fec4038b3ba953b23631b377cd0` |
| 5 | 03.11.2026 | 2.0.3 | SoundCloud-Login und MP3-Automatik | Exe `38a187ffecac13c71c51641c426773ac3418d260a08f5736025b810a7d0132a8` · Mac-Zip `c36654706a838b81eec86f86638900a16b87918ce11448cf7eb9e21ed0978740` |
| 4 | 03.11.2026 | 2.0.3 | Playlist-Fix, erste Mac-Version | Exe `9518758d80c8e35d828ffdef1c2fbc20d4d2cdf93faaa0f342478a6beb546625` · Mac-Zip `1c784cda2b494c8d8ec7240285b47db3225c067198ebb0b5e167890aae059a35` |
| 3 | 03.11.2026 | 2.0.3 | Suchliste, Queue, Geschwindigkeit, Konten | Exe `efeeafb09e739582242cd42906b94abe7430103ff075855d3e250b16dd16a40c` |
| 2 | 03.11.2026 | 2.0.3 | Such-Dashboard | Exe `cc9e84d61d89e9024c7b97e7e59055cf3d6bfa141fd95fe098b314517baee80a` |
| 1 | 03.11.2026 | 2.0.3 (zeigte „v2.0.2 Beta 4“) | Erste Windows-Exe aus dem Quellcode | Exe `81d346164516dc562fe50afbad55f4127942ccad517f20a60578c5e664886765` |

---

## 2.5.2 – 22.12.2026

Korrektur, daher 2.5.2. Betrifft nur Windows; die Mac-Versionen haben nur die neue Versionsnummer.

### Behoben (Windows)
- **Spotify-Downloads schlugen unter Windows fehl** (gemeldet am 22.12.: Konto hinzufügen und Suche funktionieren, Download „Failed“). Am Mac lief alles.
  - Ursache: mein Fehler beim Neuaufbau der Build-Umgebung für 2.5.0. OnTheSpot braucht die Spotify-Bibliothek `librespot` in der angepassten Fassung des OnTheSpot-Projekts (ots-downloader/librespot-python). Beim Neuaufbau wurde stattdessen das gleichnamige, ältere Paket aus dem allgemeinen Python-Paketverzeichnis installiert; beide tragen die Versionsnummer 0.0.10.
  - Dem älteren Paket fehlen unter anderem Korrekturen für das vollständige Lesen der verschlüsselten Spotify-Verbindung und für gespeicherte Zugangsdaten. Betroffen waren die Windows-Versionen 2.5.0 und 2.5.1. Die Mac-Versionen nutzen weiter die Bibliotheken von 2.4.0 und waren nicht betroffen.
  - Jetzt ist wieder die angepasste Fassung enthalten, Datei für Datei identisch mit 2.4.0. Die genaue Fassung ist im Quellcode festgeschrieben, und das Build-Skript bricht ab, wenn eine andere installiert ist.
- **Zertifikatsliste:** Beim Prüfen ist mir aufgefallen, dass die Liste der vertrauenswürdigen Zertifikate (certifi) in der Build-Umgebung verändert worden war. Vier Einträge waren anders als im offiziellen Paket. Eine ausgelieferte Version war davon nicht betroffen; der Fehler hätte erst 2.5.2 erreicht. Die Liste ist wieder die offizielle, und das Build-Skript prüft sie künftig.

### Noch offen
- Spotify-Downloads unter Windows mit 2.5.2 und echtem Konto prüfen.
- Windows: „OnTheSpot“ erscheint bei einem Nutzer nicht in der Geräteliste der Spotify-App (Ursache am PC vermutet).
- Unter Windows erscheint „OnTheSpot“ bei einem Nutzer nicht in der Geräteliste der Spotify-App, beim Hinzufügen eines Kontos, bei einem anderen schon. Der Code dafür ist unverändert aus dem Original und am Mac und beim zweiten Windows-PC funktioniert er. Das spricht für eine Ursache am betroffenen PC (Firewall, Netzwerkprofil, Spotify-App auf demselben PC).

### Getestet
- Alle Programmbibliotheken der Windows-Ordner-Version mit 2.4.0 verglichen: Spotify-Bibliothek identisch, Zertifikatsliste identisch mit dem offiziellen Paket.
- Windows-Emulation: Update von 2.5.1 auf 2.5.2 über „Update from file“.
- Keine neuen Testfehler.
- Spotify-Downloads lassen sich hier nicht testen (kein Konto); bitte mit echtem Konto prüfen.

---

## 2.5.1 – 04.12.2026

Korrektur, daher 2.5.1.

### Behoben
- **Altes Logo nach dem Update:** Das App-Fenster und der Browser-Tab zeigten nach dem Update auf 2.5.0 weiter das grüne Logo – oben links in der Oberfläche, im Fenster und in der Taskleiste bzw. im Dock.
  - Ursache: Logo-Dateien, Symbole und das Manifest wurden ohne Angabe zur Zwischenspeicherung ausgeliefert. Das App-Fenster hat sie deshalb aus 2.4.0 weiterverwendet, weil sie unter demselben Namen liegen. Nachgestellt mit einem echten Browser: Nach dem Wechsel von 2.4.0 auf 2.5.0 kam das Logo aus dem Zwischenspeicher (die alte Datei).
  - Jetzt fragt das Fenster diese Dateien bei jedem Laden kurz beim Server nach, wie schon die Seite selbst. Die Verweise darauf tragen zusätzlich eine Kennung, damit schon zwischengespeicherte alte Logos sofort ersetzt werden. Danach geprüft: Das neue Logo wird geladen.
- **Programmsymbol in Finder und Dock (Mac):** Die App enthält seit 2.5.0 das neue Symbol, macOS zeigt aber manchmal weiter das gespeicherte alte. Die Mac-Anleitung erklärt jetzt unter „Altes Programmsymbol nach einem Update“, wie man es mit drei Terminal-Befehlen auffrischt. Unter Windows ist das Symbol in der Exe ebenfalls neu (geprüft); auch Windows kann ein altes Symbol kurz zwischenspeichern.

### Getestet
- Windows-Emulation: Update von 2.5.0 auf 2.5.1 über „Update from file“, Ordner-Version und Einzeldatei (die Einzeldatei heißt danach `OnTheSpot-B0NK3RS-Build-2.5.1.exe`).
- Mac-Zips als normaler Benutzer entpackt: Zugriffsrechte stimmen, alle Programmmodule werden gefunden, Version 2.5.1.
- Keine neuen Testfehler.
- **Online-Update mit dem echten GitHub-Release** (Windows-Emulation): 2.5.0 findet 2.5.1, lädt die passende Zip, prüft sie und startet als 2.5.1 neu – Ordner-Version und Einzeldatei, jeweils in etwa 20 Sekunden. Alle Dateien des Releases sind mit den gelieferten identisch.

---

## 2.5.0 – Mac-Nachlieferung – 04.12.2026

Nur die Mac-Versionen wurden neu gepackt; die Versionsnummer bleibt auf Wunsch 2.5.0. Die Windows-Zips sind unverändert.

### Behoben
- **Mac: OnTheSpot startete nicht.** Im Terminal stand „ModuleNotFoundError: No module named 'onthespot.main'“.
  - Ursache: Beim Neuaufbau der Build-Umgebung hatten die Ordner mit dem Programmcode (`onthespot`, `onthespot/api`, `onthespot/resources` …) nur Lese- und Schreibrechte für den Besitzer, aber nicht das Recht, sie zu öffnen. In der Build-Umgebung fiel das nicht auf, weil dort als Administrator gearbeitet wird. macOS konnte die Programmdateien darin deshalb nicht laden.
  - Unter Windows spielen diese Rechte keine Rolle; die Windows-Versionen waren nicht betroffen.
  - Die Rechte sind jetzt wie bei 2.4.0. Das Zip-Skript prüft künftig vor dem Packen, dass jeder Ordner geöffnet und jede Datei gelesen werden kann, und bricht sonst ab.
- Die Quellcode-Zip hatte dieselben falschen Ordnerrechte und ist neu gepackt. Inhaltlich ist sie bis auf die neue Prüfung im Zip-Skript gleich.

### Wichtig
- Im GitHub-Release v2.5.0 müssen die beiden Mac-Zips, die Quellcode-Zip und `latest.json` ersetzt werden; `latest.json` enthält die neuen Prüfsummen der Mac-Zips. Die Windows-Zips bleiben.

### Getestet
- Den Fehler mit der fehlerhaften Zip als normaler Benutzer nachgestellt (gleiche Meldung), mit der neuen Zip behoben: alle Programmmodule werden gefunden.
- Alle Zugriffsrechte in beiden Mac-Zips mit den funktionierenden 2.4.0-Zips verglichen: keine Unterschiede.
- Auf einem echten Mac noch nicht getestet.

---

## 2.5.0 – 04.12.2026 · OnTheSpot-B0NK3RS-Build

Erste Version unter dem Namen **OnTheSpot-B0NK3RS-Build**, einem Fork von `ots-downloader/onthespot` (GitHub: `B0NK3RSx86/OnTheSpot-B0NK3RS-Build`). Neue Funktionen, daher Versionssprung auf 2.5.0.

### Neu: Online-Update aus dem eigenen GitHub-Repository
- Unter *Diagnostics* gibt es in der Update-Karte jetzt den Bereich **„OnTheSpot-B0NK3RS-Build“**. Er steht vor „Update from file“. Mit „Check for updates“ prüft OnTheSpot, ob im neuesten Release von `B0NK3RSx86/OnTheSpot-B0NK3RS-Build` eine neuere Version liegt. Die Versionsangaben stehen dort in der Datei `latest.json`.
- Ist eine neuere Version da, steht dort „New version available“ mit Versionsnummer, Datum und Hinweistext. Daneben gibt es die Knöpfe „Download & install“ und „Release page“.
- „Download & install“ lädt die passende Zip für dieses System. OnTheSpot erkennt sie selbst: Windows-Ordner-Version, Windows-Einzeldatei, Mac Intel oder Mac Apple Silicon.
  - Während des Downloads zeigt ein Fortschrittsbalken MB, Prozent und Geschwindigkeit. Der Download lässt sich abbrechen.
  - Danach prüft OnTheSpot Größe und SHA-256.
  - Anschließend läuft der bekannte Ablauf von „Update from file“: Vorbereitung, Statusfenster unter Windows, Neustart. Die bisherige Version bleibt als Sicherung, „Restore previous version“ funktioniert wie gewohnt.
  - Laufen Downloads, kann man „nach den laufenden Downloads“ wählen.
- Sicherheit: Es gibt nur HTTPS-Verbindungen zu github.com und den Download-Servern von GitHub. Installiert wird nur, wenn Größe und SHA-256 zur Versionsdatei passen. Dateinamen werden geprüft.
- Beim Start prüft OnTheSpot höchstens alle 6 Stunden, ob eine neue Version da ist, und meldet sie dann. Das lässt sich abschalten unter *Settings → Check for B0NK3RS Build Updates on Start*. Die Repository-Adresse ist änderbar unter *Settings → B0NK3RS Build Update Repository*.
- Den eigenen Update-Kanal kennen erst Versionen ab 2.5.0. 2.5.0 selbst wird deshalb einmal per „Update from file“ (oder von Hand) installiert.

### Neu: Anzeige der Original-Version
- Die Prüfung der Original-Releases (`ots-downloader/onthespot`) zeigt jetzt immer „Latest original release“ mit Versionsnummer, Datum und gegebenenfalls „Pre-release“, auch wenn diese Version nicht neuer ist.
- Angezeigt wird die höchste Version einschließlich Vorabversionen. Bisher lieferte GitHub nur die neueste Nicht-Vorabversion.
- Der Knopf „Download“ öffnet die Release-Seite im normalen Browser. Geöffnet werden nur GitHub-Release-Seiten.
- Ist GitHub nicht erreichbar, erscheint eine verständliche Meldung statt nichts.

### Neues Erscheinungsbild
- **Neues Logo** (Entwurf A): ein sechseckiger Kern mit kantigen, achteckigen Ringen und einem Farbverlauf in Blautönen. Es erscheint im Programmsymbol (Windows-Exe und Mac-App), im Fenster, in der Taskleiste bzw. im Dock, im Browser-Tab und oben links in der Oberfläche.
- **Blau statt Grün:** Knöpfe, Schalter, Häkchen, Fortschrittsbalken, Fokusrahmen, aktive Menüpunkte, Abzeichen und Überschriften sind jetzt blau. Die Farben sind zentral festgelegt.
  - Die Zahl der Konten in der Kopfzeile ist jetzt ein blaues Abzeichen.
  - Die Titelleiste des App-Fensters ist dunkelblau, soweit der Browser das unterstützt.
  - Auch die Karten unter Diagnostics haben die blauen Akzente.
- **Statusmeldungen bleiben grün bzw. rot:** zum Beispiel Connected, Authenticated, Ready, Running und Erfolgsmeldungen (grün), sowie Disconnected, Failed und Error (rot).
- Oben neben der Versionsnummer steht **„B0NK3RS Build“** in gleicher Schriftgröße.

### Korrigiert
- **Tidal: Das neue Konto erscheint nach der Anmeldung ohne Neuladen.** Nach „Start sign-in“ wartet OnTheSpot darauf, dass die Anmeldung auf der Tidal-Seite bestätigt wird. Danach meldet es das Konto an. Zwei Dinge haben das gestört:
  - OnTheSpot gab nach 90 Sekunden auf, obwohl der Tidal-Code meist 5 Minuten gilt. Wer länger für die Anmeldung brauchte, bekam kein Konto. Jetzt wartet OnTheSpot, solange Tidal den Code annimmt.
  - Nach der Bestätigung meldete sich das Konto zwar an, die Oberfläche lud die Kontenliste aber nicht neu (Hinweis „Refresh the page“). Jetzt aktualisiert sich die Liste selbst. Die Meldung lautet „Tidal Login Complete – The account is signing in.“
  - Beides stammt aus dem Original-Quellcode.
- Update-Erkennung: Die Versionsnummer wird auch aus den neuen Dateinamen `OnTheSpot-B0NK3RS-Build-x.y.z…` gelesen. Die alten Namen funktionieren weiter. Eine Einzeldatei bekommt beim Update den neuen Namen `OnTheSpot-B0NK3RS-Build-x.y.z.exe`.

### Lizenzen
- Jedes Paket enthält jetzt `LICENSE.txt` (GPL-2.0), `DISCLAIMER.md` und `THIRD-PARTY-NOTICES.txt`. Die Notices enthalten FFmpeg mit Lizenz und Quellcode-Link, Python und alle mitgelieferten Bibliotheken: 80 unter Windows, 70 am Mac.
- Alle geänderten und neuen Quelldateien tragen den Hinweis „Modified for/Part of OnTheSpot-B0NK3RS-Build by B0NK3RS (2026)“. Die Urheberhinweise des Originals bleiben unverändert.
- Die Quellcode-Zip ist jetzt vollständig. Sie enthält:
  - den Windows-Launcher;
  - Mac-Startskripte, Launcher und Info.plist;
  - Build-Skripte (PyInstaller unter Wine, Zips, Notices, `latest.json`);
  - Logo-Quelle und README.

### Build-Umgebung
- Die Build-Umgebung wurde neu aufgebaut: Wine 9, Windows-Python 3.12 mit denselben Paketversionen wie 2.4.0, PyInstaller 6.22.
- Ein Probe-Build von 2.4.0 war bis auf Zeitstempel identisch mit dem ausgelieferten 2.4.0.
- Der Windows-Launcher wurde aus dem 2.4.0-Programm zurückgewonnen; sein Bytecode ist identisch.

### Getestet
- 10 neue automatische Tests: eigener Update-Kanal (Versionsdatei, Variante, fremde Hosts, fehlendes Release, Download mit Prüfung, falsche Prüfsumme), höchste Original-Version inkl. Vorabversionen, nur GitHub-Release-Seiten öffnen, Tidal-Wartezeit. Es gibt keine neuen Testfehler.
- Im Browser mit nachgestelltem GitHub ein Durchklick bis zur Übergabe an die Installation: verfügbar → Download mit Fortschritt → „Updating v2.5.0 → v2.5.9“.
- Tidal mit nachgestellter, verzögerter Anmeldung: Die neue Oberfläche lädt die Kontenliste nach der Bestätigung selbst neu, die von 2.4.0 nicht.
- Windows-Emulation mit dem fertigen Programm:
  - Der eigene Kanal wird beim Start abgefragt; noch kein Release vorhanden, korrekte Meldung.
  - Die Variante wird richtig erkannt.
  - Fremde Adressen werden beim Öffnen abgelehnt.
  - Update aus Zip 2.5.0 → Testversion 2.5.9 funktioniert für die Ordner-Version und die Einzeldatei. Die Einzeldatei heißt danach `OnTheSpot-B0NK3RS-Build-2.5.9.exe`.
- Die Abfrage der Original-Releases ließ sich in der Build-Umgebung nicht live testen (GitHub-API dort gesperrt). Die Auswahl der höchsten Version ist mit Tests abgedeckt.
- Mac-Bundles: Prüfungen der Programmdateien bestanden (alle 264 arm64-Dateien signiert). Die falschen Ordnerrechte hat diese Prüfung nicht erkannt (siehe Mac-Nachlieferung).
- Auf echter Hardware noch nicht getestet.

---

## 2.4.0 – 01.12.2026

### Neu: Backup & Restore (Diagnostics)
- Neue Karte „Backup & Restore“ unter Diagnostics mit „Export settings“, „Export backup“, „Import settings“ und „Import backup“. Einstellungen umfassen alle Einstellungen und Download-Profile, eine Sicherung zusätzlich die Download-Statistik (und als Information die Warteschlange). Der Export lädt eine Datei herunter; nach dem Import zeigt die Karte, was übernommen wurde.
- **Windows ↔ macOS:** Die Dateien sind plattformunabhängig. Ordner- und Dateipfade (Download-Ordner, Profil-Ordner, Export-Ordner, Ordner für Playlist-Sicherungen, YouTube-Cookie-Datei) und der Browser für YouTube-Cookies werden beim Import geprüft; passt ein Wert nicht zum Rechner, bleibt der bisherige und die Meldung nennt ihn.
- **Anmeldedaten optional:** Mit dem Häkchen „Include login data (password protected)“ kommen Konten, Client Secrets und eine hochgeladene YouTube-Cookie-Datei mit – verschlüsselt mit AES-256-GCM, Schlüssel aus dem Passwort per scrypt; das Passwort (mindestens 10 Zeichen) wird nirgends gespeichert. Ohne Häkchen enthält die Datei keine Anmeldedaten, Client Secrets erscheinen dann als „<redacted>“. Beim Import wird das Passwort nur abgefragt, wenn die Datei Anmeldedaten enthält; bei falschem Passwort lassen sich die Einstellungen trotzdem ohne Anmeldedaten übernehmen. Konten werden ergänzt bzw. aktualisiert, nie gelöscht; danach melden sie sich neu an.
- Nie übernommen werden: die Versionsnummer, interne Werte und Einstellungen mit falschem Typ oder unbekanntem Namen.
- Grenze: Ob jeder Dienst übertragene Anmeldedaten auf einem anderen Rechner ohne neue Anmeldung akzeptiert, lässt sich nur mit echten Konten prüfen.

### Korrigiert
- **Crunchyroll:** Nach dem Hinzufügen eines Kontos startet die Anmeldung sofort (bisher erst beim nächsten Start oder über „Reconnect“). Eine fehlschlagende Crunchyroll-Anmeldung beeinträchtigt die übrigen Konten nicht.
- „Sicherung exportieren“ brach ab, sobald Einträge in der Warteschlange standen (Korrektur vom 01.12. war unvollständig).
- Diagnostics: Die Karte „Download Queue“ zeigte „undefined Items“, jetzt die Anzahl bzw. „No Items“; „OTS Core vv2.3.2“ zeigte ein doppeltes „v“.
- Settings: „Test connection“ (Backend-Adresse) prüfte die zuvor gespeicherte statt der eingegebenen Adresse.

### Aufgeräumt (ohne sichtbare Änderung)
- Etwa 30 unbenutzte Variablen, Parameter und leere Funktionen in der Oberfläche entfernt (App, Media Accounts, Diagnostics, Download Queue, Parsing & Pending, API-Anbindung); die Typprüfung meldet keine unbenutzten Teile mehr.
- Diagnostics: Der Ersatzweg der Worker-Liste nutzt die Felder, die der Server tatsächlich liefert. Settings: fehlende Typangaben ergänzt.
- Bilder aller Seiten vor und nach der Änderung verglichen: Settings, Download Queue, Media Accounts, Parsing & Pending und Search sind unverändert (abgesehen von Versionsnummer und Zählern).

### Getestet
- 13 neue automatische Tests (Export mit/ohne Passwort, falsches/fehlendes Passwort, Pfade eines anderen Systems, falsche Typen, fremde Dateien, Warteschlange, alte Endpunkte, Crunchyroll); keine neuen Testfehler.
- Im Browser: alle Knöpfe der neuen Karte durchgeklickt (Export, Passwortprüfung, Import mit gemeldeten Pfaden, falsches und richtiges Passwort, fremde Datei).
- Windows-Emulation mit dem fertigen Programm: Export mit Anmeldedaten und Import (macOS-Pfad korrekt übersprungen), Update aus Zip 2.4.0 → Testversion in etwa 9 Sekunden.
- Mac-Bundles: Prüfungen der Programmdateien bestanden.
- Auf echter Hardware noch nicht getestet.

---

## 2.3.2 – Sicherheitsprüfung – 01.12.2026

Gesamter Code geprüft (Server, Update-Ablauf, Startprogramme, Mac-Skripte, Oberfläche). Gefundenes ist korrigiert, sonst bleibt alles unverändert; die Versionsnummer bleibt 2.3.2. Neu gebaut für Windows und beide Macs.

### Sicherheit
- **Fremde Webseiten können OnTheSpot nicht mehr steuern.** Bisher konnte jede im Browser geöffnete Webseite unbemerkt Befehle an OnTheSpot (127.0.0.1:6767) schicken, z. B. OnTheSpot beenden, alle Einstellungen zurücksetzen, die Warteschlange leeren oder eine Update-Datei hochladen, die dann unter „Update from file“ zur Installation bereitlag. Über einen Umweg („DNS-Rebinding“) hätte eine Webseite sogar die Einstellungen auslesen und alles steuern können, bis hin zum Einspielen eines fremden Programms. Jetzt lehnt OnTheSpot Anfragen ab, die der Browser als von einer anderen Webseite stammend kennzeichnet oder die einen fremden Rechnernamen tragen. Erlaubt bleibt: die eigene Oberfläche und das App-Fenster, ein Link auf die Startseite, Werkzeuge auf dem eigenen Rechner. Ein Betrieb über das Netzwerk (z. B. Docker) funktioniert weiter; zusätzliche Rechnernamen lassen sich mit `ONTHESPOT_ALLOWED_HOSTS` freigeben. Abgelehnte Anfragen stehen im Event Log („Refused …“).
- Mac-Update-Skript: Der Name der App wird jetzt sauber in Anführungszeichen übergeben (Namen mit Sonderzeichen wie `$` hätten das Skript gestört).

### Fehler behoben
- „Einstellungen exportieren“ und „Sicherung exportieren“ (`/config/export`, `/backup/export`) brachen mit einem Serverfehler ab. Sie liefern jetzt die Einstellungen, ohne Anmeldedaten; das Spotify Client Secret ist darin unkenntlich gemacht („<redacted>“).

### Aufgeräumt (ohne Auswirkung auf die Bedienung)
- Die Datei `library_api.py` aus dem Original-Quellcode entfernt: Sie wurde nirgends benutzt und hätte sich nicht einmal laden lassen.
- Unbenutzte Importe in `main.py`, `otsconfig.py`, `parsingworker.py`, `services_middleware.py`, `downloader.py` entfernt; in `main.py` überdeckte ein unbenutzter Import den Namen eines Endpunkts.
- Eine unbenutzte Hilfsvariable im Update-Code entfernt.

### Geprüft, ohne Änderungsbedarf
- Zip-Dateien beim Update: unsichere Pfade werden abgelehnt, Versionsnummern nur aus Ziffern übernommen (keine Einschleusung in die Update-Skripte möglich).
- Anmeldedaten: verschlüsselt, Dateien nur für den eigenen Benutzer lesbar; Einstellungen werden ebenfalls nur für den eigenen Benutzer gespeichert.
- Datenbankabfragen der History mit Platzhaltern (keine SQL-Einschleusung); keine Shell-Aufrufe mit Benutzereingaben; keine unsicheren HTML-Einfügungen in der Oberfläche.
- Mac-Startskripte und Mac-Update-Skript: shellcheck ohne Warnungen.

### Bewusst unverändert
- In der Oberfläche (aus dem Original) gibt es noch etwa 30 unbenutzte Variablen und Parameter für abgeschaltete Funktionen. Sie haben keine Auswirkung und bleiben, damit an der Oberfläche nichts verändert wird.
- Die im Original abgeschalteten Funktionen (Spotify-Spiegelung, Spotify-Katalog, Import von Einstellungen/Sicherungen) bleiben abgeschaltet.

### Getestet
- 9 neue automatische Tests für den Schutz (eigene Seite erlaubt, fremde Webseite und fremder Rechnername abgelehnt, Netzwerkbetrieb funktioniert, Exporte ohne Geheimnisse); keine neuen Testfehler.
- Windows-Emulation mit echtem Browser: komplette Oberfläche inkl. Update aus Zip (etwa 5 Sekunden für das Tauschen) und „Restore previous version“; im Event Log nur die absichtlich gefälschten Anfragen abgelehnt.
- Mac-Bundles: Prüfungen der Programmdateien (Intel und Apple Silicon, alle 264 arm64-Dateien signiert) unverändert bestanden.

---

## 2.3.2 – Windows-Nachlieferung – 01.12.2026

Nur die Windows-Versionen wurden geändert; die Versionsnummer bleibt 2.3.2. Die Mac-Versionen sind unverändert.

### Geändert (Windows)
- **Update aus der Zip-Datei mit eigenem Statusfenster:** Beim Tauschen der Programmdateien öffnet sich ein kleines Fenster „OnTheSpot update“ und zeigt jeden Schritt: auf das Beenden warten, bisherige Version sichern, neue Version installieren, OnTheSpot starten. Es schließt sich von selbst, sobald OnTheSpot wieder läuft. Geht etwas schief, legt es die bisherige Version zurück, nennt den Grund und bleibt offen.
- **Schlanker und schneller:** Das Tauschen erledigt jetzt ein Windows-eigenes Skript (wie beim Mac ein Shell-Skript), statt einer unsichtbaren Kopie des Programms. Damit muss keine zweite Programmdatei mehr kopiert werden (bei der Einzeldatei rund 90 MB, die beim Start zusätzlich entpackt wurden; bei der Ordner-Version rund 30 MB). Kurz belegte Dateien (Windows Defender, OneDrive) werden bis zu 40 Sekunden lang erneut versucht; liegt OnTheSpot auf einem anderen Laufwerk als der Einstellungsordner, wird kopiert statt verschoben.
- Das Statusfenster startet unabhängig vom alten Konsolenfenster, damit es nicht mit ihm geschlossen wird. Lässt Windows es nicht zu, nimmt OnTheSpot automatisch den bisherigen Weg.
- In der Oberfläche weist der Schritt „Swapping the program files…“ unter Windows auf das Statusfenster hin. Windows-Hinweise.txt beschreibt das Fenster.

### Wichtig
- Ein Update läuft immer mit dem Verfahren der Version, die gerade läuft. Von 2.3.0, 2.3.1 oder der ersten 2.3.2 aus diese Nachlieferung daher **einmal von Hand** installieren (OnTheSpot beenden, Zip entpacken, Programmdateien ersetzen). Ab dann gilt das neue Verfahren.

### Getestet
- Windows-Emulation, beide Windows-Versionen: Update per Oberfläche (Ordner-Version etwa 10 Sekunden für das Tauschen, Einzeldatei etwa 15 Sekunden), „Restore previous version“, Fehlerfall mit Zurücklegen der alten Version, Pfade mit Umlauten, Leerzeichen, Klammern und „&“.
- Auf echtem Windows noch nicht getestet.

---

## 2.3.2 – 30.11.2026

### Behoben / geändert (auf Wunsch)
- **Grünes OnTheSpot-Logo wieder sichtbar.** Seit 2.3.0 öffnet sich OnTheSpot in einem eigenen Fenster. Die Seite hatte aber nie ein eigenes Symbol, deshalb zeigten Fenster und Taskleiste das Symbol des Browsers statt des grünen OnTheSpot-Logos. Jetzt:
  - Das Fenster (Titelleiste) und sein Eintrag in der Taskleiste bzw. im Dock zeigen das grüne Logo; im normalen Browser-Tab ebenso.
  - Oben links in der Oberfläche steht das grüne Logo neben „OnTheSpot“ (vorher ein schwarz-weißes Schallplatten-Symbol).
  - Das Symbol der OnTheSpot.exe bzw. OnTheSpot.app war unverändert grün und bleibt es.
- **Schnellere Anmeldung beim Start.** Alle gespeicherten Konten melden sich jetzt gleichzeitig an statt nacheinander – der Start dauert damit etwa so lange wie die langsamste Anmeldung, nicht wie alle zusammen. Das App-Fenster startet zudem ohne Erweiterungen und ohne Hintergrund-Downloads, damit es den Anmeldungen keine Rechenzeit wegnimmt.
  - Im Event Log steht jetzt pro Konto, wie lange die Anmeldung gedauert hat, und die Gesamtzeit („Logged in 5 of 6 account(s) in 2.4 s“).
  - Wie viel schneller es bei dir wird, hängt von der Zahl der Konten ab (bei mehreren Konten ist die Wartezeit nicht mehr die Summe, sondern die längste Einzelanmeldung). In der Testumgebung ohne Internet ließ sich die echte Anmeldezeit nicht messen; die Zeiten im Event Log zeigen es auf deinem Rechner.
  - Damit gleichzeitige Anmeldungen ihre Daten sicher speichern, schreiben Einstellungen und Zugangsdaten jetzt nacheinander und über eine Zwischendatei (die Datei kann nicht mehr halb geschrieben zurückbleiben).

### Getestet
- Windows-Ordner-Version 2.3.1 → 2.3.2 per „Update from file“ (Windows-Emulation): nach rund 20 Sekunden lief 2.3.2; Logo-Dateien werden ausgeliefert; die Konten melden sich gleichzeitig an (Event Log: „Logged in … account(s) in …“).

---

## 2.3.1 – 30.11.2026

### Neu
- **Mac: Start aus schreibgeschützter Kopie wird erkannt.** Ist die Download-Sperre noch aktiv oder liegt die App nicht in „Programme“, startet macOS sie aus einer zufälligen, schreibgeschützten Kopie („App Translocation“) – dann sind Updates unmöglich (so am 26.11.2026 passiert). OnTheSpot erkennt das jetzt selbst:
  - Gelber Hinweis oben auf jeder Seite mit den vier Schritten (beenden → nach „Programme“ ziehen → `xattr -cr /Applications/OnTheSpot.app` → neu starten) und einem Knopf „Copy command“. Ausblendbar bis zum nächsten Start.
  - Unter *Diagnostics → Update from file* erscheint statt des Knopfs derselbe Hinweis; dort steht auch, von wo OnTheSpot läuft („Runs from … (read-only copy)“). Wo möglich, nennt OnTheSpot den echten Ort der App (z. B. Downloads).
  - Eine Zeile im Terminal-Protokoll beim Start.
- **Update: Schreibrechte werden schon beim Auswählen der Zip geprüft**, nicht erst nach dem Klick auf „Install & restart“ – mit klarer Erklärung (schreibgeschützte Kopie, kein Administrator für „Programme“ → eigenen Ordner wie „Dokumente“ nehmen, oder Ordner ohne Schreibrecht unter Windows).

### Getestet
- Nachgestellter Start aus einer schreibgeschützten Kopie: Hinweis erscheint, Befehl wird kopiert, Ausblenden hält bis zum nächsten Start, Update-Bereich zeigt den Hinweis statt des Knopfs, die Zip wird mit Erklärung abgelehnt. Normaler Ort: kein Hinweis. Auf einem echten Mac steht der Test noch aus (auch die Anzeige des echten Orts der App).
- Windows-Ordner-Version 2.3.0 → 2.3.1 per „Update from file“ (Windows-Emulation): Fortschritt sichtbar, nach rund 20 Sekunden lief 2.3.1, 2.3.0 als Sicherung.

---

## 2.3.0 – 26.11.2026

Neue Funktionen, daher Versionssprung auf 2.3.0.

### Neu
- **Eigenes App-Fenster:** OnTheSpot öffnet sich in einem eigenen Fenster ohne Adressleiste und Tabs, statt als Tab im Browser.
  - Windows: Microsoft Edge im App-Modus (auf jedem Windows 10/11 vorhanden). Mac: Google Chrome, Microsoft Edge oder Brave, falls installiert; mit nur Safari wie bisher ein Tab.
  - Das Fenster läuft mit eigenem Browser-Profil im Einstellungsordner – dein normaler Browser (Tabs, Logins, Erweiterungen) bleibt unberührt.
  - Abschaltbar unter *Settings → General & Workers → Open in App Window*.
- **Beim Beenden schließt sich alles:** „Quit“ schließt das Konsolen- bzw. Terminal-Fenster **und** das OnTheSpot-Fenster. Ebenso beim Schließen des Konsolen-/Terminal-Fensters und bei Strg+C. Im normalen Browser-Tab versucht die Seite, sich selbst zu schließen; wo der Browser das nicht erlaubt, bleibt der Hinweis „OnTheSpot has been closed“.
  - Mac: Das Terminal-Fenster bleibt während des Betriebs sichtbar (Protokoll) und wird beim Beenden gezielt geschlossen – genau dieses Fenster, andere bleiben offen.
  - Nach einem Update bleibt das Fenster offen und lädt sich selbst in die neue Version.
  - Sicherheitsnetz: OnTheSpot schließt nur das Fenster, das es selbst geöffnet hat (erkannt an Prozess und Startzeit), nie deinen normalen Browser.
- **Hinweis auf Spotify Client ID & Secret:** Unter *Media Accounts* erscheint bei Spotify ein Hinweis, solange keine eigenen Zugangsdaten eingetragen sind – mit Erklärung (sonst „Rate limited (429)“ bei der Suche), Kurzanleitung für developer.spotify.com und einem Knopf, der direkt zu *Settings → Services & Auth* springt und das Feld „Spotify Override Client ID“ markiert. Sind sie eingetragen, steht dort nur „configured“. Auch die Settings-Anzeige „Custom API Secret Configured“ funktioniert jetzt (der Wert wurde bisher nie geliefert).
- **„Update from file“ überarbeitet:**
  - Sofortige Rückmeldung: Der Knopf zeigt nach dem Klick gleich „Preparing update…“.
  - Fortschritt in Schritten mit Zahlen: „Unpacking the update – 1.230 / 2.422 files“ (mit Balken) → Queue speichern und beenden → Dateien tauschen → Neustart → Seite lädt sich neu. Dauert das Entpacken auffällig lange, erklärt ein Hinweis, dass Windows Defender jede Datei prüft.
  - Die Vorbereitung läuft im Hintergrund; die Seite wartet nicht mehr minutenlang auf eine Antwort.
  - Fehler erscheinen als deutlicher roter Kasten („Update not started“) mit Ursache und nächstem Schritt; OnTheSpot läuft dann mit der bisherigen Version weiter.
  - Fehlende Schreibrechte im Programmordner werden sofort erkannt, nicht erst nach dem Entpacken.
  - Ist „Install & restart“ gesperrt (Version nicht neuer), steht direkt darunter, warum und was zu tun ist.
  - Bei laufenden Downloads: „… after the running downloads“ und „… now“ sind klar erklärt.
  - „Show update log“ zeigt das Update-Protokoll direkt in OnTheSpot. Das Protokoll enthält jetzt auch Dauer und Schritte.
  - Kommt OnTheSpot nach dem Neustart nicht innerhalb von 3 Minuten zurück, erscheint der manuelle Weg.
- **Ordner-Version: Update deutlich schneller vorbereitet.** Das Hilfsprogramm, das die Dateien tauscht, braucht nur noch ~30 MB statt einer Kopie des ganzen Programms (~200 MB, über 2.400 Dateien).

### Getestet (Windows-Emulation, per Klick in der Oberfläche)
- Ordner-Version 2.2.1 → 2.3.0 über „Update from file“: nach rund 30 Sekunden lief 2.3.0, die Seite hatte sich selbst neu geladen.
- Mit 2.3.0 (neuer Ablauf): Fortschritt sichtbar (2.423 Dateien in 5,5 s entpackt), Hilfsprogramm in 0,8 s statt 14 s bereit, gesamter Wechsel rund 20 Sekunden.
- Einzeldatei 2.2.1 → 2.3.0 und zurück mit „Restore previous version“.
- „Quit“ beendet OnTheSpot in rund einer Sekunde. Das Schließen des App-Fensters wurde mit einem Ersatzprozess geprüft (unter Windows und Linux/Mac-Verfahren); mit echtem Edge/Chrome und auf echten Macs steht der Test noch aus.

### Hintergrund zum gemeldeten Fall (21./22.11.2026)
- Gemeldet: Ordner-Version 2.2.0, Klick auf „Install & restart“, danach „passierte nichts“. Unter Windows-Emulation lief derselbe Ablauf durch (ca. 30 s). Wahrscheinlichste Ursache: Die Vorbereitung (2.422 Dateien entpacken, dann ~200 MB kopieren) dauert auf echtem Windows mit Defender deutlich länger, und die Oberfläche zeigte währenddessen nichts an. Beides ist behoben; die eigentliche Ursache bei dir lässt sich mit „Show update log“ künftig direkt sehen.

---

## 2.2.1 – 20.11.2026

### Neu
- **Version für Macs mit Apple-Chip** (M1, M2, M3, M4 …): `OnTheSpot-2.2.1-macOS-AppleSilicon.zip`, ab macOS 12.
  - Aufbau wie die Intel-Version (OnTheSpot.app mit eigenem Python 3.12, ffmpeg 7.1 und Startfenster im Terminal), alle Programmteile nativ für Apple-Chips (arm64), läuft also ohne Rosetta.
  - Alle 264 Programmdateien sind arm64 und tragen die Signatur, ohne die macOS auf Apple-Chips nichts startet. Wie bei Intel einmalig `xattr -cr /Applications/OnTheSpot.app` (steht in der Anleitung im Zip).
  - Gleiche Paketversionen wie die Intel-Version; nur `brotlicffi` ist neuer (1.2.0.2), weil es 1.1.0.0 nicht für Apple-Chips gibt.
- **Getestet:** Unter Windows-Emulation ein echtes Update 2.2.0 → 2.2.1 per „Update from file“ (Einzeldatei): nach rund 20 Sekunden lief 2.2.1, 2.2.0 lag als Sicherung bereit. Die Apple-Version ließ sich hier nicht starten (kein Mac verfügbar); geprüft sind Architektur, Signaturen, Bibliotheksverweise und Paket-Abhängigkeiten.
- **Update über Datei unterscheidet Intel- und Apple-Mac:** Die Zip wird am enthaltenen Python erkannt; die falsche Variante wird mit Hinweis auf die richtige Zip abgelehnt. Die Diagnose zeigt „macOS (Apple Silicon)“ oder „macOS (Intel)“.

### Geändert
- Version 2.2.1 auch für Windows und Mac Intel, damit alle Varianten denselben Stand haben. Unter Windows ändert sich nichts außer der Versionsnummer – damit lässt sich „Update from file“ von 2.2.0 aus gleich ausprobieren.

---

## 2.2.0 – 18.11.2026

Neue Funktion, daher Versionssprung auf 2.2.0.

### Neu
- **Update über eine lokale Datei:** *Diagnostics → Update from file…* und die Zip einer neuen Version wählen, so wie sie geliefert wird (nicht entpacken):
  - Windows Einzeldatei: `OnTheSpot-x.y.z-Windows.zip`, Windows Ordner-Version: `OnTheSpot-x.y.z-Windows-Ordner.zip`, Mac: `OnTheSpot-x.y.z-macOS-Intel.zip`.
  - Vor dem Einspielen prüft OnTheSpot die Datei: richtige Variante für dieses System, unbeschädigt, Versionsnummer („v2.2.0 → v2.2.1“) und SHA-256 zum Abgleich mit diesem Changelog. Eine ältere oder gleiche Version lässt sich nur nach ausdrücklicher Bestätigung einspielen.
  - Laufen Downloads, kann man wählen: jetzt (sie laufen nach dem Neustart weiter) oder nach den laufenden Downloads.
  - Ablauf: Queue speichern, OnTheSpot beenden, ein Hilfsprogramm tauscht die Programmdateien aus und startet die neue Version. Geht dabei etwas schief, werden die alten Dateien zurückgelegt und die alte Version wieder gestartet (Protokoll: `update.log` im Einstellungsordner unter `update`).
  - Die Seite im Browser lädt sich danach selbst neu; ein neuer Tab öffnet sich nur, wenn der alte geschlossen war. Nach dem Start meldet OnTheSpot in der History „Update installed“ oder „Update failed“.
  - Einstellungen, Konten, Queue und History bleiben unverändert.
- **Rückkehr zur vorherigen Version:** Die ersetzte Version wird als einzige Sicherung aufbewahrt (Einstellungsordner, `update\backup`; eine ältere Sicherung wird dabei ersetzt). *Restore previous version* spielt sie wieder ein, die aktuelle wird dann zur Sicherung. Über „Update from file“ lassen sich auch ältere Versionen einspielen, z. B. 2.1.2 aus dem Archiv (nach Bestätigung); diese öffnen danach selbst einen neuen Browser-Tab.
- Unter Windows kann eine Einzeldatei mit Versionsnummer im Namen (`OnTheSpot-2.2.0.exe`) beim Update den neuen Namen bekommen (`OnTheSpot-2.2.1.exe`); eine umbenannte Datei behält ihren Namen. Ein selbst neben die Exe gelegtes `ffmpeg.exe` bleibt erhalten.

### Geändert
- **Online-Prüfung nur noch als Hinweis:** Die Prüfung der Releases des Original-Projekts bleibt, zeigt aber nur noch „New original version available“ mit Link zur Release-Seite. Installieren lässt sich von dort nichts mehr, damit die Original-Version diese angepasste nie überschreibt.
- Startmeldungen („Update installed“, „Download queue restored“) erscheinen jetzt zuverlässig: Sie werden gesendet, sobald die Seite verbunden ist, statt beim Start ins Leere zu gehen.
- Die Seite wird immer frisch geladen (kein veraltetes zwischengespeichertes `index.html` mehr nach einem Versionswechsel, F5 ist nicht mehr nötig).

### Behoben
- **„Install“-Knopf ohne Funktion:** Der Knopf für Online-Updates rief eine Funktion auf, die im Code fehlte, und hätte die Seite mit einem Fehler abgebrochen. Er ist entfernt. *(Fehler aus dem Original-Quellcode)*
- **Explizit-Kennzeichnung „ðŸ…´“:** Die Einstellung „Explicit Advisory Label“ war wie die Formatnamen in 2.1.2 falsch kodiert gespeichert. Die Reparatur aus 2.1.2 hat nur nach typischen Mustern wie „Â“ und „Ã“ gesucht und Emojis übersehen. Jetzt wird jeder Text mit Sonderzeichen geprüft und nur geändert, wenn er sich sauber zurückwandeln lässt; aus „ðŸ…´“ wird wieder 🅴. Damit erscheint in der Suchliste wieder das „E“-Abzeichen.
- **Suchliste:** Explizite Titel werden über das Explizit-Merkmal des Dienstes erkannt, nicht mehr nur über das Zeichen 🅴 vor dem Titel. Die eingestellte Kennzeichnung wird vom Titel entfernt und als „E“-Abzeichen gezeigt, egal welche Kennzeichnung eingestellt ist.

---

## 2.1.2 – 13.11.2026

### Behoben
- **„Â“ in den Formatnamen** (z. B. „MP3 Â· 320 kbps“): Die Namen in der gespeicherten Einstellungsdatei (`otsconfig.json`) waren falsch kodiert – UTF-8 als Windows-1252 gelesen, aus „·“ wird „Â·“. Mit einer frischen Installation ließ sich das nicht nachstellen; die Ursache lag in der vorhandenen Einstellungsdatei. OnTheSpot repariert solche Texte jetzt beim Start automatisch und speichert sie korrigiert (auch Umlaute wie „Ã¼“ → „ü“, z. B. in Ordnerpfaden). Richtig geschriebener Text bleibt unverändert. Neu gespeicherte Werte werden ebenso geprüft.

### Geändert
- **MP3 als CBR gekennzeichnet:** „MP3 · 320 kbps CBR“ in der Formatauswahl, in den Settings und in den Queue-Details. Hinweis: „Constant bitrate (CBR) 320 kbps – the highest MP3 quality“. Dateien, die schon MP3 sind (z. B. SoundCloud), werden weiter ohne Neukodierung übernommen und behalten ihre Bitrate. Eigene MP3-Profile zeigen ebenfalls „CBR“; ein selbst vergebener Name bleibt erhalten.
- **„Format“ heißt jetzt „Target Format“.**
- **„Services“ heißt jetzt „Connected Services“**, der Zusatz „all connected“ ist entfernt (es werden ohnehin nur verbundene Dienste angezeigt).
- **Keine Formatauswahl mehr in der Download-Queue:** Das Format wird nur noch im Search-Fenster gewählt. Downloads starten weiter automatisch wie bisher.

---

## 2.1.1 – 12.11.2026

### Behoben
- **Konten nach dem Start:** Die Oberfläche lud die Konten nur einmal, meist bevor die gespeicherten Konten im Hintergrund angemeldet waren. Es erschienen keine oder nur einzelne Konten und die Warnung „No service connected yet“; erst F5 half. Jetzt meldet das Backend, ob die Anmeldung noch läuft (`/accounts/status`), die Oberfläche aktualisiert die Konten bis dahin automatisch und zeigt „Connecting your accounts…“ statt der Warnung. Auch nachträgliche Anmeldeversuche (bei anfangs fehlendem Netz) erscheinen ohne Neuladen.
- **Event Log ohne Uhrzeit:** Zeilen von Spotify (librespot), SoundCloud, Deezer usw. erschienen als `[] [INFO]` ohne Zeit und Herkunft, weil ihr Logger-Name einen Doppelpunkt oder Punkt enthält. Jetzt werden alle Zeilen vollständig erkannt.
- **Spotify-Benutzername im Log:** librespot schrieb „Authenticated as …“ mit dem vollen Namen. Jetzt nur noch die ersten vier Zeichen (`213i****`), wie bei OnTheSpots eigenen Meldungen.
- **Weniger Rauschen im Log:** librespots Meldungen über ignorierte Protokoll-Pakete („Skipping 02“, „Skipping unknown command …“) werden nicht mehr geschrieben.
- **DRM-geschützte SoundCloud-Tracks:** Manche Tracks bietet SoundCloud nur verschlüsselt an; sie können nicht heruntergeladen werden (OnTheSpot umgeht keinen Kopierschutz). Bisher endete das als „Failed“ mit „RuntimeError … see logs“ und langer Fehlermeldung samt Farbcodes. Jetzt:
  - In der Suchliste steht bei solchen Tracks „DRM-protected by SoundCloud – cannot be downloaded“, Download und Vorschau sind deaktiviert (gleiche Regel wie yt-dlp: nur verschlüsselte Streams vorhanden). Ebenso „Not available in your country“ bei gesperrten Tracks.
  - Landet so ein Track trotzdem in der Queue (z. B. über einen Link), steht er als „Unavailable“ mit dieser Begründung da und wird nicht wiederholt.
  - Andere Download-Fehler zeigen in der Queue jetzt den eigentlichen Grund statt „see logs“; Farbcodes von yt-dlp sind entfernt.
- **Spotify mit „Original (no conversion)“:** Spotify liefert Ogg Vorbis, OnTheSpot hat die Datei intern aber als „.mp3“ geführt. Bei „Original“ wollte ffmpeg dann Vorbis in eine MP3-Datei kopieren und brach ab („Exactly one MP3 audio stream is required“). Jetzt wird die Datei als `.ogg` gespeichert, mit Tags und Cover. Allgemein richtet sich die Endung bei „Original“ jetzt nach dem tatsächlichen Codec, damit das bei keinem Dienst mehr passieren kann. *(Fehler aus dem Original-Quellcode)*
- **Spotify-Qualität:** Spotify wird immer in der besten Stufe geladen, die das Konto darf (Premium 320 kbit/s, Free 160 kbit/s). Bisher wurden nur 160 kbit/s geholt, sobald ein Zielformat gewählt und „Prefer best source format“ ausgeschaltet war, und mit einem Free-Konto brach der Download ab. *(Fehler aus dem Original-Quellcode)*
- **Kanalerkennung:** Dateien, die ffmpeg als „2 channels“ statt „stereo“ meldet, wurden als Mehrkanal erkannt. Ohne Folgen für die Qualität, jetzt aber korrekt.

### Erklärt (kein Fehler)
- „Failed reading packet! [WinError 10054] … vom Remotehost geschlossen“: Spotify trennt ungenutzte Verbindungen von seiner Seite; librespot verbindet sich sofort neu („Re-authenticated“). Downloads sind davon nicht betroffen.

---

## 2.1.0 – 12.11.2026

### Neu
- **Vorschau in der Suchliste:** Abspielknopf auf dem Cover jeder Track-Zeile (30 Sekunden, immer nur eine gleichzeitig).
  - Deezer, Apple Music, Spotify (falls vorhanden): Hörprobe des Dienstes.
  - Spotify ohne Hörprobe, Tidal, Qobuz: dieselbe Aufnahme über ISRC bzw. Titel/Interpret bei Deezer.
  - SoundCloud, YouTube Music, Bandcamp: 30 Sekunden aus der Mitte des Tracks, von OnTheSpot als MP3 bereitgestellt.
- **Formatauswahl mit bester Qualität** im Such-Dashboard und in der Queue: Original (ohne Umwandlung), MP3 320, AAC 256 (.m4a), Opus 256, OGG Vorbis q10, FLAC, ALAC, WAV, AIFF.
  - **DJ · rekordbox / Stems:** AIFF 16 bit / 44,1 kHz mit ID3-Tags und Cover, Dither beim Reduzieren der Bittiefe.
  - **DJ · Hi-Res:** AIFF in Quellauflösung bis 24 bit / 96 kHz.
  - Hinweistext je Format; eigene Profile bleiben erhalten.
- **History ohne Begrenzung:** in einer Datenbank im Programmordner statt im Browser (vorher max. 100), Suche, Nachladen beim Scrollen, Datum + Uhrzeit; alte History wird beim ersten Start übernommen.
- **Event Logs ohne Begrenzung:** ganze Logdatei (vorher letzte 100 Zeilen), ältere Einträge nachladen, Filter/Suche über das ganze Log, Live-Anzeige, Tracebacks am richtigen Eintrag, „Download full log“.
- **Beenden-Knopf „Quit“:** bei laufenden Downloads Wahl „jetzt“ oder „nach den laufenden Downloads“; Queue wird gespeichert; danach Hinweis „OnTheSpot has been closed“; am Mac schließt sich das Terminal-Fenster mit.
- **Windows-Ordner-Version** zusätzlich zur Einzel-Exe: startet ohne Entpacken (unter Wine ca. 3 statt 7 Sekunden).

### Schneller
- Umwandeln, Tags und Cover in **einem** ffmpeg-Durchlauf statt drei: FLAC → FLAC ca. 5× schneller, DJ-AIFF ca. 2,6× schneller (6-Minuten-Track).

### Behoben
- Gleiches Format wurde trotzdem neu encodiert (Zahl mit Text verglichen) → jetzt verlustfreie Kopie.
- Jede Umwandlung erzwang 44,1 kHz → Hi-Res (24/96) bleibt erhalten.
- Opus bekam kein Cover.
- „Clear all logs“ rief einen nicht vorhandenen Endpunkt auf.

### Gestrichen
- Deezer-Login: Anmeldung per ARL ist vorhanden und funktioniert.

---

## 2.0.4 – 05.11.2026 / Zip am 07.11.2026
- Versionsnummer 2.0.4 (nach 2.0.3.5, das nicht regelkonform war).
- Windows-Exe zusätzlich als Zip (07.11.).

## 2.0.3.5 – 05.11.2026
- Versionsnummer 2.0.3.5.
- **Behoben:** Der Update-Check kannte nur dreistellige Versionen und hätte 2.0.3.5 für älter als 2.0.3 gehalten.

## Build 6 (2.0.3) – 05.11.2026

### Neu
- **Queue bleibt beim Beenden erhalten** und läuft nach dem Start weiter (wird alle paar Sekunden gespeichert, auch bei hartem Schließen). Schalter „Continue Download Queue on Start“.
- **Pause / Stopp / Resume** im Dashboard und in der Queue. Stopp legt laufende Tracks zurück an den Anfang.
- **Sortierbare Ergebnisliste:** Titel, Interpret, Typ, Dienst, Dauer – auf- und absteigend.
- **Ordner öffnen:** „Open folder“ und „Show in folder“ für fertige Tracks.

### Behoben
- Abbruch vor dem Laden der Metadaten ließ den Download-Worker abstürzen (danach keine Downloads mehr bis zum Neustart).
- „Cancel“ während des Downloads ergab „Failed“ statt „Cancelled“.
- Mit Retry-Worker blieben fehlgeschlagene Tracks für immer auf „Waiting“.

## Build 5 (2.0.3) – 03.11.2026 · SoundCloud
- **SoundCloud-Login repariert:** Token-Prüfung zu streng (nur Code 200), Token mit „OAuth “-Zusatz oder Anführungszeichen abgelehnt, Fehler wurden als „Public“ angezeigt.
- Angemeldetes Konto hat beim Download Vorrang vor dem öffentlichen Zugang (vorher immer 128k).
- Konten-Bildschirm zeigt den echten Status (Signed in / Login failed + Grund) statt fester Werte „Public · 128k“.
- **MP3-Automatik:** ohne Anmeldung MP3, sonst der beste verfügbare Stream (vorher Abbruch „Requested format is not available“).
- Anleitung zum Finden des SoundCloud-Tokens im Formular.

## Build 4 (2.0.3) – 03.11.2026 · Playlists + Mac
- **Playlists aus der Suche:** Ersatzweg über den öffentlichen Spotify-Player, wenn Spotify eigene Playlists sperrt; Fehler werden als Meldung angezeigt statt nur im Log.
- Parser-Thread kann durch einen fehlerhaften Eintrag nicht mehr dauerhaft ausfallen.
- **Erste Mac-Version** (Intel, macOS Sequoia) als `OnTheSpot.app` mit eigenem Python und ffmpeg.
- **Behoben:** Standard-Downloadordner war ein Docker-Pfad (`C:\root\Music\OnTheSpot` unter Windows, Absturz am Mac) → jetzt Musikordner des Benutzers.

## Build 3 (2.0.3) – 03.11.2026 · Liste, Queue, Tempo, Konten
- Suchergebnisse als Liste: Ergebnis, Cover, Art, Dienst-Symbol, Dauer (Min:Sek).
- Alle Tracks eines Albums/einer Playlist erscheinen sofort als „Waiting“ in der Queue.
- „Maximum Download Workers“ wirkt jetzt (vorher lief immer nur ein Download).
- Schneller ohne Qualitätsverlust: Deezer-Puffer (große FLAC-Dateien ca. 1 s schneller), weniger Fortschrittsmeldungen, größere Lese-Blöcke, ffmpeg nutzt alle Kerne.
- Konten verbinden sich nach dem Start automatisch neu, mit Wiederholungen bei fehlendem Netz.
- Versionsanzeige 2.0.3 (vorher „v2.0.2 Beta 4“).
- **Behoben:** Playlists mit mehr als 1.000 Tracks verloren still die ältesten Einträge.

## Build 2 (2.0.3) – 03.11.2026 · Such-Dashboard
- Such-Dashboard als Startseite: Suche nach Titel, Interpret, Album, Playlist; Filter nach Typ und Dienst.
- Eingefügter Link geht direkt in die Download-Queue.
- Suchfunktion im Backend freigeschaltet (war abgeschaltet).
- **Behoben:** Texte bei abweichendem Windows-Farbschema kaum lesbar; Ersatz-Downloader stürzte bei unbekannten Links ab und stellte bei Playlists den falschen Link in die Queue.

## Build 1 (2.0.3) – 03.11.2026 · Erste Windows-Exe
- Windows-Exe aus dem Quellcode gebaut (Einzeldatei, ffmpeg eingebaut). Startet den Server und öffnet den Browser auf `http://127.0.0.1:6767`.

---

## Noch offen
- Online-Update aus `B0NK3RSx86/OnTheSpot-B0NK3RS-Build` auf echtem Windows und Mac prüfen (sobald das erste Release online ist).
- Neues Logo in der Windows-Taskleiste (App-Fenster) und im Mac-Dock sowie die Farbe der Titelleiste mit echtem Edge/Chrome prüfen.
- Tidal-Anmeldung mit einem echten Konto prüfen.
- Sicherung mit Anmeldedaten von Windows auf den Mac (und umgekehrt) mit echten Konten prüfen.
- Crunchyroll-Anmeldung mit einem echten Konto prüfen.
- Update aus der Zip mit dem neuen Statusfenster auf einem echten Windows-Rechner prüfen.
- Geschwindigkeit auf einem echten Windows-Rechner messen.
- DJ-Profil in rekordbox 7 testen (Tags/Cover bei AIFF, Stem-Analyse, USB-Export).
- Vorschau mit echten Diensten testen (in der Build-Umgebung nicht erreichbar).
- Mac-Version auf einem echten Mac testen.
