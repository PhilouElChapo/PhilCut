"""1.4.219 (Philippe, 27/12 : « on crée la voix, on la passe à Renaissance Small, on écoute, on valide après ») : une voix chantée restaurée sur
ce poste par Smule Renaissance Small (licence MIT, 10 millions de paramètres), converti en ONNX par outils_dev/renaissance_onnx.py. Le modèle
est fait pour le bruit, l'écho, la bande coupée et la saturation ; le son métallique d'une voix convertie n'est pas promis. C'est donc un
curseur de la table de mixage, à zéro au départ ; la voix d'origine n'est jamais remplacée."""
import os

import numpy as np

from .langue import _

CLE = "restaurer_voix"
TAUX, N, PAS = 48000, 4096, 2048
BLOC, JOINT = 16.0, 1.0                                 # secondes


def manquant(params=None):
    from . import packs_ia as P
    if not P.onnx_present():
        return _("Le moteur ONNX de PhilCut est absent : réinstallez PhilCut.")
    if not P.installe(CLE):
        return _("Le modèle « Restaurer une voix chantée » n'est pas encore sur ce poste (environ 45 Mo, gratuit, licence MIT).")
    return None


_session = None


def session(chemin=None, params=None):
    global _session
    if chemin is None:
        from . import packs_ia as P
        chemin = os.path.join(P.dossier_modele(CLE), (P.etat().get(CLE) or {}).get("roles", {}).get("modele", ""))
    if _session is None or _session[0] != chemin:
        import onnxruntime as ort
        from . import packs_ia as P
        o = ort.SessionOptions()
        try:
            o.intra_op_num_threads = P.coeurs(params)
        except Exception:      # noqa: BLE001
            pass
        _session = (chemin, ort.InferenceSession(chemin, o, providers=["CPUExecutionProvider"]))
    return _session[1]


def _fenetre():
    return (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(N) / N)).astype(np.float32)


def spectre(x):
    """(1, fréquences, trames, 2), comme torch.stft centré avec bords en miroir."""
    p = np.pad(x, N // 2, mode="reflect")
    t = np.lib.stride_tricks.sliding_window_view(p, N)[::PAS] * _fenetre()
    S = np.fft.rfft(t, axis=1).T
    return np.stack([S.real, S.imag], axis=-1)[None].astype(np.float32)


def son(X, n):
    S = (X[0, ..., 0] + 1j * X[0, ..., 1]).T
    w = _fenetre()
    f = np.fft.irfft(S, N, axis=1).astype(np.float32) * w
    y, g = np.zeros(PAS * (len(f) - 1) + N, np.float32), np.zeros(PAS * (len(f) - 1) + N, np.float32)
    for i, t in enumerate(f):
        y[i * PAS:i * PAS + N] += t
        g[i * PAS:i * PAS + N] += w * w
    y = (y / np.maximum(g, 1e-8))[N // 2:N // 2 + n]
    return np.pad(y, (0, n - len(y))) if len(y) < n else y


def restaurer(m, progression=None, arret=lambda: False, executer=None):
    """La voix mono à 48 kHz, restaurée ; même longueur, même calage. `executer` : pour les essais."""
    if executer is None:
        s = session()
        nom = s.get_inputs()[0].name
        executer = lambda X: s.run(None, {nom: X})[0]
    c = float(np.abs(m).max(initial=0))
    if c < 1e-4 or len(m) < N:
        return m.copy()
    n, b, j = len(m), int(BLOC * TAUX), int(JOINT * TAUX)
    y, i = np.zeros(n, np.float32), 0
    while i < n:
        if arret():
            raise InterruptedError()
        a, z = max(0, i - j), min(n, i + b)
        if n - z < N:                                    # jamais un dernier bout trop court pour le modèle
            z = n
        x = m[a:z] / c
        r = son(np.asarray(executer(spectre(x)), np.float32), len(x)) * c
        if a < i:
            w = np.linspace(0, 1, i - a, dtype=np.float32)
            y[a:i] = y[a:i] * (1 - w) + r[:i - a] * w
        y[i:z] = r[i - a:]
        i = z
        if progression:
            progression(i / n)
    return y


def restaurer_fichier(entree, sortie, progression=None, arret=lambda: False, executer=None):
    """Un fichier de voix seule → la voix restaurée (FLAC 44,1 kHz), ramenée au même niveau que l'entrée."""
    from . import atelier_son as S, moteur
    x = S.lire_tableau(entree, TAUX).mean(axis=1).astype(np.float32)
    y = restaurer(x, progression, arret, executer)
    r0, r1 = float(np.sqrt(np.mean(x ** 2))), float(np.sqrt(np.mean(y ** 2)))
    y = y * (r0 / r1 if r1 > 1e-9 else 1.0)
    haut = float(np.abs(y).max(initial=0))
    if haut > 0.95:                                      # au même niveau moyen, les pointes dépassaient : saturation (vu sur la voix de Philippe)
        y = y * (0.95 / haut)
    tmp = sortie + ".part.wav"
    S.ecrire_wav(np.stack([y, y], axis=1), tmp, TAUX)
    try:
        moteur.lancer(["-y", "-v", "error", "-i", tmp, "-ar", "44100", sortie])
    finally:
        os.remove(tmp)
    return sortie
