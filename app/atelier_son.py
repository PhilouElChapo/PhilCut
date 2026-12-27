"""Atelier son (1.4.59) : les fonctions de base d'un éditeur de son façon Audacity, brique commune à PhilCut et PhilMusic.

Rien ici ne dépend du montage : un fichier de son, une liste de retouches, un rendu par FFmpeg.

- Non destructif : le fichier d'origine n'est jamais modifié. Les retouches sont une liste (couper, rendre muet, fondus,
  volume d'un passage, courbe de volume, normaliser, réduire le bruit, égaliseur, compresseur, gauche / droite, vitesse,
  hauteur). Le rendu est un nouveau fichier ; à côté de lui, « <rendu>.retouches.json » garde la source et la liste :
  on rouvre le rendu pour changer une retouche, dans PhilCut comme dans PhilMusic.
- Les temps des retouches sont ceux du fichier d'origine (une coupe ne décale pas les retouches déjà faites).
- Ordre du rendu : nettoyage (bruit, égaliseur, compresseur) → volumes (passages, courbe, muets) → coupes → fondus →
  gauche / droite → hauteur et vitesse ; « Normaliser » se fait en deux passes sur le son fini (mesure, puis gain).
"""
import json
import math
import os

from .langue import _

OPERATIONS = {
    "couper": _("Couper"), "muet": _("Rendre muet"), "fondu_entree": _("Fondu d'entrée"), "fondu_sortie": _("Fondu de sortie"),
    "gain": _("Volume du passage"), "courbe": _("Courbe de volume"), "normaliser": _("Normaliser"), "debruiter": _("Réduire le bruit"),
    "egaliseur": _("Egaliseur"), "compresseur": _("Compresseur"), "pan": _("Gauche / droite"), "vitesse": _("Vitesse"),
    "hauteur": _("Hauteur"),
    # 1.4.103 (Philippe, 11/12 22h34 : « faire un peu comme Audacity, rajouter les effets, l'écho, etc. et quelques fonctions
    # de base » ; choix : fonctions de base, effets, nettoyer, socle de PhilMusic)
    "effet": _("Effet"), "inverser": _("Inverser"), "coller": _("Coller"), "silence": _("Insérer un silence"),
}
# Effets d'un passage (ou de tout le son) : nom → (libellé, famille, traîne en secondes). force de 0 à 1.
EFFETS = {
    "echo": (_("Echo"), "effet", 3.0),
    "reverb_salle": (_("Réverbération : salle"), "effet", 1.5),
    "reverb_eglise": (_("Réverbération : église"), "effet", 3.5),
    "reverb_cathedrale": (_("Réverbération : cathédrale"), "effet", 6.0),
    "chorus": (_("Chorus (voix doublée)"), "effet", 0.2),
    "flanger": (_("Flanger"), "effet", 0.1),
    "phaser": (_("Phaser"), "effet", 0.1),
    "tremolo": (_("Trémolo (volume qui ondule)"), "effet", 0.0),
    "vibrato": (_("Vibrato (hauteur qui ondule)"), "effet", 0.0),
    "telephone": (_("Téléphone"), "effet", 0.0),
    "radio": (_("Vieille radio"), "effet", 0.0),
    "robot": (_("Voix de robot"), "effet", 0.1),
    "distorsion": (_("Distorsion"), "effet", 0.0),
    "graves": (_("Graves (moins ← → plus)"), "effet", 0.0),
    "aigus": (_("Aigus (moins ← → plus)"), "effet", 0.0),
    # 1.4.216 (Philippe, 27/12 : « une fonction pour embellir la voix et réparer du mp3 compressé ») : voir embellir.py
    "embellir": (_("Embellir la voix (moins dure, plus claire, sans métallique)"), "nettoyer", 0.0),
    "mp3": (_("Réparer un mp3 compressé (aigu refait)"), "nettoyer", 0.0),
    "declic": (_("Enlever les clics et craquements"), "nettoyer", 0.0),
    "souffle": (_("Enlever le souffle"), "nettoyer", 0.0),
    "saturation": (_("Réparer la saturation"), "nettoyer", 0.0),
    # 1.4.129 (Philippe, 14/12 10h26 : la liste « simple, complexe, IA » du traitement du son)
    "multibande": (_("Compresseur multi-bande (graves, médiums, aigus)"), "effet", 0.0),
    "bruit_ia": (_("Enlever le bruit par IA (voix : rue, clavier, vent)"), "nettoyer", 0.0),
    "voix_studio": (_("Voix plus claire et présente (studio)"), "nettoyer", 0.0),
    "dereverb": (_("Réduire la réverbération (pièce qui résonne)"), "nettoyer", 0.0),
    "bourdonnement": (_("Enlever un bourdonnement électrique (50 / 60 Hz)"), "nettoyer", 0.0),
    "coupe_bande": (_("Atténuer une fréquence précise (sifflement)"), "nettoyer", 0.0),
    "bruit_profil": (_("Enlever le bruit d'après un passage de bruit seul"), "nettoyer", 0.0),
    "limiteur": (_("Limiteur (bloque les pics)"), "nettoyer", 0.0),
    "decalage": (_("Corriger le décalage continu"), "nettoyer", 0.0),
    # 1.4.131 (Philippe, 14/12 13h35 : dé-esseur, porte de bruit)
    "deesser": (_("Adoucir les « s » qui sifflent (dé-esseur)"), "nettoyer", 0.0),
    # 1.4.134 (Philippe, 14/12 15h25 : wah-wah, dosage direct / traité, voix par un vrai modèle d'IA)
    "wahwah": (_("Wah-wah"), "effet", 0.0),
    "ia_cloud": (_("Voix par l'IA cloud"), "ia", 0.0),
    "porte": (_("Porte de bruit (silence entre les phrases)"), "nettoyer", 0.0),
}
FILTRE_REQUIS = {"deesser": "deesser", "porte": "agate", "multibande": "mcompand", "limiteur": "alimiter", "bourdonnement": "bandreject", "coupe_bande": "bandreject"}
CALCULES = ("dereverb", "bruit_profil", "embellir", "mp3")              # calculés par PhilCut (numpy), pas par FFmpeg


