"""1.4.217 (Philippe, 27/12 : « peaufiner avant de mettre la voix sur la musique », « jouer en direct comme une table de mixage ») : la voix
refaite et la musique restent séparées ; chaque curseur est le volume d'une couche calculée une fois, donc il s'entend tout de suite. Le fichier
enregistré passe par le même calcul que l'écoute. Sans interface, sans IA, sur ce poste."""
import json
import os

import numpy as np

from .langue import _

TAUX = 44100
# clef, libellé, mini, maxi, départ, unité, ce que ça fait
CURSEURS = (
    ("voix", _("Voix"), -12, 12, 0, "dB", _("Le volume de la voix")),
    ("musique", _("Musique"), -12, 12, 0, "dB", _("Le volume de la musique")),
    ("durete", _("Adoucir"), 0, 100, 50, "%", _("Baisse le métallique, le nasillard et les « s » seulement quand ils percent")),
    ("corps", _("Corps"), -12, 12, 3, "dB", _("Le grave de la voix : plus pleine, plus chaude")),
    ("mediums", _("Médiums"), -12, 12, -3, "dB", _("Là où une voix devient nasillarde ou dure : à baisser si elle fatigue l'oreille")),
    ("aigu", _("Aigu"), -12, 12, -4, "dB", _("La brillance : à baisser si la voix perce, à monter si elle est étouffée")),
    ("souffle", _("Souffle"), 0, 100, 0, "%", _("Un peu d'air mêlé à la voix, qui suit ce qu'elle chante")),
    ("vibrato", _("Vibrato"), 0, 100, 0, "%", _("La note ondule légèrement ; au-delà de la moitié, cela s'entend beaucoup")),
    ("restaurer", _("Restaurer"), 0, 100, 0, "%", _("Le dosage de la voix restaurée par l'IA (Renaissance) : à gauche la vôtre, à droite la restaurée")),
    ("echo", _("Echo"), 0, 100, 12, "%", _("Une petite salle autour de la voix, pour la fondre dans la musique")),
)
DEPART = {c[0]: c[4] for c in CURSEURS}                # « bien plus chaude », choisie par Philippe à l'écoute
ORIGINAL = {c[0]: 0 for c in CURSEURS}                 # la voix telle que le moteur l'a rendue
BORNES = {c[0]: (c[2], c[3]) for c in CURSEURS}
VIBRATO_HZ, VIBRATO_MAX = 5.4, 38.0                    # cents
_MARGE = 64


def borner(r):
    out = {}
    for k, (a, b) in BORNES.items():
        try:
            out[k] = max(a, min(b, float((r or {}).get(k, DEPART[k]))))
        except (TypeError, ValueError):
            out[k] = float(DEPART[k])
    return out


def avec_variante(r, ecarts):
    """Les réglages d'une variante (Douce, Chaude…) ajoutés à ceux de la table : ils agissent alors sur le chant lui-même."""
    r, e = dict(r), ecarts or {}
    r["corps"] = r["corps"] + 0.25 * e.get("chaleur", 0)
    r["aigu"] = r["aigu"] + 0.25 * e.get("brillance", 0)
    r["souffle"] = r["souffle"] + 1.2 * max(0, e.get("souffle", 0))
    r["vibrato"] = r["vibrato"] + 1.0 * max(0, e.get("vibrato", 0))
    return borner(r)


def _entier(x):
    return (np.clip(x, -1, 1) * 32767).astype(np.int16)


def _bandes(m):
    """La voix en trois couches (corps, médiums, aigu) dont la somme redonne exactement la voix."""
    from . import embellir as E
    S, fen, lx = E._stft(m)
    F = np.linspace(0, TAUX / 2, S.shape[1])
    lf = np.log2(np.maximum(F, 1))
    bas = np.interp(lf, np.log2([450, 800]), [1, 0]).astype(np.float32)
    haut = np.interp(lf, np.log2([3300, 5200]), [0, 1]).astype(np.float32)
    return [E._istft(S * g, fen, lx) for g in (bas, 1 - bas - haut, haut)]


