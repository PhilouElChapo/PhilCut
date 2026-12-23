"""Contrôle obligatoire avant chaque envoi (23/12/2026).

Né de trois fabrications perdues en deux jours (1.4.184, 1.4.185, 1.4.188) : deux fenêtres trop larges sur le serveur, dont la
police (DejaVu Sans) est plus large que celle du poste de développement (Inter), et un test en échec envoyé quand même.
Les essais tournent donc ici avec la police du serveur.

    python3 outils_dev/avant_envoi.py             les essais des modules modifiés, et tous les garde-fous
    python3 outils_dev/avant_envoi.py --tout      tous les essais
    python3 outils_dev/avant_envoi.py --installer  git refuse désormais un envoi qui ne passe pas ce contrôle
"""
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOUJOURS = ("test_garde_fous.py", "test_traductions.py")


def git(*a):
    return subprocess.run(["git", *a], cwd=RACINE, capture_output=True, text=True).stdout


def modifies():
    f = git("diff", "--name-only", "origin/main").split() + git("ls-files", "-o", "--exclude-standard").split()
    return sorted({x for x in f if os.path.exists(os.path.join(RACINE, x))})


def lire(p):
    with open(os.path.join(RACINE, p), encoding="utf-8") as h:
        return h.read()


def essais_concernes(fichiers, tout=False):
    tous = sorted(os.path.basename(p) for p in glob.glob(os.path.join(RACINE, "tests", "test_*.py")))
    if tout:
        return tous
    mods = [os.path.basename(f)[:-3] for f in fichiers if f.startswith("app/") and f.endswith(".py") and f != "app/config.py"]
    motif = re.compile(r"\b(%s)\b" % "|".join(map(re.escape, mods))) if mods else None
    pris = {os.path.basename(f) for f in fichiers if f.startswith("tests/test_")}
    pris |= {t for t in tous if motif and motif.search(lire("tests/" + t))}
    return sorted(pris | {t for t in TOUJOURS if t in tous})


def controles_rapides(fichiers):
    fautes = []
    py = [f for f in fichiers if f.endswith(".py")]
    for f in py:                                    # seulement ce que cet envoi ajoute : les remarques anciennes ne cachent pas les neuves
        def remarques(source):
            r = subprocess.run([sys.executable, "-m", "pyflakes"], input=source, cwd=RACINE, capture_output=True, text=True)
            return [re.sub(r"^<stdin>:\d+:\d+:? ", "", x) for x in (r.stdout + r.stderr).splitlines() if x.strip()]
        avant = remarques(git("show", "origin/main:" + f))
        fautes += [f"{f} : {x}" for x in remarques(lire(f)) if x not in avant]
    if any(f.startswith("app/") for f in fichiers):
        version = re.search(r'VERSION = "([^"]+)"', lire("app/config.py")).group(1)
        avant = re.search(r'VERSION = "([^"]+)"', git("show", "origin/main:app/config.py"))
        if avant and avant.group(1) == version:
            fautes.append(f"le numéro de version n'a pas changé ({version})")
        if version not in lire("docs/nouveautes.md"):
            fautes.append(f"les nouveautés ne parlent pas de la {version}")
    for l in glob.glob(os.path.join(RACINE, "langues", "*.json")):
        with open(l, encoding="utf-8") as h:
            json.load(h)
    return fautes


def police_du_serveur():
    """Un réglage fontconfig où DejaVu est la seule police, comme sur le serveur de fabrication."""
    d = tempfile.mkdtemp(prefix="philcut-police-")
    os.makedirs(os.path.join(d, "polices"))
    trouvees = [x.split(":")[0] for x in subprocess.run(["fc-list"], capture_output=True, text=True).stdout.splitlines()
                if re.search(r"/DejaVu(Sans|SansMono|Serif)(-Bold)?\.ttf", x)]
    if not any(x.endswith("/DejaVuSans.ttf") for x in trouvees):
        sys.exit("✕ police DejaVu absente (paquet fonts-dejavu-core) : la largeur des fenêtres ne peut pas être vérifiée")
    for x in trouvees:
        os.symlink(x, os.path.join(d, "polices", os.path.basename(x)))
    p = os.path.join(d, "fonts.conf")
    with open(p, "w", encoding="utf-8") as h:
        h.write('<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig>'
                f"<dir>{d}/polices</dir><cachedir>{d}/cache</cachedir></fontconfig>")
    return p


def essayer(nom, conf):
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", FONTCONFIG_FILE=conf)
    for essai in range(2):                      # un essai fragile sous la charge est relancé une fois, et c'est dit
        try:
            r = subprocess.run([sys.executable, "-W", "ignore", "tests/" + nom], cwd=RACINE, env=env, capture_output=True, text=True,
                               timeout=600)
            sortie = r.stdout + r.stderr
            if r.returncode == 0:
                return nom, True, "réussi au second essai" if essai else ""
        except subprocess.TimeoutExpired:
            sortie = "plus de 10 minutes"
    erreurs = [x for x in sortie.splitlines() if re.match(r"(FAIL|ERROR|\w*Error)\b", x)]
    return nom, False, " | ".join(erreurs)[:600] or sortie[-300:]


def installer():
    p = os.path.join(RACINE, ".git", "hooks", "pre-push")
    with open(p, "w", encoding="utf-8") as h:
        h.write("#!/bin/sh\nexec python3 outils_dev/avant_envoi.py </dev/null\n")
    os.chmod(p, 0o755)
    print("Contrôle installé : un envoi qui échoue est refusé.")


def main():
    if "--installer" in sys.argv:
        return installer()
    t0 = time.time()
    fichiers = modifies()
    fautes = controles_rapides(fichiers)
    code = [f for f in fichiers if f.startswith(("app/", "tests/", "langues/"))]
    noms = essais_concernes(fichiers, "--tout" in sys.argv) if code or "--tout" in sys.argv else []
    conf = police_du_serveur() if noms else ""
    with ThreadPoolExecutor(2) as ex:
        for nom, ok, detail in ex.map(lambda n: essayer(n, conf), noms):
            if not ok:
                fautes.append(f"{nom} : {detail}")
            elif detail:
                print(f"  {nom} : {detail}")
    for x in fautes:
        print("✕", x)
    print(f"{len(noms)} essais, {len(fautes)} faute(s), {time.time() - t0:.0f} s — " + ("NE PAS ENVOYER" if fautes else "envoi possible"))
    sys.exit(1 if fautes else 0)


if __name__ == "__main__":
    main()