def effet_disponible(nom):
    """1.4.129 : l'effet est proposé seulement si le FFmpeg de ce poste connaît son filtre."""
    f = FILTRE_REQUIS.get(nom)
    if not f:
        return True
    from . import moteur
    return moteur.filtre_disponible(f)
TAUX = 48000
BANDES = (60, 250, 1000, 4000, 12000)          # égaliseur : graves, bas médiums, médiums, présence, aigus (Hz)
UNIQUES = ("normaliser", "debruiter", "egaliseur", "compresseur", "pan", "vitesse", "hauteur", "courbe")   # une seule de chaque


# ------------------------------------------------------------------ retouches
def ajouter(retouches, op, **v):
    """Ajoute une retouche (les retouches « uniques » remplacent la précédente du même genre) ; renvoie la liste."""
    if op not in OPERATIONS:
        raise ValueError(op)
    r = [x for x in retouches if not (op in UNIQUES and x["op"] == op)]
    r.append(dict(v, op=op))
    return r


def libelle(x):
    """Une ligne lisible pour la liste des retouches."""
    op = x["op"]
    nom = OPERATIONS.get(op, op)
    if "a" in x and "b" in x:
        nom += f" {_tc(x['a'])} → {_tc(x['b'])}"
    if op == "gain":
        nom += f" : {float(x.get('db', 0)):+.1f} dB"
    elif op == "debruiter":
        nom += f" : {int(x.get('force', 12))}"
    elif op == "egaliseur":
        nom += " : " + " / ".join(f"{float(g):+.0f}" for g in x.get("gains") or [])
    elif op == "compresseur":
        nom += f" : {float(x.get('seuil', -20)):.0f} dB, {float(x.get('ratio', 3)):.1f}:1"
    elif op == "pan":
        nom += f" : {float(x.get('valeur', 0)):+.2f}"
    elif op == "vitesse":
        nom += f" : ×{float(x.get('facteur', 1)):.2f}"
    elif op == "hauteur":
        nom += f" : {float(x.get('demi_tons', 0)):+.1f}"
    elif op == "courbe":
        nom += f" : {len(x.get('points') or [])} point(s)"
    elif op == "normaliser":
        nom += f" : {float(x['lufs']):.0f} LUFS" if x.get("lufs") is not None else f" : {float(x.get('crete', -1)):.0f} dB"
    elif op == "effet":
        nom = EFFETS.get(x.get("nom"), (x.get("nom"),))[0] + (f" {_tc(x['a'])} → {_tc(x['b'])}" if "a" in x else
                                                              " " + _("(tout le son)"))
        if x.get("freq"):
            nom += f" {int(round(float(x['freq'])))} Hz"
        if x.get("nom") == "ia_cloud":
            nom += f" ({x.get('modele', '')})"
        else:
            nom += f" : {int(round(float(x.get('force', 0.5)) * 100))} %"
        if float(x.get("dosage", 1.0)) < 0.999:
            nom += " " + _("(dosage {d} %)", d=int(round(float(x["dosage"]) * 100)))
    elif op == "coller":
        nom = _("Coller {a} → {b} à {t}", a=_tc(x["a"]), b=_tc(x["b"]), t=_tc(x["t"]))
    elif op == "silence":
        nom = _("Silence de {d} s à {t}", d=f"{float(x.get('duree', 1)):.1f}".replace(".", ","), t=_tc(x["t"]))
    return nom


def _tc(t):
    t = max(0.0, float(t))
    m, s = divmod(t, 60)
    return f"{int(m)}:{s:05.2f}".replace(".", ",")


def coupes(retouches):
    """Passages coupés, triés et fusionnés : [(a, b)] en temps d'origine."""
    zs = sorted((float(x["a"]), float(x["b"])) for x in retouches if x["op"] == "couper" and float(x["b"]) > float(x["a"]))
    out = []
    for a, b in zs:
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def duree_apres(retouches, duree):
    """Durée du rendu (coupes et vitesse comprises)."""
    d = max(0.0, duree - sum(b - a for a, b in coupes(retouches)))
    v = next((float(x.get("facteur", 1)) for x in retouches if x["op"] == "vitesse"), 1.0)
    ajout = sum(float(x["b"]) - float(x["a"]) for x in retouches if x["op"] == "coller") + \
        sum(float(x.get("duree", 1)) for x in retouches if x["op"] == "silence")
    return d / max(0.25, v) + ajout


def _db(g):
    return 10 ** (float(g) / 20.0)


def _expr_courbe(points):
    """Expression FFmpeg (gain linéaire selon t) d'une courbe de volume : segments entre points (t, dB)."""
    pts = sorted((float(t), float(g)) for t, g in points)
    if not pts:
        return "1"
    e = f"{_db(pts[-1][1]):.5f}"
    for (t0, g0), (t1, g1) in reversed(list(zip(pts, pts[1:]))):
        a, b = _db(g0), _db(g1)
        seg = f"({a:.5f}+({b - a:.5f})*(t-{t0:.4f})/{max(1e-3, t1 - t0):.4f})"
        e = f"if(lt(t,{t1:.4f}),{seg},{e})"
    return f"if(lt(t,{pts[0][0]:.4f}),{_db(pts[0][1]):.5f},{e})"


