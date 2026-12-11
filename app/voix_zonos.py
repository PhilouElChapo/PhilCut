"""1.4.99 : voix ZONOS3-Mini sur ce poste — dire un texte avec sa propre voix (ou celle d'une personne d'accord), gratuit.

Modèle : ZONOS3-Mini de Zyphra (novembre 2026 ; poids Apache 2.0, code MIT) : 800 millions de paramètres dont 100 millions
actifs, 43 langues dont le français, son à 44,1 kHz, empreinte de voix tirée d'un extrait (jusqu'à 60 s). Programme :
zonos3-cli (C++/ggml, sans Python), compilé pour PhilCut (version « outils » du dépôt) ; il tourne sur le processeur.

Mêmes règles que « Continuer avec ma voix » : seulement sa voix ou celle d'une personne qui a donné son accord (case qui
engage l'auteur), jamais une voix connue ; rien ne sort du poste ; le fichier dit qu'il est fait par IA.
"""
import hashlib
import os
import re
import subprocess
import sys

from .langue import _

CLE = "voix_zonos3"
GENRE_MOTEUR = "voix_zonos"
TAUX = 44100
MAX_MORCEAU = 220                       # caractères par appel (une ou deux phrases) : la barre avance, rien n'est trop long
CARS_PAR_SECONDE_MAXI = 30.0            # au-delà, la voix s'est arrêtée trop tôt (on parle environ 15 caractères par seconde)
ESSAIS = 3


class ErreurZonos(Exception):
    pass


def manquant(params=None):
    from . import packs_ia as P
    if not P.installe(CLE):
        return _("Installez le modèle « Voix ZONOS3 » : Edition › Préférences › IA locale (environ 0,9 Go, gratuit, "
                 "licence Apache 2.0, tout reste sur ce poste).")
    if not os.path.exists(programme()):
        return _("Le programme de la voix ZONOS3 manque : réinstallez le modèle « Voix ZONOS3 » (Préférences › IA locale).")
    return None


def programme():
    from . import packs_ia as P
    return os.path.join(P.dossier_moteur(GENRE_MOTEUR), "zonos3-cli" + (".exe" if sys.platform == "win32" else ""))


def _fichiers():
    from . import packs_ia as P
    d = P.dossier_modele(CLE)
    roles = (P.etat().get(CLE) or {}).get("roles") or {}
    return {r: os.path.join(d, n) for r, n in roles.items()}


def morceaux(texte, maxi=MAX_MORCEAU):
    """Le texte en morceaux de phrases entières (pas plus de `maxi` caractères, sauf une phrase plus longue)."""
    t = re.sub(r"\s+", " ", (texte or "")).strip()
    if not t:
        return []
    phrases = re.findall(r"[^.!?…]+[.!?…]*", t)
    out, cour = [], ""
    for p in (x.strip() for x in phrases):
        if not p:
            continue
        if cour and len(cour) + 1 + len(p) > maxi:
            out.append(cour)
            cour = p
        else:
            cour = (cour + " " + p).strip()
    if cour:
        out.append(cour)
    return out


def _cache_empreinte(reference):
    """Une empreinte de voix par extrait : calculée une fois, gardée à côté des sorties."""
    with open(reference, "rb") as f:
        h = hashlib.sha1(f.read()).hexdigest()[:16]
    d = os.path.join(dossier_sorties(), "empreintes")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, f"{h}.npy")


def commande(texte, sortie, reference=None, empreinte=None, graine=1, rythme=None):
    """La ligne de commande de zonos3-cli (séparée pour les essais)."""
    f = _fichiers()
    cmd = [programme(), f["backbone"], "--tts", texte, sortie, "--seed", str(int(graine)), "--cpu",
           "--headroom-db", "6"]                 # essai réel du 11/12 : pic à 1,06 avec la marge par défaut (3 dB)
    if f.get("decodeur"):
        cmd += ["--zac", f["decodeur"]]
    if empreinte and os.path.exists(empreinte):
        cmd += ["--speaker-embedding", empreinte]
    elif reference:
        cmd += ["--clone", reference, "--spk-encoder", f["encodeur"]]
        if empreinte:
            cmd += ["--save-speaker-embedding", empreinte]
    if rythme:
        cmd += ["--speaking-rate", f"{float(rythme):.1f}"]
    return cmd


