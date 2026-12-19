---
id: lpic-1
title: "LPIC-1 (101-500 i 102-500)"
aliases: [lpic1, lpic, lpic 1]
type: course
source: linux-mentor
updated: 2026-12-19
---
# LPIC-1 (101-500 i 102-500)

Mapa pomocnicza do egzaminów **101-500** i **102-500** (objectives v5.0, źródło: https://www.lpi.org/our-certifications/exam-101-objectives/). Plan 39 lekcji mentora pokrywa tylko część wymagań LPIC-1 — luki są wypisane niżej. Nie zastępuje oficjalnych materiałów LPI. Możesz edytować tę mapę w Obsidianie — `mentor` nie nadpisuje istniejących plików.

## Mapowanie lekcji

| Lekcja | Dział | Temat | Lab |
|---|---|---|---|
| 1.1 | 103.1 | Praca w wierszu poleceń | — |
| 1.1 | 103.3 | Zarządzanie plikami | — |
| 1.2 | 103.3 | Zarządzanie plikami | — |
| 1.3 | 103.2 | Przetwarzanie strumieni tekstu | — |
| 1.3 | 103.7 | Wyrażenia regularne | — |
| 1.4 | 103.3 | Wyszukiwanie plików | — |
| 1.4 | 103.7 | Wyrażenia regularne | — |
| 1.4 | 104.7 | Pliki systemowe i FHS | — |
| 1.5 | 103.2 | Filtry tekstu | — |
| 1.5 | 103.4 | Strumienie, potoki i przekierowania | — |
| 1.6 | 103.3 | Archiwa i pliki | — |
| 1.6 | 104.6 | Dowiązania twarde i symboliczne | — |
| 2.1 | 103.5 | Tworzenie, monitorowanie i kończenie procesów | — |
| 2.2 | 103.5 | Procesy i sygnały | — |
| 2.3 | 103.5 | Monitorowanie procesów | — |
| 2.3 | 104.1 | Partycje i systemy plików (`df`, `du`) | — |
| 2.4 | 101.2 | Rozruch systemu | — |
| 2.4 | 101.3 | Poziomy uruchomienia i cele systemd | — |
| 2.5 | 108.2 | Logowanie systemowe | — |
| 2.6 | 107.2 | Automatyzacja zadań i cron | — |
| 3.1 | 107.1 | Konta użytkowników i grup | — |
| 3.2 | 104.5 | Uprawnienia i własność plików | — |
| 3.3 | 104.5 | Uprawnienia, `umask` i własność | — |
| 3.4 | 107.1 | Konta i grupy | — |
| 3.4 | 110.1 | Administracja bezpieczeństwem (`su`, `sudo`) | — |
| 3.5 | 104.5 | Uprawnienia katalogów | — |
| 4.1 | 102.4 | Pakiety Debiana | — |
| 4.1 | 102.5 | Pakiety RPM/YUM | — |
| 4.2 | 102.4 | Instalowanie i usuwanie pakietów Debiana | — |
| 4.2 | 102.5 | Pakiety RPM | — |
| 4.3 | 102.4 | Wyszukiwanie pakietów Debiana | — |
| 4.3 | 102.5 | Wyszukiwanie pakietów RPM | — |
| 4.4 | 102.4 | Aktualizacja Debiana | — |
| 4.4 | 102.5 | Aktualizacja RPM | — |
| 4.5 | 102.4 | Repozytoria i źródła Debiana | — |
| 4.5 | 102.5 | Repozytoria RPM | — |
| 5.1 | 109.1 | Protokoły internetowe | — |
| 5.1 | 109.2 | Konfiguracja sieci | — |
| 5.1 | 109.4 | DNS klienta | — |
| 5.2 | 109.3 | Diagnostyka sieci (`ss`, porty) | — |
| 5.3 | 110.3 | Szyfrowanie i OpenSSH (`ssh`, klucze) | — |
| 5.4 | 110.3 | `scp`, `sftp` i klucze SSH | — |
| 5.5 | 109.3 | Diagnostyka sieci | — |
| 5.5 | 109.4 | DNS | — |
| 5.6 | 110.2 | Bezpieczeństwo hosta i zapora | — |
| 6.1 | 105.1 | Środowisko powłoki | — |
| 6.1 | 105.2 | Proste skrypty | — |
| 6.2 | 105.1 | Zmienne i powłoka | — |
| 6.2 | 105.2 | Skrypty: argumenty | — |
| 6.3 | 105.2 | Skrypty: warunki | — |
| 6.4 | 105.2 | Skrypty: pętle | — |
| 6.5 | 105.2 | Skrypty: funkcje i błędy | — |
| 6.6 | 105.2 | Skrypty: projekt | — |

## Poza planem mentora

Plan 39 lekcji mentora nie przygotowuje do całego LPIC-1. Poza mapowaniem zostają co najmniej:

- **101.1** Sprzęt i ustawienia BIOS/UEFI.
- **101.2–101.3** Głębsza znajomość rozruchu, GRUB, jądra i celów systemd.
- **102.1–102.3** Projektowanie układu dysków, partycje, menedżer rozruchu i biblioteki współdzielone.
- **102.6** Linux jako gość wirtualizacji.
- **103.6** Priorytety procesów (`nice`, `renice`).
- **103.8** Edytory tekstu, zwłaszcza `vi`.
- **104.1–104.3** Partycje, systemy plików, `fsck`, montowanie i `/etc/fstab`.
- **104.7** Standardowa hierarchia systemu plików (FHS) i wyszukiwanie plików systemowych.
- **106.1–106.3** X11, pulpity graficzne i dostępność.
- **107.3** Lokalizacja i internacjonalizacja.
- **108.1** Czas systemowy i NTP.
- **108.3** Podstawy MTA.
- **108.4** Zarządzanie drukowaniem.
- **109.2** Trwała konfiguracja sieci.
- **110.1–110.3** Bezpieczeństwo administracji, hosta, szyfrowanie i GPG.

`pacman`, Flatpak oraz Git/GitHub nie są tematami LPIC-1 — lekcje **4.x** i **7.x** dotyczą ich tylko pomocniczo albo wcale.
