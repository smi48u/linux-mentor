# linux-mentor

`mentor` to korepetytor Linuksa w Twoim terminalu. Rozmawia po polsku, uczy krok po kroku na Twoim własnym komputerze i zapisuje postępy w Brainie (vault Obsidian), więc naukę możesz kontynuować na każdej maszynie z tym samym Brainem.

Są dwa tryby:

- **korepetycje** (`mentor`, `mentor dalej`) — powtórka, lekcja z planu (ok. 30 minut), komendy wpisywane przez Ciebie i zadania w `~/linux-cwiczenia`, na koniec zapis postępów i ściągi;
- **doradca** (`mentor "pytanie"`) — odpowiedź krok po kroku, wyjaśnienie, 1–2 zadania do utrwalenia oraz zapis ściągi i tematu do powtórki. Jeśli w pytaniu jest słowo `szybko`, dostajesz samą odpowiedź, bez zadań i bez zapisu.

Nauczyciel nie wykonuje komend za Ciebie: komendy uruchamiasz sam wpisując `!komenda`, a program przekazuje ich wynik nauczycielowi. Agent ma odebrane uprawnienia do powłoki, sieci i zapisu poza plikami nauki w Brainie.

## Wymagania

- Python 3.9 lub nowszy (tylko biblioteka standardowa, bez `pip`);
- [OpenCode](https://opencode.ai) w wersji 2.6 lub nowszej, dostępny w `PATH`, zalogowany na OpenCode Go (`opencode auth login`), z modelem `opencode-go/deepseek-v4.1-flash`;
- Brain w formacie Obsidian z plikiem `Start.md` (domyślnie `~/Documents/Brain`).

## Instalacja

```sh
git clone https://github.com/smi48u/linux-mentor.git
cd linux-mentor
./install.sh
```

Instalator:

1. sprawdza `python3` (3.9+) i `opencode` w `PATH`;
2. ustala katalog Braina: `--brain <ścieżka>`, potem zmienna `MENTOR_BRAIN`, potem `~/Documents/Brain`, a gdy żaden z nich nie zawiera `Start.md` — pyta o ścieżkę;
3. pyta, czy maszyna to `komputer`, czy `serwer` (można podać `--machine komputer|serwer`); na serwerze nauczyciel dostaje polecenie dawania wyłącznie nieszkodliwych zadań;
4. kopiuje program do `~/.local/lib/linux-mentor/`, tworzy launcher `~/.local/bin/mentor`, generuje agenta OpenCode `~/.config/opencode/agents/linux-mentor.md` (z planem lekcji i instrukcjami nauczyciela) oraz zapisuje konfigurację `~/.config/linux-mentor/config.json`.

Upewnij się, że `~/.local/bin` jest w `PATH`, i uruchom `mentor`.

Ponowna instalacja (`./install.sh`) aktualizuje program i agenta, zachowując `model`, nazwę agenta i folder ćwiczeń z istniejącej konfiguracji.

## Komendy

```sh
mentor                              # zacznij nową lekcję
mentor dalej                        # wróć do przerwanej rozmowy
mentor stan                         # tabela postępów, następna lekcja i aktywny kurs
mentor kurs                         # lista kursów z postępem i aktywnym
mentor kurs lpi                     # ustaw aktywny kurs (nazwa, alias albo numer)
mentor kurs zadne                   # wyłącz aktywny kurs (także brak, off, żadne)
mentor "jak sprawdzić rozmiar katalogu"   # tryb doradcy
```

`mentor kurs` pokazuje kursy z Brainu (przy pierwszym uruchomieniu kopiuje brakujące mapy z pakietu do `20 Projekty/Nauka Linuksa/Kursy/`, nigdy nie nadpisując istniejących plików) i ich postęp. `mentor kurs <nazwa|numer>` ustawia aktywny kurs, dopasowując po `id`, aliasie, tytule, numerze z listy albo unikalnym fragmencie nazwy; niejednoznaczna nazwa wypisuje kandydatów i nie zmienia wyboru. `mentor kurs zadne` (także `brak`, `off`, `żadne`) wyłącza aktywny kurs. Z aktywnym kursem `mentor stan` dopisuje jego postęp i mapowanie bieżącej lekcji.

W trakcie korepetycji:

- `!komenda` (np. `!ls -la`) — wykonaj komendę w `~/linux-cwiczenia`; program wypisuje wynik i wysyła go nauczycielowi razem z kodem wyjścia. Katalog roboczy jest pamiętany między komendami (`!cd podkatalog` działa). Wyjście jest obcinane do ostatnich 200 linii / 20 000 znaków, a komenda ma limit 60 sekund;
- `koniec` (albo Ctrl+D) — zakończ sesję; program prosi nauczyciela o zapis postępów, dziennika prac i ściągi, a potem sprawdza, czy plik stanu rzeczywiście się zmienił. Jeśli nie, wypisuje ostrzeżenie ze ścieżką pliku;
- puste linie są pomijane.

Zasady nauczyciela: najpierw jeden najlepszy sposób niezależny od dystrybucji, potem różnice dla Arch, Debiana i Ubuntu; krótkie odpowiedzi; ostrzeżenie, co robi komenda, zanim każę użyć `sudo` lub czegoś niszczącego; na serwerze tylko zadania bezpieczne dla usług.

## Kolory

Na prawdziwym terminalu `mentor` renderuje odpowiedź nauczyciela jak lekki Markdown i wyraźnie oddziela tury:

- odpowiedź nauczyciela poprzedza pusta linia, przygaszony separator szerokości terminala i pogrubiona cyjanowa etykieta `Mentor ›`; proza zostaje w domyślnym kolorze terminala;
- w treści: nagłówki `#`/`##` są pogrubione na magentowo (bez znaków `#`), `**pogrubienie**` jest pogrubione bez gwiazdek, `*kursywa*` pochylona, `` `komenda` `` żółta bez backticków, listy mają cyjanowe znaczniki `•`/numery i zwinięte puste linie między elementami, cytaty mają przygaszony pasek `│`, a linie poziome są przygaszone;
- bloki kodu `` ``` ``/`~~~` są ukryte jako płotki i mają przygaszony pasek `│` przy każdym wierszu; bloki bez języka są zielone, a bloki powłoki (`sh`, `bash`, `zsh`, `console`) kolorują komendy na cyjan, opcje na magenta, stringi na żółto i komentarze przygaszone;
- wynik komendy `!...` — przygaszony szary, z podpisem `↳ wynik: <komenda>`;
- ostrzeżenia (np. brak zapisu postępów) — pogrubione czerwone;
- znak zachęty `Ty ›` — pogrubiony zielony;
- tabela i następna lekcja w `mentor stan` — bez zmian, z pogrubioną cyjanową linią `Następna lekcja:` i linią `Kurs:`;
- `Ctrl+C` w dowolnym momencie kończy program komunikatem `Przerwano.` i kodem wyjścia 130, bez tracebacka (postępy nie są wtedy zapisywane automatycznie; wróć przez `mentor dalej`).

Kolory wyłącza zmienna `NO_COLOR=1` (np. `NO_COLOR=1 mentor`) albo uruchomienie poza terminalem (pipe, przekierowanie do pliku). `MENTOR_COLOR=1` wymusza kolory nawet przy `NO_COLOR`, a `MENTOR_COLOR=0` wyłącza je zawsze. Przy wyłączonych kolorach wyjście jest dosłownym tekstem: bez sekwencji ANSI, bez etykiety `Mentor ›`, bez separatora i bez zmian w Markdownie nauczyciela.

## Kursy i laby

W pakiecie są trzy pomocnicze mapy kursów:

- `lpi-linux-essentials.md` — **LPI Linux Essentials (010-200)**, objectives v2.0;
- `lpic-1.md` — **LPIC-1 (101-500 i 102-500)**, objectives v5.0;
- `laby-praktyczne.md` — laby **OverTheWire Bandit**, **SadServers** i moduł Linux z **TCM Security Practical Ethical Hacking (PEH)**.

Mapy trafiają do `20 Projekty/Nauka Linuksa/Kursy/` w Brainie przy pierwszym uruchomieniu `mentor` albo `mentor kurs`. Istniejące pliki nigdy nie są nadpisywane, więc możesz je edytować w Obsidianie i dopisywać własne notatki (np. osobiste linki do labów) — publiczne mapy w repozytorium celowo nie zawierają prywatnych linków ani danych. Każda mapa ma frontmatter (`type: course`, `id`, `title`, `aliases`) i sekcję `## Mapowanie lekcji` z tabelą `| Lekcja | Dział | Temat | Lab |`. Własny kurs dodasz jako plik `.md` z tym frontmatterem i mapowaniem lekcji z planu.

Wybór aktywnego kursu jest zapisany w `20 Projekty/Nauka Linuksa/Kursy/Aktywny.md` (`aktywny: <id>` albo `aktywny: brak`) i zmieniasz go komendą `mentor kurs`. W korepetycjach (`mentor`, `mentor dalej`) nauczyciel dostaje sekcję `[KURS: <tytuł>]` ze ścieżką pliku kursu i wszystkimi wierszami mapowania bieżącej lekcji (dział, temat, lab) albo napisem `brak mapowania w tym kursie`. Nauczyciel tylko czyta pliki w `Kursy/` — nie może ich zmieniać. Doradca (`mentor <pytanie>`) nie dostaje kontekstu kursu.

Integracja jest w pełni offline: `mentor` nie łączy się z platformami kursów, nie loguje się i nie synchronizuje postępów automatycznie (Coursera, Udemy, edX itp.). Laby online wymagają internetu i konta użytkownika na danej platformie, a nauczyciel nie ma dostępu do sieci. `mentor stan` liczy ukończone lekcje kursu na podstawie statusu `zrobione` w `Postępy.md`.

LPIC-1 wykracza poza plan 39 lekcji mentora — luki są wypisane w sekcji `## Poza planem mentora` mapy `lpic-1.md`. Podobne uwagi ma mapa LPI Linux Essentials. Mapy są pomocnicze i nie zastępują oficjalnych materiałów LPI.

## Gdzie są postępy

Program zapisuje w Brainie:

- `20 Projekty/Nauka Linuksa.md` — strona projektu z dziennikiem prac;
- `20 Projekty/Nauka Linuksa/Postępy.md` — tabela wszystkich lekcji (kolumny `Moduł | Lekcja | Status | Data`), statusy `do zrobienia`, `w trakcie`, `zrobione`, `do powtórki`, oraz linia `Następna lekcja: ...`;
- `20 Projekty/Nauka Linuksa/Kursy/` — mapy kursów i `Aktywny.md` (wybór kursu); `mentor` tworzy brakujące mapy, nie nadpisując istniejących plików;
- `10 Wiedza/Linux/Ściągi/<id> <tytuł>.md` — ściąga z lekcji (komendy z jednym zdaniem wyjaśnienia i sekcja `Zadania`), a z doradcy `doradca <tytuł>.md`;
- link do strony projektu w `Huby/IT.md` w sekcji `## 🐧 Linux`.

Przy pierwszym uruchomieniu na danym Brainie `mentor` tworzy brakujące pliki projektu i dodaje link w hubie. Przy kolejnych uruchomieniach dopisuje do tabeli nowe lekcje z planu (jako `do zrobienia`), nigdy nie zmienia ani nie usuwa istniejących wierszy; gdy tabeli nie da się odczytać, nie rusza pliku i wypisuje ostrzeżenie. Przed każdą sesją kopiuje pliki projektu (w tym katalog `Kursy/`) do `~/.local/state/linux-mentor/backups/` — poza Brainem, żeby kopie nie trafiały do synchronizacji.

## Plan lekcji

39 lekcji w 7 modułach:

1. Pliki i terminal (6)
2. Procesy i system (6)
3. Uprawnienia i użytkownicy (5)
4. Pakiety (5)
5. Sieć i ssh (6)
6. Skrypty powłoki (6)
7. Git i GitHub (5)

Pełny plan z tytułami i zakresem każdej lekcji znajduje się w wygenerowanej definicji agenta oraz w tabeli `Postępy.md`.

Mapy kursów (LPI Linux Essentials, LPIC-1, laby) są w Brainie w `20 Projekty/Nauka Linuksa/Kursy/`; możesz je edytować w Obsidianie, a `mentor` nie nadpisze istniejących plików.

## Konfiguracja

`~/.config/linux-mentor/config.json`:

```json
{
  "brain_path": "/home/użytkownik/Documents/Brain",
  "exercise_dir": "/home/użytkownik/linux-cwiczenia",
  "model": "opencode-go/deepseek-v4.1-flash",
  "agent": "linux-mentor",
  "machine": "komputer"
}
```

Stan lokalny (ostatnia sesja i kopie zapasowe): `~/.local/state/linux-mentor/`.

## Aktualizacja

```sh
cd linux-mentor
git pull
./install.sh
```

## Testy

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Testy nie korzystają z sieci ani z modelu — wywołanie `opencode` jest w nich podmienione.