def _souffle(m):
    """Un bruit d'air qui a l'enveloppe de la voix (de 1 500 à 11 000 Hz)."""
    from . import embellir as E
    S, fen, lx = E._stft(m)
    F = np.linspace(0, TAUX / 2, S.shape[1])
    A = E._lisser_oct(np.abs(S) ** 2, F, 0.8) ** 0.5
    A *= np.interp(np.log2(np.maximum(F, 1)), np.log2([1200, 2500, 8000, 12000]), [0, 1, 0.8, 0]).astype(np.float32)
    rng = np.random.default_rng(5)
    ph = np.exp(2j * np.pi * rng.random(S.shape, dtype=np.float32)).astype(np.complex64)
    y = E._istft(A * ph, fen, lx)
    r, v = float(np.sqrt(np.mean(y ** 2))), float(np.sqrt(np.mean(m ** 2)))
    return y * (0.22 * v / r) if r > 1e-9 else y


def _par_blocs(f, m, progression=None, bloc=40, joint=0.5):
    """f(son mono) → liste de couches, par blocs fondus : la mémoire reste petite sur un long morceau."""
    b, j, n = int(bloc * TAUX), int(joint * TAUX), len(m)
    out, i = None, 0
    while i < n:
        a, z = max(0, i - j), min(n, i + b)
        cs = f(m[a:z])
        if out is None:
            out = [np.zeros(n, np.int16) for _c in cs]
        for o, c in zip(out, cs):
            c = c * 32767
            if a < i:
                w = np.linspace(0, 1, i - a, dtype=np.float32)
                o[a:i] = np.clip(o[a:i] * (1 - w) + c[:i - a] * w, -32768, 32767)
            o[i:z] = np.clip(c[i - a:], -32768, 32767)
        i = z
        if progression:
            progression(i / n)
    return out


