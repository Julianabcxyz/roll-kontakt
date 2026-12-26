"""Liten automatisk "tim-push" för Roll & Kontakt.

Körs varje timme av Schemaläggaren i Windows (se tools/setup_hourly.ps1).
Regeln från grundaren: stora ändringar sparas direkt, små ändringar skickas
en gång i timmen.

Vad skriptet gör:
  1. Frågar git om något har ändrats i projektmappen.
  2. Inget ändrat -> gör ingenting (inga tomma sparningar).
  3. Något ändrat -> sparar (commit) och skickar (push) till GitHub.
  4. Skriver resultatet till .autopush.log.

Bara standardbiblioteket används, så det kräver inga extra paket.
"""

from __future__ import annotations

import datetime as dt
import pathlib
import subprocess
import sys

# Projektmappens rot (mappen som ligger ovanför tools/)
ROOT = pathlib.Path(__file__).resolve().parent.parent
LOGG = ROOT / ".autopush.log"


def logga(text: str) -> None:
    """Skriver en rad med tid till loggfilen och till skärmen."""
    rad = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S}  {text}"
    print(rad)
    with open(LOGG, "a", encoding="utf-8") as f:
        f.write(rad + "\n")


def git(*args: str) -> subprocess.CompletedProcess:
    """Kör ett git-kommando i projektmappen och fångar utskriften."""
    return subprocess.run(
        ["git", "-C", str(ROOT), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def main() -> int:
    # 1. Är detta en git-mapp med en fjärr (origin)?
    if git("rev-parse", "--is-inside-work-tree").returncode != 0:
        logga("FEL: projektmappen är inte en git-mapp.")
        return 1
    if git("remote", "get-url", "origin").returncode != 0:
        logga("FEL: ingen fjärr (origin) är inställd.")
        return 1

    # 2. Har något ändrats?
    status = git("status", "--porcelain")
    if status.returncode != 0:
        logga("FEL: git status gick misslyckades: " + status.stderr.strip())
        return 1
    if not status.stdout.strip():
        logga("Inget har ändrats. Gör ingenting.")
        return 0

    # 3. Spara allt som ändrats.
    git("add", "-A")
    if git("diff", "--cached", "--quiet").returncode == 0:
        logga("Inget att spara efter git add. Gör ingenting.")
        return 0
    meddelande = f"småändring: automatisk timrapport {dt.datetime.now():%Y-%m-%d %H:%M}"
    commit = git("commit", "-m", meddelande)
    if commit.returncode != 0:
        logga("FEL: kunde inte spara: " + (commit.stderr or commit.stdout).strip())
        return 1

    # 4. Skicka till GitHub. Om någon annan hunnit spara först: hämta och försök igen.
    push = git("push", "origin", "HEAD")
    if push.returncode != 0:
        logga("Push avvisades, försöker hämta senaste och skicka igen.")
        hamta = git("pull", "--rebase", "--autostash", "origin", "HEAD")
        if hamta.returncode == 0:
            push = git("push", "origin", "HEAD")
    if push.returncode != 0:
        logga("FEL: kunde inte skicka: " + (push.stderr or push.stdout).strip())
        return 1

    logga("Klart: små ändringar sparade och skickade till GitHub.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
