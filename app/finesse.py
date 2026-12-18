"""1.4.156 — finesse du montage (Philippe, 18/12 : « on fait A et C » après la comparaison avec le montage « Claude + CapCut »
de Matt Loui ; son skill est lu pour s'en inspirer, sans licence rien de son code n'est repris).

- enveloppe / caler : le volume mesuré toutes les 10 ms ; chaque bord de coupe est placé dans le creux le plus proche,
  pour ne pas mordre une syllabe ni laisser un bout de souffle.
- relire : le son du montage est transcrit une 2e fois et relu : répétitions, « euh » et longs blancs restés (la 1re
  transcription fond souvent une redite en une seule suite de mots).
- flashs : un plan posé au-dessus de la vidéo (plan de coupe, animation) ne commence pas moins de 0,5 s après une coupe
  de la vidéo du dessous et ne finit pas moins de 0,5 s avant la suivante (sinon un éclair d'image apparaît).
- gain_musique : la musique réglée d'après les volumes mesurés, 15 dB sous la voix.
"""
import os
import subprocess

import numpy as np

from .langue import _

PAS = 0.01                 # une mesure toutes les 10 ms
SEUIL_FLASH = 0.5          # secondes
MUSIQUE_SOUS_VOIX = 15.0   # dB


def _sans_console():
    if os.name == "nt":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        return {"startupinfo": si, "creationflags": 0x08000000}
    return {}