def filtres(retouches, duree, rubberband=None):
    """La chaîne de filtres FFmpeg (-af) qui applique les retouches à un son de `duree` secondes."""
    if rubberband is None:
        from . import moteur
        rubberband = moteur.filtre_disponible("rubberband")
    f = ["aresample=48000", "aformat=sample_fmts=fltp:channel_layouts=stereo"]
    par = {x["op"]: x for x in retouches if x["op"] in UNIQUES}
    if "debruiter" in par:
        f.append(f"afftdn=nr={max(1, min(40, int(par['debruiter'].get('force', 12))))}:nf=-30:tn=1")
    if "egaliseur" in par:
        for fr, g in zip(BANDES, par["egaliseur"].get("gains") or []):
            if abs(float(g)) >= 0.1:
                f.append(f"equalizer=f={fr}:t=o:w=1.2:g={float(g):.1f}")
    if "compresseur" in par:
        c = par["compresseur"]
        f.append(f"acompressor=threshold={float(c.get('seuil', -20)):.1f}dB:ratio={max(1.0, float(c.get('ratio', 3))):.2f}"
                 f":attack={max(0.1, min(2000.0, float(c.get('attaque', 10)))):.1f}"
                 f":release={max(1.0, min(9000.0, float(c.get('relache', 150)))):.0f}"
                 f":makeup={max(1.0, float(c.get('gain', 2))):.1f}")
    for x in retouches:
        if x["op"] == "gain":
            f.append(f"volume={_db(x.get('db', 0)):.5f}:enable='between(t,{float(x['a']):.4f},{float(x['b']):.4f})'")
        elif x["op"] == "muet":
            f.append(f"volume=0:enable='between(t,{float(x['a']):.4f},{float(x['b']):.4f})'")
        elif x["op"] in ("fondu_entree", "fondu_sortie") and "a" in x:           # fondu d'un passage
            a, b = float(x["a"]), float(x["b"])
            d = max(0.01, b - a)
            k = f"(t-{a:.4f})/{d:.4f}" if x["op"] == "fondu_entree" else f"({b:.4f}-t)/{d:.4f}"
            f.append(f"volume='{k}':eval=frame:enable='between(t,{a:.4f},{b:.4f})'")
    if "courbe" in par and par["courbe"].get("points"):
        f.append(f"volume='{_expr_courbe(par['courbe']['points'])}':eval=frame")
    cs = coupes(retouches)
    if cs:
        garde = "+".join(f"between(t,{a:.4f},{b:.4f})" for a, b in cs)
        f.append(f"aselect='not({garde})',asetpts=N/SR/TB")
    d = max(0.0, duree - sum(b - a for a, b in cs))
    for x in retouches:                                  # fondus du début et de la fin du son entier
        if x["op"] == "fondu_entree" and "a" not in x:
            f.append(f"afade=t=in:st=0:d={min(d, float(x.get('duree', 1))):.3f}")
        elif x["op"] == "fondu_sortie" and "a" not in x:
            fd = min(d, float(x.get("duree", 1)))
            f.append(f"afade=t=out:st={max(0.0, d - fd):.3f}:d={fd:.3f}")
    if "pan" in par:
        p = max(-1.0, min(1.0, float(par["pan"].get("valeur", 0))))
        g, dr = min(1.0, 1 - p), min(1.0, 1 + p)
        f.append(f"pan=stereo|c0={g:.3f}*c0|c1={dr:.3f}*c1")
    hauteur = float(par["hauteur"].get("demi_tons", 0)) if "hauteur" in par else 0.0
    vit = float(par["vitesse"].get("facteur", 1)) if "vitesse" in par else 1.0
    vit = max(0.25, min(4.0, vit))
    if abs(hauteur) >= 0.05:
        r = 2 ** (hauteur / 12.0)
        if rubberband:
            f.append(f"rubberband=pitch={r:.5f}:formant=preserved")
        else:
            f += [f"asetrate=48000*{r:.5f}", "aresample=48000", f"atempo={1 / r:.5f}"]
    if abs(vit - 1.0) >= 0.005:
        k = vit
        while k > 2.0:                                   # atempo : 0,5 à 2 par étage
            f.append("atempo=2.0")
            k /= 2.0
        while k < 0.5:
            f.append("atempo=0.5")
            k /= 0.5
        f.append(f"atempo={k:.5f}")
    return ",".join(f)


# ------------------------------------------------------------------ 1.4.103 : effets, inverser, coller, silence
NOUVELLES = ("effet", "inverser", "coller", "silence")


def avec_nouvelles(retouches):
    return any(x["op"] in NOUVELLES for x in retouches)


def lire_tableau(fichier, taux=TAUX):
    """Le son en tableau numpy (échantillons, 2) en flottants, à `taux` Hz."""
    import numpy as np
    from . import moteur
    brut = moteur.sortie(["-i", fichier, "-vn", "-ac", "2", "-ar", str(taux), "-f", "f32le", "-"], delai=900)
    x = np.frombuffer(brut, dtype=np.float32)
    return x[: x.size - x.size % 2].reshape(-1, 2).copy()


def _filtrer(x, chaine, taux=TAUX):
    """Un tableau passé dans une chaîne de filtres FFmpeg (par un tuyau, sans fichier)."""
    import subprocess
    import numpy as np
    from . import moteur
    if not x.size:
        return x
    cmd = [moteur.ffmpeg(), "-hide_banner", "-nostdin", "-v", "error", "-f", "f32le", "-ar", str(taux), "-ac", "2", "-i", "pipe:0",
           "-af", chaine, "-f", "f32le", "-ar", str(taux), "-ac", "2", "pipe:1"]
    r = subprocess.run(cmd, input=np.ascontiguousarray(x, dtype=np.float32).tobytes(), capture_output=True, timeout=900,
                       **moteur._sans_console())
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace")[-400:])
    y = np.frombuffer(r.stdout, dtype=np.float32)
    return y[: y.size - y.size % 2].reshape(-1, 2).copy()


def _reverb(x, duree, force, taux=TAUX):
    """Réverbération par convolution avec une réponse de salle synthétique (bruit qui décroît, un peu différent à gauche et à
    droite) ; mélange sec / mouillé selon la force."""
    import numpy as np
    n = max(1, int(duree * taux))
    rng = np.random.default_rng(7)
    t = np.arange(n) / taux
    env = np.exp(-6.9 * t / duree)                        # -60 dB à la fin
    ir = rng.standard_normal((n, 2)).astype(np.float32) * env[:, None]
    ir[: int(0.01 * taux)] *= np.linspace(0, 1, int(0.01 * taux))[:, None]   # pas de clic au départ
    ir /= np.sqrt((ir ** 2).sum(axis=0, keepdims=True)) + 1e-9
    m = x.shape[0] + n - 1
    taille = 1 << (m - 1).bit_length()
    y = np.stack([np.fft.irfft(np.fft.rfft(x[:, c], taille) * np.fft.rfft(ir[:, c], taille), taille)[:m] for c in (0, 1)], 1)
    mouille = 0.15 + 0.55 * force
    return (x.shape[0], (1 - mouille * 0.5) * np.pad(x, ((0, n - 1), (0, 0))) + mouille * y.astype(np.float32))


