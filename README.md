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
mentor stan                         # pokaż tabelę postępów i następną lekcję
mentor "jak sprawdzić rozmiar katalogu"   # tryb doradcy
```

W trakcie korepetycji:

- `!komenda` (np. `!ls -la`) — wykonaj komendę w `~/linux-cwiczenia`; program wypisuje wynik i wysyła go nauczycielowi razem z kodem wyjścia. Katalog roboczy jest pamiętany między komendami (`!cd podkatalog` działa). Wyjście jest obcinane do ostatnich 200 linii / 20 000 znaków, a komenda ma limit 60 sekund;
- `koniec` (albo Ctrl+D) — zakończ sesję; program prosi nauczyciela o zapis postępów, dziennika prac i ściągi, a potem sprawdza, czy plik stanu rzeczywiście się zmienił. Jeśli nie, wypisuje ostrzeżenie ze ścieżką pliku;
- puste linie są pomijane.

Zasady nauczyciela: najpierw jeden najlepszy sposób niezależny od dystrybucji, potem różnice dla Arch, Debiana i Ubuntu; krótkie odpowiedzi; ostrzeżenie, co robi komenda, zanim każę użyć `sudo` lub czegoś niszczącego; na serwerze tylko zadania bezpieczne dla usług.

## Kolory

Na prawdziwym terminalu `mentor` koloruje wyjście, żeby nie zlewało się w jedną białą całość:

- odpowiedź nauczyciela — cyjan, oddzielona przygaszoną linią;
- wynik komendy `!...` — żółty, z podpisem `↳ wynik: <komenda>`;
- ostrzeżenia (np. brak zapisu postępów) — czerwone;
- znak zachęty `Ty ›` — zielony;
- tabela i następna lekcja w `mentor stan` — bez zmian, z niebieską linią `Następna lekcja:`.

Kolory wyłącza zmienna `NO_COLOR=1` (np. `NO_COLOR=1 mentor`) albo uruchomienie poza terminalem (pipe, przekierowanie do pliku). `MENTOR_COLOR=1` wymusza kolory nawet przy `NO_COLOR`, a `MENTOR_COLOR=0` wyłącza je zawsze.


## Gdzie są postępy

Program zapisuje w Brainie:

- `20 Projekty/Nauka Linuksa.md` — strona projektu z dziennikiem prac;
- `20 Projekty/Nauka Linuksa/Postępy.md` — tabela wszystkich lekcji (kolumny `Moduł | Lekcja | Status | Data`), statusy `do zrobienia`, `w trakcie`, `zrobione`, `do powtórki`, oraz linia `Następna lekcja: ...`;
- `10 Wiedza/Linux/Ściągi/<id> <tytuł>.md` — ściąga z lekcji (komendy z jednym zdaniem wyjaśnienia i sekcja `Zadania`), a z doradcy `doradca <tytuł>.md`;
- link do strony projektu w `Huby/IT.md` w sekcji `## 🐧 Linux`.

Przy pierwszym uruchomieniu na danym Brainie `mentor` tworzy brakujące pliki projektu i dodaje link w hubie. Przy kolejnych uruchomieniach dopisuje do tabeli nowe lekcje z planu (jako `do zrobienia`), nigdy nie zmienia ani nie usuwa istniejących wierszy; gdy tabeli nie da się odczytać, nie rusza pliku i wypisuje ostrzeżenie. Przed każdą sesją kopiuje pliki projektu do `~/.local/state/linux-mentor/backups/` — poza Brainem, żeby kopie nie trafiały do synchronizacji.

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
