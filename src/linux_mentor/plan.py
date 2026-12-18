"""Plan lekcji: jedno źródło prawdy dla programu i dla nauczyciela."""
from typing import List, NamedTuple

MODULES = [
    {
        "title": "Pliki i terminal",
        "lessons": [
            {"title": "Poruszanie się", "scope": "pwd, ls, cd, ścieżki względne i bezwzględne, uzupełnianie tabulatorem"},
            {"title": "Tworzenie, kopiowanie i przenoszenie", "scope": "mkdir, cp, mv, rm, struktura katalogów"},
            {"title": "Czytanie plików", "scope": "cat, less, head, tail, numerowanie linii"},
            {"title": "Wyszukiwanie plików i treści", "scope": "find, grep, różnica między wyszukiwaniem nazw a treścią"},
            {"title": "Potoki i przekierowania", "scope": "operator |, >, >>, łączenie komend, wc, sort, uniq"},
            {"title": "Dowiązania i archiwa", "scope": "ln -s, tar, gzip, kompresja i rozpakowywanie"},
        ],
    },
    {
        "title": "Procesy i system",
        "lessons": [
            {"title": "Co działa", "scope": "ps, identyfikator procesu (PID), proces nadrzędny, własność procesu"},
            {"title": "Kończenie procesów", "scope": "kill, sygnały TERM i KILL, pkill, killall, kiedy którego użyć"},
            {"title": "Monitorowanie zasobów", "scope": "top, htop, obciążenie, free, df, du"},
            {"title": "Usługi systemd", "scope": "systemctl status, start, stop, enable, disable, journalctl -u"},
            {"title": "Logi systemowe", "scope": "journalctl, katalog /var/log, filtrowanie po czasie i usłudze"},
            {"title": "Zadania cykliczne", "scope": "cron, crontab, timery systemd"},
        ],
    },
    {
        "title": "Uprawnienia i użytkownicy",
        "lessons": [
            {"title": "Użytkownicy i grupy", "scope": "id, whoami, pliki /etc/passwd i /etc/group, useradd, usermod"},
            {"title": "Uprawnienia plików", "scope": "rwx, chmod w zapisie literowym i ósemkowym"},
            {"title": "Właściciel, grupa i nowe pliki", "scope": "chown, chgrp, umask"},
            {"title": "sudo i root", "scope": "sudo, su, różnica między nimi, zasady bezpieczeństwa"},
            {"title": "Uprawnienia katalogów", "scope": "prawo wykonania do katalogu, katalogi współdzielone, /tmp"},
        ],
    },
    {
        "title": "Pakiety",
        "lessons": [
            {"title": "pacman i apt obok siebie", "scope": "ta sama czynność w dwóch menedżerach pakietów, mapa poleceń"},
            {"title": "Instalowanie i usuwanie", "scope": "pacman -S, -R, apt install, remove, co robią zależności"},
            {"title": "Szukanie pakietów", "scope": "pacman -Ss, -Si, -Qo, apt search, show, który pakiet zawiera plik"},
            {"title": "Aktualizacja systemu", "scope": "pacman -Syu, apt update i upgrade, porządek przy aktualizacji"},
            {"title": "Źródła poza repozytorium", "scope": "AUR i helpery, Flatpak, ryzyko obcych źródeł"},
        ],
    },
    {
        "title": "Sieć i ssh",
        "lessons": [
            {"title": "Adresy i interfejsy", "scope": "ip a, ip r, DNS, resolvectl, ping"},
            {"title": "Porty i nasłuch", "scope": "ss -tulpn, który proces nasłuchuje, porty lokalne i publiczne"},
            {"title": "Łączenie przez ssh", "scope": "klucze, ssh, plik ~/.ssh/config, known_hosts"},
            {"title": "Kopiowanie plików", "scope": "scp, rsync, kopiowanie w obie strony"},
            {"title": "Diagnostyka sieci", "scope": "ping, traceroute, dig, curl, kolejność sprawdzania"},
            {"title": "Zapora", "scope": "ufw, firewalld, nftables, otwieranie portu"},
        ],
    },
    {
        "title": "Skrypty powłoki",
        "lessons": [
            {"title": "Pierwszy skrypt", "scope": "shebang, chmod +x, uruchamianie, zmienna PATH"},
            {"title": "Zmienne i argumenty", "scope": "zmienne, $1, $@, $#, kod wyjścia $?"},
            {"title": "Warunki", "scope": "if, test, [[ ]], porównywanie napisów i liczb"},
            {"title": "Pętle", "scope": "for, while, przetwarzanie listy plików"},
            {"title": "Funkcje i bezpieczne skrypty", "scope": "funkcje, set -euo pipefail, cudzysłowy"},
            {"title": "Własny projekt", "scope": "skrypt sprawdzający miejsce na dysku i robiący kopię katalogu"},
        ],
    },
    {
        "title": "Git i GitHub",
        "lessons": [
            {"title": "Pierwszy katalog i zapisy", "scope": "git init, status, add, commit, log"},
            {"title": "Gałęzie i scalanie", "scope": "git branch, switch, merge, rozwiązywanie konfliktów"},
            {"title": "Własne repozytorium na GitHubie", "scope": "klucz ssh, remote, push, pull, clone, gh"},
            {"title": "Cofanie zmian", "scope": "git restore, revert, reset, stash"},
            {"title": "Współpraca i porządek w repozytorium", "scope": "pull request, .gitignore, dobre komunikaty zapisów"},
        ],
    },
]


class Lesson(NamedTuple):
    id: str
    module: str
    title: str
    scope: str


def lessons() -> List[Lesson]:
    result: List[Lesson] = []
    for m, module in enumerate(MODULES, start=1):
        name = f"{m}. {module['title']}"
        for n, lesson in enumerate(module["lessons"], start=1):
            result.append(Lesson(f"{m}.{n}", name, lesson["title"], lesson["scope"]))
    return result


def render_plan_markdown() -> str:
    lines = ["## Plan lekcji", ""]
    current = None
    for lesson in lessons():
        if lesson.module != current:
            current = lesson.module
            lines += [f"### {current}", ""]
        lines.append(f"- {lesson.id} {lesson.title} — {lesson.scope}")
    return "\n".join(lines) + "\n"
