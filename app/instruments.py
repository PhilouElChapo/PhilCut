"""1.4.205 — les 12 familles d'instruments d'un morceau (DeFormer, Meta), et qui joue à chaque instant.

Philippe, 25/12 22h53 : « le clip saurait quand joue la guitare ou le violon et montrerait le bon musicien : oui, il faut intégrer ;
à intégrer sur une piste musique et avoir cette option dans un menu ». Brique commune, prévue aussi pour PhilMusic : elle ne connaît
ni la fenêtre ni le projet.

Calcul sur ce poste (moteur « Labo »), gratuit, rien n'est envoyé. Licence de DeFormer : CC BY-NC 4.0, usage non commercial."""
import hashlib
import os
import shutil
import tempfile

import numpy as np

from .langue import _

GENRE = "instruments"
TAUX = 44100
PAS = 0.25                     # secondes entre deux mesures de « qui joue »
# noms des pistes rendues par DeFormer, dans son ordre
PISTES = ("drums", "bass", "vocals", "piano", "ac_guitar", "e_guitar", "wind", "pitched_perc", "keys", "sitar", "sfx", "strings")
NOMS = {"drums": _("Batterie"), "bass": _("Basse"), "vocals": _("Voix"), "piano": _("Piano"), "ac_guitar": _("Guitare acoustique"),
        "e_guitar": _("Guitare électrique"), "wind": _("Vents (cuivres, saxophone, flûte)"),
        "pitched_perc": _("Percussions mélodiques (xylophone…)"), "keys": _("Claviers, orgue, synthétiseur"), "sitar": _("Sitar"),
        "sfx": _("Bruitages"), "strings": _("Cordes (violon, violoncelle)")}
# les musiciens d'un clip (clip_groupe.ROLES) : le rôle, et ce qu'on voit jouer
ROLES = {"drums": ("batterie", "drummer behind a drum kit"), "bass": ("basse", "bass player"),
         "vocals": ("chant", "lead singer at the microphone"), "piano": ("claviers", "pianist at a piano"),
         "ac_guitar": ("guitare", "guitarist playing an acoustic guitar"), "e_guitar": ("guitare", "guitarist playing an electric guitar"),
         "wind": ("cuivres", "wind instrument player"), "pitched_perc": ("batterie", "percussionist playing a xylophone"),
         "keys": ("claviers", "keyboard player"), "sitar": ("guitare", "musician playing a sitar"),
         "strings": ("cordes", "violinist")}
AVERTISSEMENT = _("DeFormer (Meta) est réservé à un usage non commercial : clips personnels oui, publicité ou vidéo d'une entreprise non.")


def manque():
    from . import labo_local as LL
    return LL.manque(GENRE)


def lent():
    """Sans carte NVIDIA, neuf minutes de calcul pour quatre secondes de musique (mesuré le 25/12) : on le dit avant."""
    from . import labo_local as LL
    if not LL.lent():
        return ""
    return _("Pas de carte NVIDIA sur ce poste : comptez plusieurs heures de calcul pour une chanson. A faire plutôt sur un poste "
             "qui en a une.")


def dossier_de(source, debut=0.0, duree=None):
    """Où sont (ou seront) les pistes de ce passage : le même morceau n'est jamais recalculé."""
    from . import separation as S
    i = os.stat(source)
    clef = f"{os.path.abspath(source)}|{i.st_size}|{int(i.st_mtime)}|{debut:.2f}|{duree or 0:.2f}"
    base = os.path.splitext(os.path.basename(source))[0][:40]
    return os.path.join(S.dossier_sorties(), "instruments", f"{base}_{hashlib.sha1(clef.encode()).hexdigest()[:8]}")


def deja(source, debut=0.0, duree=None):
    """Les pistes déjà séparées de ce passage, ou {}."""
    try:
        d = dossier_de(source, debut, duree)
    except OSError:
        return {}
    out = {p: os.path.join(d, p + ".wav") for p in PISTES}
    return out if all(os.path.exists(c) for c in out.values()) else {}


def separer(source, debut=0.0, duree=None, progression=None, arret=lambda: False, lancer=None):
    """Les 12 pistes du morceau : {piste: WAV}. Additionnées, elles redonnent à peu près le morceau (pas exactement)."""
    from . import labo_local as LL, moteur
    faites = deja(source, debut, duree)
    if faites:
        return faites
    tmp = tempfile.mkdtemp(prefix="philcut-instruments-")
    try:
        son = os.path.join(tmp, "source.wav")
        args = (["-ss", f"{debut:.3f}"] if debut else []) + (["-t", f"{duree:.3f}"] if duree else [])
        moteur.lancer(["-y", "-v", "error"] + args + ["-i", source, "-vn", "-ac", "2", "-ar", str(TAUX), "-c:a", "pcm_s16le", son])
        rendu = os.path.join(tmp, "pistes")
        (lancer or LL.lancer)(GENRE, ["--source", son, "--sortie", rendu], progression, arret)
        manquantes = [p for p in PISTES if not os.path.exists(os.path.join(rendu, p + ".wav"))]
        if manquantes:
            raise RuntimeError(_("La séparation des instruments n'a rien rendu."))
        d = dossier_de(source, debut, duree)
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.rmtree(d, ignore_errors=True)
        shutil.move(rendu, d)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return deja(source, debut, duree)