def _chaine_voix(nom, f):
    from . import export
    if nom == "voix_studio":
        return export.chaine_studio(0.5 + f)
    m = export.modele_rnnoise("parole")
    return f"arnndn=m={m}:mix={0.4 + 0.6 * f:.2f}" if m else f"afftdn=nr={int(10 + 26 * f)}:nf=-35:tn=1"


def chaine_effet(nom, force, freq=None):
    """La chaîne FFmpeg d'un effet (None pour ceux calculés autrement)."""
    f = max(0.0, min(1.0, float(force)))
    if nom in ("bruit_ia", "voix_studio"):
        return _chaine_voix(nom, f)
    if nom == "bourdonnement":                           # le secteur (50 Hz en Europe, 60 Hz ailleurs) et ses harmoniques
        return ",".join(f"bandreject=f={h}:t=q:w={int(18 + 30 * (1 - f))}" for h in (50, 60, 100, 120, 150, 180, 200, 240))
    if nom == "coupe_bande":
        fr = max(20.0, min(20000.0, float(freq or 1000)))
        return ",".join([f"bandreject=f={fr:.0f}:t=q:w={4 + 26 * (1 - f):.1f}"] * (1 + int(f >= 0.5)))
    if nom == "limiteur":
        return f"alimiter=limit={10 ** (-(0.5 + 8 * f) / 20):.3f}:level=false:attack=5:release=60"
    if nom == "decalage":
        return "highpass=f=8:p=2"
    if nom == "deesser":
        return f"deesser=i={0.2 + 0.7 * f:.2f}:m=0.5:f=0.5"
    if nom == "porte":                                   # sous le seuil (de -50 à -26 dB), le son est fortement baissé
        return f"agate=threshold={10 ** ((-50 + 24 * f) / 20):.4f}:ratio=4:range=0.06:attack=5:release=180"
    if nom == "multibande":
        r = 1.5 + 4.5 * f                                # rapport de 1,5:1 à 6:1 au-dessus de -24 dB, par bande
        haut = -24 + 24 / r
        return ("mcompand='" + " | ".join(f"0.005,0.12 6 -90/-90,-24/-24,0/{haut:.1f} {coupe} 0 {gain:.1f}"
                                          for coupe, gain in ((200, 0), (2500, 0), (20000, 0))) + "'"
                + f",volume={10 ** ((24 - 24 / r) * 0.35 / 20):.3f},alimiter=limit=0.95:level=false")
    return {
        "echo": f"aecho=0.8:0.85:{int(180 + 420 * f)}|{int(360 + 840 * f)}:{0.25 + 0.35 * f:.2f}|{0.12 + 0.2 * f:.2f}",
        "chorus": f"chorus=0.6:0.9:45|55|40:{0.25 + 0.3 * f:.2f}|{0.2 + 0.25 * f:.2f}|{0.2 + 0.2 * f:.2f}:0.25|0.4|0.3:2|2.3|1.3",
        "flanger": f"flanger=delay=1:depth={2 + 8 * f:.1f}:regen={int(20 * f)}",
        "phaser": f"aphaser=in_gain=0.6:out_gain=0.8:delay=3:decay={0.3 + 0.5 * f:.2f}:speed={0.3 + 1.2 * f:.2f}",
        "tremolo": f"tremolo=f={3 + 7 * f:.1f}:d={0.3 + 0.6 * f:.2f}",
        "vibrato": f"vibrato=f={4 + 4 * f:.1f}:d={0.15 + 0.6 * f:.2f}",
        "telephone": "highpass=f=300,lowpass=f=3400,acompressor=threshold=-20dB:ratio=4:makeup=2",
        "radio": f"highpass=f=500,lowpass=f=2800,acrusher=bits=8:mix={0.15 + 0.45 * f:.2f}:mode=log,volume=1.4",
        "robot": "afftfilt=real='hypot(re,im)*sin(0)':imag='hypot(re,im)*cos(0)':win_size=512:overlap=0.75",
        "distorsion": f"volume={1 + 14 * f:.2f},asoftclip=type=atan,volume={1 / (1 + 3 * f):.3f}",
        "graves": f"bass=g={(f - 0.5) * 24:.1f}",
        "aigus": f"treble=g={(f - 0.5) * 24:.1f}",
        "declic": "adeclick",
        "souffle": f"afftdn=nr={int(8 + 30 * f)}:nt=w",
        "saturation": "adeclip",
    }.get(nom)


def _par_trames(x, f):
    """Applique f(spectre d'un canal) → spectre, canal par canal (fenêtres de 2048 points, comme la séparation)."""
    import numpy as np
    from .separation import _istft, _stft
    y = np.empty_like(x)
    for c in (0, 1):
        S, fen, lx = _stft(x[:, c])
        y[:, c] = _istft(f(S), fen, lx)
    return y


def dereverberer(x, force=0.5, taux=TAUX):
    """1.4.129 : réverbération tardive réduite sur ce poste. La queue d'une salle est estimée, fréquence par fréquence, par
    l'énergie d'il y a 40 à 60 ms qui décroît ; ce qui en dépasse (la voix directe) est gardé. Résultat honnête sur une voix
    dans une pièce qui résonne ; ne remplace pas une prise de son proche."""
    import numpy as np
    f = max(0.0, min(1.0, float(force)))
    retard = max(2, int(0.05 * taux / 512))

    def un(S):
        m = np.abs(S).astype(np.float32)
        queue = np.zeros_like(m)
        dec = 0.86 + 0.08 * f                             # décroissance de la queue d'une trame à l'autre
        for i in range(retard, m.shape[0]):
            queue[i] = np.maximum(dec * queue[i - 1], m[i - retard])
        g = np.clip(1 - (0.6 + 1.2 * f) * queue / np.maximum(m, 1e-9) * 0.5, 0.12 + 0.3 * (1 - f), 1.0)
        g[1:] = 0.6 * g[1:] + 0.4 * g[:-1]                 # gain lissé : pas de bruit « musical »
        return S * g
    return _par_trames(x, un)