# ------------------------------------------------------------------ volume et creux
def enveloppe(chemin, debut=0.0, duree=None):
    """Volume (dBFS) du son de `chemin` toutes les 10 ms ; tableau vide si le son ne se lit pas."""
    from . import moteur
    cmd = [moteur.ffmpeg(), "-v", "error", "-nostdin"]
    if debut:
        cmd += ["-ss", f"{debut:.3f}"]
    if duree:
        cmd += ["-t", f"{duree:.3f}"]
    cmd += ["-i", chemin, "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"]
    try:
        brut = subprocess.run(cmd, capture_output=True, timeout=1800, **_sans_console()).stdout
    except Exception:      # noqa: BLE001
        brut = b""
    x = np.frombuffer(brut[:len(brut) // 2 * 2], np.int16).astype(np.float32) / 32768
    n = len(x) // 160
    if not n:
        return np.zeros(0, np.float32)
    return (10 * np.log10((x[:n * 160].reshape(n, 160) ** 2).mean(1) + 1e-12)).astype(np.float32)


def caler(env, t, fenetre=0.07, avant=None, apres=None):
    """L'instant le plus calme à ±fenetre de t (bornes avant / après facultatives) ; t si l'enveloppe manque."""
    if env is None or not len(env):
        return t
    a = max(0.0, t - fenetre if avant is None else max(avant, t - fenetre))
    b = t + fenetre if apres is None else min(apres, t + fenetre)
    i, j = int(round(a / PAS)), min(len(env), int(round(b / PAS)) + 1)
    if j - i < 2:
        return t
    tranche = env[i:j]
    k = int(np.argmin(tranche))
    if tranche[k] > float(env[min(len(env) - 1, max(0, int(round(t / PAS))))]) - 3.0:
        return t                                   # pas de vrai creux à côté : on ne bouge pas
    return round((i + k) * PAS, 3)


def caler_plages(plages, env, fenetre=0.07):
    """Chaque bord des plages à couper glissé dans le creux de volume voisin (sans jamais inverser ni vider la plage)."""
    out = []
    for a, b in plages:
        a2 = caler(env, a, fenetre, apres=(a + b) / 2)
        b2 = caler(env, b, fenetre, avant=(a + b) / 2)
        out.append((a2, b2) if b2 - a2 > 0.04 else (a, b))
    return out


# ------------------------------------------------------------------ relecture
def piste_parlee(projet):
    """La piste qui porte la voix : Vidéo 1 si ses plans ont du son, sinon la première piste son."""
    for piste in ["video"] + projet.pistes_audio() + ["voix"]:
        for c in projet.clips_piste(piste):
            m = projet.media(c["media"]) or {}
            if not c.get("muet") and (m.get("fiche") or {}).get("audio", m.get("genre") in ("audio", "video")) \
                    and os.path.exists(m.get("chemin", "")) and (piste != "video" or m.get("genre") == "video"):
                return piste
    return "video"


def mettre_a_plat(projet, piste, sortie, lancer=None):
    """Le son des plans de la piste mis bout à bout (WAV 16 kHz mono). Renvoie les morceaux
    [(instant dans le fichier, début sur la timeline, durée)] pour revenir aux temps du montage."""
    from . import moteur
    from .projet import duree_clip
    clips = [c for c in sorted(projet.clips_piste(piste), key=lambda c: c["debut"])
             if not c.get("muet") and os.path.exists((projet.media(c["media"]) or {}).get("chemin", ""))]
    if not clips:
        raise ValueError(_("Aucun plan avec du son à relire."))
    chemins, lignes, labels, morceaux, pos = [], [], [], [], 0.0
    for k, c in enumerate(clips):
        ch = projet.media(c["media"])["chemin"]
        if ch not in chemins:
            chemins.append(ch)
        v = float(c.get("vitesse") or 1.0)
        f = f"[{chemins.index(ch)}:a]atrim={c['src_debut']:.4f}:{c['src_fin']:.4f},asetpts=PTS-STARTPTS"
        if abs(v - 1.0) > 0.01:
            f += f",atempo={min(2.0, max(0.5, v)):.4f}"
        lignes.append(f + f",aresample=16000,aformat=channel_layouts=mono[a{k}]")
        labels.append(f"[a{k}]")
        d = duree_clip(c)
        morceaux.append((pos, float(c["debut"]), d))
        pos += d
    lignes.append("".join(labels) + f"concat=n={len(labels)}:v=0:a=1[ao]")
    script = sortie + ".graphe.txt"
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(";\n".join(lignes))
    args = ["-y", "-v", "error"]
    for ch in chemins:
        args += ["-i", ch]
    args += ["-filter_complex_script", script, "-map", "[ao]", "-ac", "1", "-ar", "16000", sortie]
    (lancer or (lambda a: moteur.lancer(a, delai=3600)))(args)
    try:
        os.remove(script)
    except OSError:
        pass
    return morceaux


def vers_montage(t, morceaux):
    """Un instant du fichier à plat → l'instant sur la timeline."""
    for pos, debut, d in morceaux:
        if pos - 1e-6 <= t <= pos + d + 1e-6:
            return round(debut + (t - pos), 3)
    return round(morceaux[-1][1] + morceaux[-1][2], 3) if morceaux else t


def redites(mots, maxi=6):
    """[(i, j)] : les mots i à j sont une suite de 1 à `maxi` mots redite aussitôt (on retire la première prise)."""
    from .reel_face import _net
    nets = [_net(m["mot"]) for m in mots]
    out, i = [], 0
    while i < len(nets):
        trouve = False
        for k in range(maxi, 0, -1):
            if i + 2 * k <= len(nets) and nets[i:i + k] == nets[i + k:i + 2 * k] and all(nets[i:i + k]) \
                    and (k > 1 or len(nets[i]) > 2):          # « à à », « de de » d'un seul mot court : laissés
                out.append((i, i + k - 1))
                i += k
                trouve = True
                break
        if not trouve:
            i += 1
    return out


def relire(projet, params, langue=None, progression=None, arret=lambda: False, transcrire=None, blanc=0.9, dossier=None):
    """Transcrit de nouveau le son du montage et renvoie ce qui reste à reprendre :
    [{"genre": "redite" | "hesitation" | "blanc", "t0", "t1", "texte", "plage": (a, b)}] en temps du montage,
    et le texte relu. Rien n'est modifié."""
    import tempfile
    from . import montage_texte as MT, sous_titres as ST
    av = progression or (lambda f, t="": None)
    piste = piste_parlee(projet)
    tmp = os.path.join(dossier or tempfile.gettempdir(), f"philcut_relecture_{os.getpid()}.wav")
    try:
        av(0.02, _("Son du montage mis à plat…"))
        morceaux = mettre_a_plat(projet, piste, tmp)
        if arret():
            raise InterruptedError()
        av(0.1, _("Deuxième transcription (sur ce poste)…"))
        segs = (transcrire or (lambda ch: ST.transcrire_fichier(
            ch, langue=langue, params=params, mots=True,
            progression=lambda f: av(0.1 + 0.8 * f, _("Deuxième transcription (sur ce poste)…")))))(tmp)
        env = enveloppe(tmp)
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
    mots = []
    for seg in segs:
        liste = seg[3] if len(seg) > 3 and seg[3] else [(seg[0], seg[1], seg[2])]
        for d, f, w in liste:
            if (w or "").strip():
                mots.append({"t0": float(d), "t1": float(max(f, d + 0.05)), "mot": w.strip(), "clip": 0})
    trouve = []

    def ajouter(genre, a, b, texte):
        a, b = caler_plages([(a, b)], env)[0]
        ta, tb = vers_montage(a, morceaux), vers_montage(b, morceaux)
        if tb - ta > 0.05:
            trouve.append({"genre": genre, "t0": ta, "t1": tb, "texte": texte, "plage": (ta, tb)})
    pris = set()
    for i, j in redites(mots):
        a = mots[i - 1]["t1"] if i > 0 else max(0.0, mots[i]["t0"] - 0.05)
        a = max(a, mots[i]["t0"] - 0.12)
        b = mots[j + 1]["t0"] - 0.03 if j + 1 < len(mots) else mots[j]["t1"]
        ajouter("redite", a, b, " ".join(m["mot"] for m in mots[i:j + 1]) + " / " + " ".join(m["mot"] for m in mots[j + 1:2 * j - i + 2]))
        pris.update(range(i, j + 1))
    for i in MT.hesitations(mots):
        if i not in pris:
            a = max(mots[i - 1]["t1"] if i > 0 else 0.0, mots[i]["t0"] - 0.12)
            b = mots[i + 1]["t0"] - 0.03 if i + 1 < len(mots) else mots[i]["t1"]
            ajouter("hesitation", a, b, mots[i]["mot"])
    for k, (x, y) in enumerate(zip(mots, mots[1:])):
        if y["t0"] - x["t1"] > blanc and k not in pris:          # le blanc après une redite part avec elle
            ajouter("blanc", x["t1"] + 0.2, y["t0"] - 0.15, _("{s} s sans parole après « {m} »", s=f"{y['t0'] - x['t1']:.1f}", m=x["mot"]))
    trouve.sort(key=lambda r: r["t0"])
    av(1.0, "")
    return trouve, " ".join(m["mot"] for m in mots)


# ------------------------------------------------------------------ pas de flash
def coupes_base(projet):
    """Les instants où l'image de Vidéo 1 change vraiment (une coupe invisible, même rush qui continue, ne compte pas)."""
    from .projet import fin_clip
    clips = sorted(projet.clips_piste("video"), key=lambda c: c["debut"])
    cuts = []
    for p, s in zip(clips, clips[1:]):
        continu = p["media"] == s["media"] and abs(float(p["src_fin"]) - float(s["src_debut"])) < 0.02 \
            and abs(fin_clip(p) - s["debut"]) < 0.02
        if not continu:
            cuts.append(round(float(s["debut"]), 3))
    if clips:
        cuts = [round(float(clips[0]["debut"]), 3)] + cuts + [round(fin_clip(clips[-1]), 3)]
    return cuts


def _plein_cadre(c):
    inc = c.get("incrust") or {}
    return float(inc.get("echelle", 1.0) or 1.0) >= 0.95 and not any((inc.get("recadre") or {}).values())


def flashs(projet, seuil=SEUIL_FLASH, seulement=None):
    """Les plans posés au-dessus de Vidéo 1 (plein cadre) qui laissent voir un éclair de la vidéo du dessous :
    [{"genre": "flash", "clip", "bord": "debut" | "fin", "t0", "t1", "vers", "texte"}]."""
    from .projet import fin_clip
    cuts = coupes_base(projet)
    out = []
    pleins = [x for x in projet.incrustations() if _plein_cadre(x)]
    couvert = lambda t, sauf: any(x is not sauf and float(x["debut"]) - 0.02 <= t <= fin_clip(x) + 0.02 for x in pleins)
    for c in sorted(pleins, key=lambda c: c["debut"]):
        if seulement is not None and not seulement(c):
            continue
        a, b = float(c["debut"]), fin_clip(c)
        avant = [x for x in cuts if x <= a + 0.02]
        apres = [x for x in cuts if x >= b - 0.02]
        if avant and 0.02 < a - avant[-1] < seuil and couvert((a + avant[-1]) / 2, c):
            avant = []                                  # un autre plan couvre déjà ce bout : pas d'éclair
        if apres and 0.02 < apres[0] - b < seuil and couvert((b + apres[0]) / 2, c):
            apres = []
        if avant and 0.02 < a - avant[-1] < seuil:
            out.append({"genre": "flash", "clip": c["id"], "bord": "debut", "t0": avant[-1], "t1": a, "vers": avant[-1],
                        "texte": _("{n} : {d} s d'image visibles juste avant son début", n=c.get("nom") or "?",
                                   d=f"{a - avant[-1]:.2f}")})
        if apres and 0.02 < apres[0] - b < seuil:
            out.append({"genre": "flash", "clip": c["id"], "bord": "fin", "t0": b, "t1": apres[0], "vers": apres[0],
                        "texte": _("{n} : {d} s d'image visibles juste après sa fin", n=c.get("nom") or "?",
                                   d=f"{apres[0] - b:.2f}")})
    return out


def corriger_flash(projet, f):
    """Le plan commence sur la coupe (ou s'étire jusqu'à elle) ; renvoie True si c'est fait."""
    from .projet import fin_clip
    c = next((x for x in projet.clips if x["id"] == f["clip"]), None)
    if c is None:
        return False
    m = projet.media(c["media"]) or {}
    v = float(c.get("vitesse") or 1.0)
    image = m.get("genre") == "image"
    duree_m = float((m.get("fiche") or {}).get("duree") or 0)
    if f["bord"] == "debut":
        d = float(c["debut"]) - f["vers"]
        if d <= 0:
            return False
        recul = d * v
        if image or float(c["src_debut"]) >= recul - 1e-3:
            c["src_debut"] = float(c["src_debut"]) if image else max(0.0, float(c["src_debut"]) - recul)
            if image:
                c["src_fin"] = float(c["src_fin"]) + recul
        elif image or not duree_m or float(c["src_fin"]) + recul <= duree_m + 1e-3:
            c["src_fin"] = float(c["src_fin"]) + recul
        else:
            return False
        c["debut"] = f["vers"]
    else:
        d = f["vers"] - fin_clip(c)
        if d <= 0:
            return False
        if image or not duree_m or float(c["src_fin"]) + d * v <= duree_m + 1e-3:
            c["src_fin"] = float(c["src_fin"]) + d * v
        else:
            return False
    projet.modifie = True
    return True


def corriger(projet, trouvailles, sauf=()):
    """Applique les corrections choisies : les éclairs d'abord (rien ne se décale), puis les passages coupés de la fin
    vers le début. Renvoie (secondes enlevées, éclairs corrigés)."""
    from . import montage_texte as MT
    n = sum(1 for f in trouvailles if f["genre"] == "flash" and corriger_flash(projet, f))
    enleve = MT.couper(projet, [f["plage"] for f in trouvailles if f["genre"] != "flash"], sauf)
    return enleve, n


# ------------------------------------------------------------------ niveaux
def gain_musique(lufs_musique, lufs_voix=-14.0, sous=MUSIQUE_SOUS_VOIX):
    """Le volume à donner à la musique pour qu'elle soit `sous` dB sous la voix (voix déjà portée à lufs_voix)."""
    if lufs_musique is None or lufs_musique < -60:
        return round(10 ** (-17.0 / 20), 3)
    return round(max(0.02, min(1.5, 10 ** (((lufs_voix - sous) - lufs_musique) / 20))), 3)
