"""Liten automatisk "tim-push" för Roll & Kontakt.

Körs varje timme av Schemaläggaren i Windows (se tools/setup_hourly.ps1).
Regeln från grundaren: stora ändringar sparas direkt, små ändringar skickas
en gång i timmen.

Vad skriptet gör varje gång:
  1. Rensar en halvfärdig rebase om en tidigare körning kraschade.
  2. Sparar (commit) alla lokala ändringar, om det finns några.
  3. Kollar om vi ligger före GitHub (t.ex. förra timmen var datorn offline
     och sparningen blev kvar lokalt) och skickar i så fall.
  4. Inget att spara och inget att skicka -> gör ingenting.
  5. Skriver allt till .autopush.log.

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


def feltext(svar: subprocess.CompletedProcess) -> str:
    """Plockar ut den mest användbara felraden ur ett git-svar."""
    text = (svar.stderr or svar.stdout or "").strip()
    rader = [r.strip() for r in text.splitlines() if r.strip()]
    return " | ".join(rader[-3:]) if rader else "(inget felmeddelande)"


def rensa_gammal_rebase() -> None:
    """Avbryter en halvfärdig rebase som kan ligga kvar efter en krasch."""
    for namn in ("rebase-merge", "rebase-apply"):
        p = git("rev-parse", "--git-path", namn)
        sokvag = (ROOT / p.stdout.strip()) if p.returncode == 0 and p.stdout.strip() else None
        if sokvag is not None and sokvag.exists():
            git("rebase", "--abort")
            logga("Rensade en halvfärdig rebase från en tidigare körning.")


def ligget_fore_github(uppstrom: str) -> int:
    """Hur många sparade commits ligger lokalt som GitHub inte har?"""
    svar = git("rev-list", "--count", f"{uppstrom}..HEAD")
    return int(svar.stdout.strip()) if svar.returncode == 0 and svar.stdout.strip().isdigit() else 0


def main() -> int:
    # 0. Är detta en git-mapp med en fjärr (origin)?
    if git("rev-parse", "--is-inside-work-tree").returncode != 0:
        logga("FEL: projektmappen är inte en git-mapp.")
        return 1
    if git("remote", "get-url", "origin").returncode != 0:
        logga("FEL: ingen fjärr (origin) är inställd.")
        return 1

    rensa_gammal_rebase()

    # 1. Hämta senaste läget från GitHub (behövs för att veta om vi ligger före).
    if git("fetch", "origin").returncode != 0:
        logga("VARNING: kunde inte nå GitHub just nu (offline?). Lokala ändringar sparas ändå.")

    uppstrom = "origin/main"
    namn = git("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    if namn.returncode == 0 and namn.stdout.strip():
        uppstrom = namn.stdout.strip()

    # 2. Spara lokala ändringar (om det finns några).
    sparat = False
    status = git("status", "--porcelain")
    if status.returncode != 0:
        logga("FEL: git status misslyckades: " + feltext(status))
        return 1
    if status.stdout.strip():
        filer = [rad[3:].strip() for rad in status.stdout.splitlines() if rad.strip()]
        git("add", "-A")
        if git("diff", "--cached", "--quiet").returncode == 0:
            logga("Inga filändringar att spara (bara tomma mappar eller ignorerade filer).")
        else:
            lista = ", ".join(filer[:15]) + (" ..." if len(filer) > 15 else "")
            meddelande = (
                f"småändring: automatisk timrapport {dt.datetime.now():%Y-%m-%d %H:%M}\n\n"
                f"Filer: {lista}\n"
            )
            commit = git("commit", "-m", meddelande)
            if commit.returncode != 0:
                logga("FEL: kunde inte spara: " + feltext(commit))
                return 1
            sparat = True
            logga("Sparade lokalt: " + lista)

    # 3. Ska vi skicka något? Ja om vi just sparade, eller om vi ligger före GitHub.
    fore = ligget_fore_github(uppstrom)
    if not sparat and fore == 0:
        logga("Inget har ändrats och allt finns på GitHub. Gör ingenting.")
        return 0

    # 4. Skicka. Om GitHub har ändringar som vi inte har: lägg våra ovanpå och försök igen.
    push = git("push", "origin", "HEAD")
    if push.returncode != 0:
        logga("Push avvisades. Hämtar GitHub-versionen och lägger våra ändringar ovanpå.")
        # --autostash: lägg undan filer som inte är sparade (t.ex. loggfilen) medan vi hämtar
        hamta = git("pull", "--rebase", "--autostash", "origin", "HEAD")
        if hamta.returncode != 0:
            git("rebase", "--abort")       # lämna aldrig en halvfärdig rebase kvar
            logga("FEL: kunde inte hämta GitHub-versionen eller lägga våra ändringar ovanpå. "
                  "Är datorn offline, eller har samma fil ändrats på båda ställena? "
                  "Då måste en människa lösa det. Detalj: " + feltext(hamta))
            return 1
        push = git("push", "origin", "HEAD")
    if push.returncode != 0:
        logga("FEL: kunde inte skicka till GitHub: " + feltext(push))
        return 1

    logga("Klart: allt är skickat till GitHub.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