def debruiter_profil(x, bruit, force=0.5):
    """1.4.129 : le bruit mesuré sur un passage de bruit seul (comme le « profil de bruit » d'Audacity) est retiré de `x`."""
    import numpy as np
    from .separation import _stft
    if bruit.shape[0] < 4096:
        raise ValueError(_("Le passage de bruit est trop court : choisissez au moins un quart de seconde de bruit seul."))
    f = max(0.0, min(1.0, float(force)))
    profils = []
    for c in (0, 1):
        m = np.abs(_stft(bruit[:, c])[0])
        profils.append((m.mean(0) + 1.5 * m.std(0)).astype(np.float32))
    canal = iter(profils)

    def un(S):
        n = next(canal)
        m = np.abs(S).astype(np.float32)
        g = np.clip((m - (1.0 + 2.0 * f) * n) / np.maximum(m, 1e-9), 10 ** (-(8 + 28 * f) / 20), 1.0)
        g[1:-1] = (g[:-2] + 2 * g[1:-1] + g[2:]) / 4
        return S * g
    return _par_trames(x, un)


def spectre(fichier, a=None, b=None, taux=24000):
    """1.4.129 : (fréquences en Hz, niveaux en dB) du passage [a, b] ou de tout le son : la répartition des fréquences."""
    import numpy as np
    from .separation import _stft
    x = echantillons(fichier, taux)
    if a is not None and b is not None and b > a:
        x = x[int(a * taux):int(b * taux)]
    if x.size < 4096:
        x = np.pad(x, (0, 4096 - x.size))
    m = np.abs(_stft(x, 4096, 1024)[0]).mean(0)
    return np.fft.rfftfreq(4096, 1.0 / taux), 20 * np.log10(np.maximum(m / 1024.0, 1e-7))