class Table:
    """Les couches d'un morceau et leur mélange. mixer(i, n, reglages) donne n échantillons stéréo à partir de l'échantillon i."""

    def __init__(self, voix, musique, progression=None, restauree=None):
        """voix, musique, restauree (la voix passée par renaissance.py, ou None) : tableaux (n, 2) à 44,1 kHz."""
        from . import atelier_son as S, embellir as E
        av = progression or (lambda f, t="": None)
        n = max(len(voix), len(musique))
        m = np.zeros(n, np.float32)
        m[:len(voix)] = voix.mean(axis=1)
        self.n = n
        self.musique = np.zeros((n, 2), np.int16)
        self.musique[:len(musique)] = _entier(musique)

        def couches(x):
            doux = E._embellir(np.stack([x, x], axis=1), TAUX, 1.0)[:, 0]
            r0, r1 = float(np.sqrt(np.mean(x ** 2))), float(np.sqrt(np.mean(doux ** 2)))
            doux = doux * (r0 / r1 if r1 > 1e-9 else 1.0)
            return _bandes(x) + _bandes(doux) + [_souffle(x)]
        self.c = _par_blocs(couches, m, lambda f: av((0.75 if restauree is None else 0.5) * f, _("Les couches de la voix sont préparées…")))
        self.restauree = restauree is not None
        if self.restauree:
            x = np.zeros(n, np.float32)
            x[:min(n, len(restauree))] = restauree[:n].mean(axis=1)
            self.c += _par_blocs(_bandes, x, lambda f: av(0.5 + 0.25 * f, _("Les couches de la voix sont préparées…")))
        av(0.8, _("L'écho est préparé…"))
        k, z = S._reverb(np.stack([m, m], axis=1), 1.1, 1.0, TAUX)
        z = z[:n] - (1 - 0.7 * 0.5) * np.stack([m, m], axis=1)[:n]          # la salle seule, sans la voix directe
        r, v = float(np.sqrt(np.mean(z ** 2))), float(np.sqrt(np.mean(m ** 2)))
        self.salle = _entier(z * (0.8 * v / r) if r > 1e-9 else z)
        av(1.0, "")

    def _voix(self, a, z, r):
        """La voix mono réglée, de a à z (hors du morceau : silence)."""
        y = np.zeros(z - a, np.float32)
        i, j = max(0, a), min(self.n, z)
        if j <= i:
            return y
        d = r["durete"] / 100.0
        q = r["restaurer"] / 100.0 if self.restauree else 0.0
        gains = [10 ** (r[k] / 20) for k in ("corps", "mediums", "aigu")]
        s = y[i - a:j - a]
        for b in range(3):
            if d < 1 and q < 1:
                s += self.c[b][i:j] * np.float32(gains[b] * (1 - d) * (1 - q))
            if d > 0 and q < 1:
                s += self.c[3 + b][i:j] * np.float32(gains[b] * d * (1 - q))
            if q > 0:
                s += self.c[7 + b][i:j] * np.float32(gains[b] * q)
        if r["souffle"] > 0:
            s += self.c[6][i:j] * np.float32(2.2 * r["souffle"] / 100.0)
        return y

    def mixer(self, i, n, r, musique=True):
        n = max(0, min(n, self.n - i))
        if r["vibrato"] > 0:
            t = np.arange(i, i + n)
            prof = VIBRATO_MAX * r["vibrato"] / 100.0 / 1200 * np.log(2) / (2 * np.pi * VIBRATO_HZ) * TAUX
            p = prof * np.sin(2 * np.pi * VIBRATO_HZ / TAUX * t) + _MARGE + np.arange(n)
            v = self._voix(i - _MARGE, i + n + _MARGE + 2, r)
            k = p.astype(np.int64)
            f = (p - k).astype(np.float32)
            a, b, c, e = v[k - 1], v[k], v[k + 1], v[k + 2]                  # interpolation à quatre points : l'aigu ne s'éteint pas
            v = b + 0.5 * f * (c - a + f * (2 * a - 5 * b + 4 * c - e + f * (3 * (b - c) + e - a)))
        else:
            v = self._voix(i, i + n, r)
        y = np.stack([v, v], axis=1)
        if r["echo"] > 0:
            y += self.salle[i:i + n] * np.float32(0.6 * r["echo"] / 100.0)
        y *= np.float32(10 ** (r["voix"] / 20) / 32768.0)
        if musique:
            y += self.musique[i:i + n] * np.float32(10 ** (r["musique"] / 20) / 32768.0)
        return y

    def rendre(self, r, musique=True):
        """Tout le morceau ; baissé juste assez pour ne pas toucher le plafond (rien n'est écrasé)."""
        from .embellir import sans_plafond
        y = np.empty((self.n, 2), np.float32)
        for i in range(0, self.n, 1 << 18):
            b = self.mixer(i, 1 << 18, r, musique)
            y[i:i + len(b)] = b
        return sans_plafond(y, 0.97)