def reste(source, gardees, sortie, debut=0.0, duree=None):
    """Le morceau moins les pistes mises à part : avec elles, il redonne exactement le son d'origine."""
    import wave
    from . import moteur
    args = (["-ss", f"{debut:.3f}"] if debut else []) + (["-t", f"{duree:.3f}"] if duree else [])
    brut = moteur.sortie(args + ["-i", source, "-vn", "-ac", "2", "-ar", str(TAUX), "-f", "s16le", "-"], delai=1800)
    y = np.frombuffer(brut[: len(brut) - len(brut) % 4], dtype="<i2").astype(np.int32)
    for c in gardees:
        with wave.open(c, "rb") as w:
            x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
        n = min(len(x), len(y))
        y[:n] -= x[:n]
    with wave.open(sortie, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(TAUX)
        w.writeframes(np.clip(y, -32768, 32767).astype("<i2").tobytes())
    return sortie


# ------------------------------------------------------------------ qui joue, quand
def _niveaux(chemin):
    """Le niveau d'une piste (dB), une mesure tous les PAS."""
    import wave
    with wave.open(chemin, "rb") as w:
        n = int(PAS * w.getframerate())
        canaux, out = w.getnchannels(), []
        while True:
            b = w.readframes(n)
            if not b:
                break
            x = np.frombuffer(b, dtype="<i2").astype(np.float32) / 32768.0
            out.append(10 * np.log10(float(np.mean(x * x)) + 1e-9) if len(x) >= n * canaux // 4 else -90.0)
    return np.array(out, dtype=np.float32)


def ecouter(pistes):
    """{"pas", "niveaux": {piste: [dB]}, "presents": [pistes entendues, la plus présente d'abord]}. Une piste presque muette
    d'un bout à l'autre n'est que la fuite des autres : elle n'est pas « présente »."""
    niv = {p: _niveaux(c) for p, c in pistes.items() if p in PISTES}
    n = min((len(v) for v in niv.values()), default=0)
    if not n:
        return {"pas": PAS, "niveaux": {}, "presents": []}
    niv = {p: v[:n] for p, v in niv.items()}
    total = 10 * np.log10(sum(10 ** (v / 10) for v in niv.values()))
    fort = float(np.percentile(total, 90))
    parts = {}
    for p, v in niv.items():
        joue = (v > fort - 26) & (v > total - 20)          # audible dans le morceau, et pas couvert par le reste
        if joue.mean() >= 0.06 and joue.sum() * PAS >= 3.0:
            parts[p] = float(joue.mean()) * 100 + float(np.percentile(v, 90)) - fort
    return {"pas": PAS, "niveaux": {p: [int(round(float(x))) for x in v] for p, v in niv.items()},
            "presents": sorted(parts, key=lambda p: -parts[p])}


def resume(ecoute):
    """« Batterie, Basse, Guitare acoustique », dans l'ordre de présence."""
    return ", ".join(NOMS[p] for p in ecoute.get("presents") or [] if p != "vocals")


def _zone(ecoute, piste, debut, fin):
    v = np.array(ecoute["niveaux"].get(piste) or [], dtype=np.float32)
    a, b = int(debut / ecoute["pas"]), max(int(debut / ecoute["pas"]) + 1, int(round(fin / ecoute["pas"])))
    return v, v[a:b]


def qui_joue(ecoute, debut, fin):
    """Les pistes que l'on entend vraiment entre debut et fin, la plus en avant d'abord (voix et bruitages à part) :
    [(piste, mise en avant)]. « En avant » : plus fort que d'habitude pour cet instrument, et fort dans le morceau à ce moment ;
    une batterie qui joue partout pareil ne cache donc pas le violon qui prend la parole."""
    out = []
    presents = [p for p in ecoute.get("presents") or [] if p not in ("vocals", "sfx")]
    zones = {p: _zone(ecoute, p, debut, fin) for p in presents}
    maxi = max((float(z.mean()) for _v, z in zones.values() if len(z)), default=-90.0)
    for p, (v, z) in zones.items():
        if not len(z):
            continue
        m = float(z.mean())
        if m < maxi - 18 or m < -60:
            continue
        actif = v[v > -60]
        habitude = float(np.median(actif)) if len(actif) else -60.0
        out.append((p, round((m - habitude) + 0.5 * (m - maxi), 2)))
    return sorted(out, key=lambda x: -x[1])


def roles_entendus(ecoute):
    """[(rôle, ce qu'on voit jouer en anglais, piste)] : un musicien par rôle, d'après ce qu'on entend ; la voix d'abord."""
    out, vus = [], set()
    pistes = [p for p in ecoute.get("presents") or [] if p in ROLES]
    for p in sorted(pistes, key=lambda p: p != "vocals"):
        role, en = ROLES[p]
        if role not in vus:
            vus.add(role)
            out.append((role, en, p))
    return out


def roles_dans(ecoute, debut, fin):
    """Les rôles qui jouent dans ce passage, le plus en avant d'abord : [(rôle, piste)]."""
    out, vus = [], set()
    for p, _s in qui_joue(ecoute, debut, fin):
        role = ROLES[p][0]
        if role not in vus:
            vus.add(role)
            out.append((role, p))
    return out