def pics_spectre(freqs, db, n=4, mini=40.0):
    """Les fréquences qui dépassent nettement leurs voisines (bourdonnement, sifflement, résonance), les plus fortes d'abord."""
    import numpy as np
    k = max(8, len(db) // 60)
    fond = np.convolve(np.pad(db, k, mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), mode="valid")
    ecart = db - fond
    trouves = []
    for i in np.argsort(-ecart):
        if ecart[i] < 9 or freqs[i] < mini:
            continue
        if all(abs(freqs[i] - f) > max(30.0, 0.06 * f) for f, _e in trouves):
            trouves.append((float(freqs[i]), float(ecart[i])))
        if len(trouves) >= n:
            break
    return trouves


def spectrogramme(fichier, largeur=900, hauteur=260, a=None, b=None, taux=16000):
    """1.4.129 : l'énergie des fréquences au fil du temps, en image (hauteur × largeur × 3, uint8 RVB) ; graves en bas,
    échelle des fréquences logarithmique de 40 Hz à taux / 2. Un sifflement y trace un trait horizontal."""
    import numpy as np
    from .separation import _stft
    x = echantillons(fichier, taux)
    if a is not None and b is not None and b > a:
        x = x[int(a * taux):int(b * taux)]
    if x.size < 2048:
        x = np.pad(x, (0, 2048 - x.size))
    pas = max(64, int(x.size / max(1, largeur)))
    m = np.abs(_stft(x, 1024, pas)[0])
    db = 20 * np.log10(np.maximum(m, 1e-6))
    db = np.clip((db - (db.max() - 80)) / 80.0, 0, 1)
    fr = np.fft.rfftfreq(1024, 1.0 / taux)
    cibles = np.geomspace(40, taux / 2, hauteur)
    lignes = np.clip(np.searchsorted(fr, cibles), 0, len(fr) - 1)
    cols = np.clip((np.arange(largeur) * db.shape[0] / largeur).astype(int), 0, db.shape[0] - 1)
    v = db[cols][:, lignes].T[::-1]                         # (hauteur, largeur), graves en bas
    img = np.empty((hauteur, largeur, 3), np.uint8)
    img[:, :, 0] = np.clip(v * 3.0, 0, 1) * 255             # du noir au violet, à l'orange puis au jaune clair
    img[:, :, 1] = np.clip(v * 3.0 - 1.0, 0, 1) * 255
    img[:, :, 2] = np.clip(np.where(v < 0.4, v * 2.2, 1.2 - v), 0, 1) * 255
    return img


def frequence_a(y, hauteur, taux=16000):
    """La fréquence (Hz) de la ligne y d'un spectrogramme de `hauteur` lignes."""
    return float(40 * ((taux / 2) / 40) ** (1 - (y + 0.5) / max(1, hauteur)))


def wahwah(x, force=0.5, taux=TAUX, vitesse=None):
    """1.4.134 : une bande de fréquences résonante qui monte et descend (de 450 à 2 200 Hz, une à trois fois par seconde),
    comme la pédale wah-wah ; calculée trame par trame (fenêtres de 2048 points)."""
    import numpy as np
    f = max(0.0, min(1.0, float(force)))
    hz = vitesse or (1.0 + 2.0 * f)
    pas = 512
    freqs = np.fft.rfftfreq(2048, 1.0 / taux).astype(np.float32)
    trame = [0]

    def un(S):
        n = S.shape[0]
        t = (np.arange(n) * pas) / taux
        lfo = 0.5 - 0.5 * np.cos(2 * np.pi * hz * t)
        fc = 450.0 * (2200.0 / 450.0) ** lfo                                   # (n,)
        q = 2.5 + 3.0 * f
        g = 1.0 / (1.0 + (q * (freqs[None, :] / fc[:, None] - fc[:, None] / np.maximum(freqs[None, :], 1.0))) ** 2)
        trame[0] += 1
        return S * (0.25 + 2.4 * g)
    return _par_trames(x, un)


def appliquer_effet(x, nom, force=0.5, a=None, b=None, taux=TAUX, freq=None, profil=None, dosage=1.0, fichier=None):
    """L'effet sur le passage [a, b] (secondes) ou sur tout le son ; la traîne (écho, réverbération) déborde après le passage
    et s'ajoute au son qui suit. Renvoie un nouveau tableau, de même longueur."""
    import numpy as np
    y = x.copy()
    i0 = 0 if a is None else max(0, int(float(a) * taux))
    i1 = y.shape[0] if b is None else min(y.shape[0], int(float(b) * taux))
    if i1 - i0 < 2:
        return y
    traine = EFFETS.get(nom, ("", "", 0.0))[2]
    morceau = y[i0:i1]
    if nom.startswith("reverb_"):
        n, z = _reverb(morceau, traine, force, taux)
    elif nom == "dereverb":
        n, z = morceau.shape[0], dereverberer(morceau, force, taux)
    elif nom in ("embellir", "mp3"):
        from . import embellir as EM
        n, z = morceau.shape[0], EM.sans_plafond((EM.embellir if nom == "embellir" else EM.reparer_mp3)(morceau, taux, force))
    elif nom == "wahwah":
        n, z = morceau.shape[0], wahwah(morceau, force, taux)
    elif nom == "ia_cloud":                               # 1.4.134 : le passage rendu par l'IA cloud (fichier gardé à côté)
        n = morceau.shape[0]
        z = lire_tableau(fichier, taux)[:n] if fichier and os.path.exists(fichier) else morceau.copy()
        if z.shape[0] < n:
            z = np.pad(z, ((0, n - z.shape[0]), (0, 0)))
    elif nom == "bruit_profil":
        if profil:
            bruit = x[int(float(profil[0]) * taux):int(float(profil[1]) * taux)]
        else:                                             # sans passage désigné : la demi-seconde la plus calme du son
            import numpy as _np
            k = taux // 2
            e = _np.add.reduceat(_np.abs(x[:, 0]), _np.arange(0, max(1, x.shape[0] - k), k))
            i = int(_np.argmin(e)) * k
            bruit = x[i:i + k]
        n, z = morceau.shape[0], debruiter_profil(morceau, bruit, force)
    else:
        ch = chaine_effet(nom, force, freq)
        if ch is None:
            raise ValueError(nom)
        pad = int(traine * taux)
        z = _filtrer(np.pad(morceau, ((0, pad), (0, 0))), ch, taux)
        n = morceau.shape[0]
        # 1.4.105 : selon la version de FFmpeg, un filtre peut rendre quelques millisecondes de moins : le passage retouché
        # garde toujours sa longueur exacte (complété par du silence)
        if z.shape[0] < n + pad:
            z = np.pad(z, ((0, n + pad - z.shape[0]), (0, 0)))
    d = max(0.0, min(1.0, float(dosage)))
    if d < 0.999:                                         # 1.4.134 : dosage direct / traité
        sec = np.pad(morceau, ((0, max(0, z.shape[0] - n)), (0, 0)))[:z.shape[0]]
        z = sec + d * (z - sec)
    y[i0:i1] = z[:n]
    reste = z[n:]
    if reste.size and i1 < y.shape[0]:
        k = min(reste.shape[0], y.shape[0] - i1)
        y[i1:i1 + k] += reste[:k]
    return y


def _carte_temps(retouches, duree):
    """Temps d'origine → temps du rendu (coupes et vitesse générale), pour placer ce qui est collé ou inséré."""
    cs = coupes(retouches)
    v = next((float(x.get("facteur", 1)) for x in retouches if x["op"] == "vitesse"), 1.0)
    v = max(0.25, min(4.0, v))

    def carte(t):
        t = min(max(0.0, float(t)), duree)
        enleve = sum(min(b, t) - a for a, b in cs if a < t)
        return max(0.0, t - enleve) / v
    return carte


def rendre_tableau(source, retouches, progression=None):
    """1.4.103 : le rendu avec effets, inversions, collages et silences insérés. Ordre : effets et inversions (temps
    d'origine) → retouches classiques (chaîne FFmpeg, sans « Normaliser ») → collages et silences aux temps du rendu →
    « Normaliser ». Renvoie le tableau (échantillons, 2) à 48 kHz."""
    import numpy as np
    prog = progression or (lambda f: None)
    x = lire_tableau(source)
    duree = x.shape[0] / TAUX
    copie = x.copy()                                  # ce que « Coller » reprend : le son d'origine du passage copié…
    for k, r in enumerate(retouches):
        if r["op"] == "effet":
            x = appliquer_effet(x, r.get("nom"), float(r.get("force", 0.5)), r.get("a"), r.get("b"), freq=r.get("freq"),
                                profil=r.get("profil"), dosage=float(r.get("dosage", 1.0)), fichier=r.get("fichier"))
        elif r["op"] == "inverser":
            i0, i1 = int(float(r["a"]) * TAUX), int(float(r["b"]) * TAUX)
            x[i0:i1] = x[i0:i1][::-1].copy()
        prog(0.5 * (k + 1) / max(1, len(retouches)))
    copie = x                                         # … avec ses effets
    classiques = [r for r in retouches if r["op"] not in NOUVELLES and r["op"] != "normaliser"]
    y = _filtrer(x, filtres(classiques, duree)) if classiques else x
    prog(0.75)
    carte = _carte_temps(retouches, duree)
    poses = []
    for r in retouches:
        if r["op"] == "coller":
            i0, i1 = int(float(r["a"]) * TAUX), int(float(r["b"]) * TAUX)
            poses.append((carte(r["t"]), copie[i0:i1]))
        elif r["op"] == "silence":
            poses.append((carte(r["t"]), np.zeros((int(max(0.0, float(r.get("duree", 1))) * TAUX), 2), np.float32)))
    for t, morceau in sorted(poses, key=lambda p: p[0], reverse=True):     # de la fin vers le début : les temps restent justes
        i = min(y.shape[0], int(t * TAUX))
        y = np.concatenate([y[:i], morceau, y[i:]])
    norm = next((r for r in retouches if r["op"] == "normaliser"), None)
    if norm is not None and y.size and norm.get("lufs") is not None:      # 1.4.131 : volume de diffusion (LUFS), crête ≤ -1 dB
        y = _filtrer(y, f"loudnorm=I={float(norm['lufs']):.1f}:TP=-1.0:LRA=11,aresample={TAUX}")
    elif norm is not None and y.size:
        crete = float(np.max(np.abs(y)))
        if crete > 1e-6:
            y = y * (10 ** (float(norm.get("crete", -1.0)) / 20) / crete)
    prog(1.0)
    return y.astype(np.float32)


def ecrire_wav(y, sortie, taux=TAUX):
    import wave
    import numpy as np
    with wave.open(sortie, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(taux)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())
    return sortie


# ------------------------------------------------------------------ mesures
def pics(fichier, n=2000, debut=0.0, duree=None):
    """Forme d'onde : n paires (min, max) entre -1 et 1, sur le son mélangé en mono (8 000 échantillons par seconde)."""
    import numpy as np
    from . import moteur
    args = ["-ss", f"{debut:.3f}"] + (["-t", f"{duree:.3f}"] if duree else []) + ["-i", fichier, "-vn", "-ac", "1", "-ar", "8000",
                                                                                  "-f", "s16le", "-"]
    brut = moteur.sortie(args, delai=600)
    x = np.frombuffer(brut, dtype=np.int16).astype(np.float32) / 32768.0
    if x.size == 0:
        return [(0.0, 0.0)] * n
    n = max(1, min(n, x.size))
    morceaux = np.array_split(x, n)
    return [(float(m.min()), float(m.max())) for m in morceaux]


def echantillons(fichier, taux=8000):
    """1.4.103 : le son en mono à `taux` Hz (tableau numpy) : l'onde se dessine juste à tous les zooms, en ligne."""
    import numpy as np
    from . import moteur
    brut = moteur.sortie(["-i", fichier, "-vn", "-ac", "1", "-ar", str(taux), "-f", "s16le", "-"], delai=600)
    return np.frombuffer(brut[: len(brut) - len(brut) % 2], dtype=np.int16).astype(np.float32) / 32768.0


def niveaux(fichier, pas=0.05):
    """Niveau (dBFS, de -60 à 0) toutes les `pas` secondes : le vu-mètre suit le son pendant l'écoute."""
    import numpy as np
    from . import moteur
    brut = moteur.sortie(["-i", fichier, "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"], delai=600)
    x = np.frombuffer(brut, dtype=np.int16).astype(np.float32) / 32768.0
    k = max(1, int(8000 * pas))
    out = []
    for i in range(0, x.size, k):
        m = x[i:i + k]
        rms = float(np.sqrt(np.mean(m * m))) if m.size else 0.0
        out.append(max(-60.0, 20 * math.log10(max(rms, 1e-6))))
    return out


def mesurer_crete(fichier):
    """Crête du fichier en dBFS (volumedetect)."""
    from . import moteur
    import re
    import subprocess
    cmd = [moteur.ffmpeg(), "-hide_banner", "-nostdin", "-i", fichier, "-vn", "-af", "volumedetect", "-f", "null", "-"]
    r = subprocess.run(cmd, capture_output=True, timeout=600, **moteur._sans_console())
    m = re.search(r"max_volume:\s*(-?[\d.]+) dB", r.stderr.decode("utf-8", "replace"))
    return float(m.group(1)) if m else 0.0


def normaliser(retouches, fichier=None, crete=-1.0, lufs=None):
    """Ajoute « Normaliser » : au rendu, la crête du son fini est portée au niveau voulu (mesure en deux passes) ;
    1.4.131 : avec `lufs`, c'est le volume perçu qui est porté au niveau de diffusion (-14 YouTube, -16 podcast…)."""
    sans = [x for x in retouches if x["op"] != "normaliser"]
    return ajouter(sans, "normaliser", crete=float(crete)) if lufs is None else ajouter(sans, "normaliser", lufs=float(lufs))


DIFFUSIONS = ((-14.0, _("YouTube, Spotify, réseaux (-14 LUFS)")), (-16.0, _("Podcast (-16 LUFS)")),
              (-23.0, _("Télévision, radio (-23 LUFS)")))


# ------------------------------------------------------------------ 1.4.134 : la voix par un vrai modèle d'IA (fal.ai)
MODELES_VOIX = (("voix_studio_ia", _("Voix studio : bruit retiré, voix nette et présente")),
                ("voix_debruit_ia", _("Bruit de fond retiré (DeepFilterNet 3)")),
                ("voix_hd_ia", _("Voix sourde ou de téléphone rendue claire (fréquences recréées)")))


def prix_voix(role, secondes):
    """Le prix annoncé par fal.ai (décembre 2026) pour `secondes` de son."""
    s = max(0.0, float(secondes))
    if role == "voix_studio_ia":
        return 0.0125 * max(1, math.ceil(s / 60.0))         # à la minute entamée, une minute au moins
    return (0.001 if role == "voix_debruit_ia" else 0.00015) * s


def voix_cloud(params, source, role, a=None, b=None, dossier=None, progression=None, arret=lambda: False):
    """Le passage [a, b] (ou tout le son) envoyé au modèle de voix choisi chez fal.ai ; renvoie le fichier WAV reçu, gardé
    dans `dossier` (la retouche « Voix par l'IA cloud » le relit au rendu, sans nouvel envoi)."""
    import hashlib
    from . import generateurs_video as GV, moteur, registre_ia as REG
    cle = GV.clef(params, "fal")
    if not cle:
        raise RuntimeError(_("Il faut une clef fal.ai : Préférences › IA › Connecter une IA."))
    if dossier is None:
        from .creations import dossier as _d
        dossier = os.path.join(_d(), "son_ia")
    os.makedirs(dossier, exist_ok=True)
    marque = hashlib.sha1(f"{os.path.abspath(source)}|{os.path.getsize(source)}|{role}|{a}|{b}".encode()).hexdigest()[:12]
    sortie = os.path.join(dossier, f"{role}_{marque}.wav")
    if os.path.exists(sortie):
        return sortie
    envoi = os.path.join(dossier, f"envoi_{marque}.wav")
    args = (["-ss", f"{float(a):.3f}", "-t", f"{float(b) - float(a):.3f}"] if a is not None and b is not None else [])
    moteur.lancer(["-y", "-v", "error"] + args + ["-i", source, "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", envoi])
    progression and progression(0.1, _("Envoi du son à fal.ai…"))
    corps = {"audio_url": GV.televerser(cle, envoi)}
    if role == "voix_studio_ia":
        corps.update(output_format="wav", target_lufs=None)   # le niveau reste celui du son (pas de normalisation)
    else:
        corps["audio_format"] = "wav"
    r = GV.demande_fal(cle, REG.modele(role), corps, progression, arret, attente=900.0)
    url = ((r or {}).get("audio") or (r or {}).get("audio_file") or {}).get("url")
    if not url:
        raise RuntimeError(_("Le modèle n'a renvoyé aucun son : {r}", r=str(r)[:200]))
    GV.telecharger(url, sortie + ".part")
    os.replace(sortie + ".part", sortie)
    try:
        os.remove(envoi)
    except OSError:
        pass
    return sortie


def silences(fichier, seuil_db=-40.0, mini=0.7, marge=0.2, taux=8000):
    """1.4.131 : les silences d'au moins `mini` secondes (niveau sous `seuil_db`), en gardant `marge` secondes de respiration
    de chaque côté : liste de (début, fin) à couper."""
    import numpy as np
    x = np.abs(echantillons(fichier, taux))
    pas = taux // 50                                      # fenêtres de 20 ms
    n = x.size // pas
    if n < 2:
        return []
    calme = x[:n * pas].reshape(n, pas).max(axis=1) < 10 ** (seuil_db / 20)
    res, i = [], 0
    while i < n:
        if calme[i]:
            j = i
            while j < n and calme[j]:
                j += 1
            a, b = i * pas / taux + marge, j * pas / taux - marge
            if (j - i) * pas / taux >= mini and b - a >= 0.05:
                res.append((round(a, 3), round(b, 3)))
            i = j
        else:
            i += 1
    return res


def saturations(fichier):
    """1.4.131 : les passages écrêtés (au moins 3 échantillons de suite au maximum) : liste de (début, fin) en secondes,
    regroupés quand ils se suivent à moins d'un dixième de seconde."""
    import numpy as np
    x = np.abs(lire_tableau(fichier)).max(axis=1)
    plein = x >= 0.985
    trois = plein[:-2] & plein[1:-1] & plein[2:]
    idx = np.nonzero(trois)[0]
    res = []
    for i in idx:
        t = i / TAUX
        if res and t - res[-1][1] < 0.1:
            res[-1][1] = t + 3 / TAUX
        else:
            res.append([t, t + 3 / TAUX])
    return [(round(a, 3), round(b, 3)) for a, b in res]


# ------------------------------------------------------------------ rendu, liste gardée à côté
def fichier_liste(rendu):
    return rendu + ".retouches.json"


def lire_liste(fichier):
    """{source, retouches} si ce fichier est un rendu de l'atelier, sinon {source: fichier, retouches: []}."""
    try:
        with open(fichier_liste(fichier), encoding="utf-8") as f:
            d = json.load(f)
        if os.path.exists(d.get("source") or ""):
            return {"source": d["source"], "retouches": list(d.get("retouches") or [])}
    except (OSError, ValueError):
        pass
    return {"source": fichier, "retouches": []}


def rendre(source, retouches, sortie, garder_liste=True, progression=None, arret=lambda: False):
    """Le son retouché, en WAV (ou selon l'extension de `sortie`) ; la liste est gardée à côté. Renvoie `sortie`."""
    from . import moteur
    if avec_nouvelles(retouches):                     # 1.4.103 : effets, inversions, collages, silences
        tmp = sortie + ".part.wav"
        ecrire_wav(rendre_tableau(source, retouches, progression), tmp)
        if sortie.lower().endswith(".wav"):
            os.replace(tmp, sortie)
        else:
            moteur.lancer(["-i", tmp, sortie])
            os.remove(tmp)
        if garder_liste:
            with open(fichier_liste(sortie), "w", encoding="utf-8") as f:
                json.dump({"source": os.path.abspath(source), "retouches": retouches, "logiciel": "PhilFactory atelier son 1"},
                          f, ensure_ascii=False, indent=1)
        return sortie
    duree = float(moteur.sonder(source).get("duree") or 0.0)
    tmp = sortie + ".part" + os.path.splitext(sortie)[1]
    norm = next((x for x in retouches if x["op"] == "normaliser"), None)
    codec = ["-c:a", "pcm_s16le"] if sortie.lower().endswith(".wav") else []
    if norm:                                   # 1re passe : le son retouché en 32 bits flottants, mesuré ; 2e passe : le gain
        brut = sortie + ".brut.wav"
        moteur.lancer(["-i", source, "-vn", "-af", filtres(retouches, duree), "-ar", "48000", "-ac", "2", "-c:a", "pcm_f32le", brut],
                      progression=(lambda f: progression(f * 0.8)) if progression else None,
                      duree=duree_apres(retouches, duree) or None, arret=arret)
        gain = float(norm.get("crete", -1.0)) - mesurer_crete(brut)
        moteur.lancer(["-i", brut, "-af", f"volume={gain:.2f}dB", "-ar", "48000", "-ac", "2"] + codec + [tmp])
        os.remove(brut)
    else:
        moteur.lancer(["-i", source, "-vn", "-af", filtres(retouches, duree), "-ar", "48000", "-ac", "2"] + codec + [tmp],
                      progression=progression, duree=duree_apres(retouches, duree) or None, arret=arret)
    os.replace(tmp, sortie)
    if garder_liste:
        with open(fichier_liste(sortie), "w", encoding="utf-8") as f:
            json.dump({"source": os.path.abspath(source), "retouches": retouches, "logiciel": "PhilFactory atelier son 1"},
                      f, ensure_ascii=False, indent=1)
    return sortie


def nom_rendu(source, dossier=None):
    """« <nom> (retouché).wav » à côté de la source (ou dans `dossier`), sans écraser un rendu d'un autre fichier."""
    base = os.path.splitext(os.path.basename(source))[0]
    base = base.replace(" (retouché)", "")
    d = dossier or os.path.dirname(os.path.abspath(source))
    return os.path.join(d, f"{base} (retouché).wav")