def _lancer(cmd, arret):
    from . import moteur
    env = dict(os.environ, ZONOS3_FFMPEG=moteur.ffmpeg())
    opts = {"creationflags": 0x08000000} if sys.platform == "win32" else {}      # pas de console sous Windows
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, **opts)
    lignes = []
    while True:
        ligne = p.stdout.readline()
        if not ligne:
            break
        lignes.append(ligne.decode("utf-8", "replace").rstrip())
        if arret():
            p.kill()
            raise ErreurZonos(_("Arrêté."))
    if p.wait() != 0:
        raise ErreurZonos(_("La voix ZONOS3 a échoué : {e}", e=" ".join(lignes[-3:])[:300]))


def dire(texte, reference, sortie, params=None, progression=None, arret=lambda: False, graine=1, rythme=None, lancer=None):
    """Dit le texte avec la voix de l'extrait (fichier son) ; écrit un WAV 44,1 kHz et renvoie (chemin, durée)."""
    import tempfile
    import wave
    import numpy as np
    m = manquant(params) if lancer is None else None
    if m:
        raise ErreurZonos(m)
    parts = morceaux(texte)
    if not parts:
        raise ErreurZonos(_("Ecrivez le texte à dire."))
    prog = progression or (lambda f, t="": None)
    lancer = lancer or _lancer
    emp = _cache_empreinte(reference) if reference else None
    d = tempfile.mkdtemp(prefix="philcut-zonos-")
    sons = []
    for k, p in enumerate(parts):
        prog(0.02 + 0.93 * k / len(parts), _("Voix ZONOS3 : morceau {i} sur {n}", i=k + 1, n=len(parts)))
        meilleur = None
        for essai in range(ESSAIS):     # essai réel du 11/12 : il arrive que la voix s'arrête avant la fin du texte
            f = os.path.join(d, f"m{k:03d}_{essai}.wav")
            lancer(commande(p, f, reference, emp, graine + essai, rythme), arret)
            with wave.open(f) as w:
                taux = w.getframerate()
                son = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
                if w.getnchannels() > 1:
                    son = son.reshape(-1, w.getnchannels()).mean(axis=1)
            if meilleur is None or son.size > meilleur.size:
                meilleur = son
            if son.size / taux >= len(p) / CARS_PAR_SECONDE_MAXI:
                break
        sons += [meilleur, np.zeros(int(0.25 * taux), np.float32)]
    son = np.concatenate(sons[:-1])
    pic = float(np.max(np.abs(son))) if son.size else 0.0
    if pic > 0.98:
        son = son * (0.98 / pic)
    with wave.open(sortie, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(taux)
        w.writeframes((son * 32767).astype(np.int16).tobytes())
    _mention_ia(sortie)
    prog(1.0, _("Terminé"))
    return sortie, son.size / taux


def _mention_ia(chemin):
    import struct

    def champ(cle, texte):
        b = texte.encode("utf-8") + b"\0"
        if len(b) % 2:
            b += b"\0"
        return cle + struct.pack("<I", len(b)) + b
    info = b"INFO" + champ(b"ICMT", "Voix fabriquee par IA (ZONOS3-Mini, PhilCut) a partir d'un extrait consenti") + \
        champ(b"ISFT", "PhilCut")
    bloc = b"LIST" + struct.pack("<I", len(info)) + info
    with open(chemin, "r+b") as f:
        f.seek(0, 2)
        f.write(bloc)
        taille = f.tell()
        f.seek(4)
        f.write(struct.pack("<I", taille - 8))


def dossier_sorties():
    from . import voix_clone as V
    return V.dossier_sorties()