# ------------------------------------------------------------------ fichiers gardés à côté d'un chant (labo_local.pistes_de)
def lire_recette(sortie):
    from . import labo_local as LL
    try:
        with open(os.path.join(os.path.dirname(LL.pistes_de(sortie)["voix"]), "recette.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def ecrire_recette(sortie, **k):
    from . import labo_local as LL
    d = os.path.dirname(LL.pistes_de(sortie)["voix"])
    r = dict(lire_recette(sortie), **k)
    with open(os.path.join(d, "recette.json"), "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False)
    return r


def possible(sortie):
    from . import labo_local as LL
    p = LL.pistes_de(sortie or "")
    return bool(sortie) and os.path.exists(p["voix"]) and os.path.exists(p["musique"])


def ouvrir(sortie, progression=None):
    from . import atelier_son as S, labo_local as LL
    p, f = LL.pistes_de(sortie), restauree_de(sortie)
    r = S.lire_tableau(f, TAUX) if os.path.exists(f) and os.path.getmtime(f) >= os.path.getmtime(p["voix"]) else None      # voix refaite depuis
    return Table(S.lire_tableau(p["voix"], TAUX), S.lire_tableau(p["musique"], TAUX), progression, r)


def restauree_de(sortie):
    from . import labo_local as LL
    return os.path.join(os.path.dirname(LL.pistes_de(sortie)["voix"]), "restauree.flac")


def restaurer(sortie, progression=None, arret=lambda: False, executer=None):
    """La voix de ce chant passée par Renaissance, gardée à côté ; la voix d'origine ne change pas."""
    from . import labo_local as LL, renaissance as R
    f = restauree_de(sortie)
    R.restaurer_fichier(LL.pistes_de(sortie)["voix"], f + ".part.flac", progression, arret, executer)
    os.replace(f + ".part.flac", f)
    return f


def refaire_passage(sortie, a, b, params=None, pas=50, progression=None, arret=lambda: False, convertir=None):
    """Le chant refait seulement de a à b secondes (une autre prise, qualité soignée), fondu dans la voix gardée ; l'ancienne voix reste à côté
    pour revenir en arrière."""
    import shutil
    import tempfile
    from . import atelier_son as S, labo_local as LL, moteur
    p, r = LL.pistes_de(sortie), lire_recette(sortie)
    d = os.path.dirname(p["voix"])
    origine, ref = os.path.join(d, "origine.flac"), os.path.join(d, "reference.wav")
    if not (os.path.exists(origine) and os.path.exists(ref)):
        raise ValueError(_("Ce chant a été fait avant la 1.4.217 : refaites-le une fois pour pouvoir en reprendre un passage."))
    voix = S.lire_tableau(p["voix"], TAUX)
    duree, bord = len(voix) / TAUX, 0.08
    a, b = max(0.0, float(a)), min(duree, float(b))
    if b - a < 0.5:
        raise ValueError(_("Choisissez un passage d'au moins une demi-seconde."))
    a2, b2 = max(0.0, a - 1.5), min(duree, b + 1.5)                # un peu d'élan : le moteur entend ce qui précède
    tmp = tempfile.mkdtemp(prefix="philcut-passage-")
    try:
        src, neuf = os.path.join(tmp, "src.wav"), os.path.join(tmp, "neuf.wav")
        moteur.lancer(["-y", "-v", "error", "-ss", f"{a2:.3f}", "-t", f"{b2 - a2:.3f}", "-i", origine, "-ar", "44100", src])
        modele = r.get("modele") or ""
        (convertir or LL.convertir_voix)(src, ref, neuf, float(r.get("ressemblance", 0.72)), int(r.get("demi_tons", 0)), int(pas),
                                         progression=progression, arret=arret, modele=modele if os.path.exists(modele) else "")
        y = S.lire_tableau(neuf, TAUX)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if arret():
        raise InterruptedError()
    i0, i1, k = int(a * TAUX), int(b * TAUX), int(bord * TAUX)
    dec = int(a2 * TAUX)
    morceau = np.zeros((i1 - i0, 2), np.float32)
    bout = y[i0 - dec:i1 - dec]
    morceau[:len(bout)] = bout
    w = np.ones(i1 - i0, np.float32)
    if a > 0:
        w[:k] = np.linspace(0, 1, k)
    if b < duree:
        w[-k:] = np.linspace(1, 0, k)
    neuve = voix.copy()
    neuve[i0:i1] = voix[i0:i1] * (1 - w[:, None]) + morceau * w[:, None]
    avant = os.path.join(d, "voix_avant.flac")
    shutil.copy2(p["voix"], avant)
    _ecrire_flac(neuve, p["voix"])
    return p["voix"]


def revenir(sortie):
    """La voix d'avant le dernier passage refait ; un second appel remet la nouvelle."""
    from . import labo_local as LL
    v = LL.pistes_de(sortie)["voix"]
    avant = os.path.join(os.path.dirname(v), "voix_avant.flac")
    if not os.path.exists(avant):
        return False
    t = v + ".echange"
    os.replace(v, t)
    os.replace(avant, v)
    os.replace(t, avant)
    os.utime(v)                                          # la voix restaurée était celle de l'autre prise
    return True


def _ecrire_flac(y, chemin):
    from . import atelier_son as S, moteur
    t = chemin + ".part.wav"
    S.ecrire_wav(y, t, TAUX)
    try:
        moteur.lancer(["-y", "-v", "error", "-i", t, chemin])
    finally:
        os.remove(t)
