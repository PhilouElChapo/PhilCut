"""1.4.216 (Philippe, 27/12 : « créer une fonction pour embellir la voix et réparer du mp3 compressé ») : deux traitements calculés sur ce
poste, gratuits, sans IA.
- embellir : les résonances dures (métallique, nasillard, « s » qui percent) sont baissées seulement quand elles dépassent leur entourage ; la
  voix gagne un peu de corps et d'air ; rien n'est accordé (pas d'autotune), le timbre et l'accent restent.
- reparer_mp3 : l'aigu coupé par la compression est refait d'après l'octave du dessous, à l'enveloppe qui prolonge celle du son. Ce que le mp3 a
  supprimé est perdu : c'est une reconstruction plausible, pas l'original."""
import numpy as np

N, PAS = 2048, 512


def _stft(x):
    from .separation import _stft as s
    S, fen, lx = s(np.asarray(x, dtype=np.float32), N, PAS)
    return S.astype(np.complex64), fen, lx


def _istft(S, fen, lx):
    from .separation import _istft as i
    return i(S, fen, lx, N, PAS)


def _lisser_oct(L, F, largeur):
    """Moyenne glissante le long des fréquences, sur `largeur` octave (tableau trames × fréquences, en dB)."""
    k = np.arange(L.shape[1])
    pas = F[1] - F[0]
    r = 2 ** (largeur / 2)
    a = np.clip(np.floor(F / r / pas).astype(int), 0, k[-1])
    b = np.clip(np.ceil(F * r / pas).astype(int), 0, k[-1]) + 1
    a, b = np.minimum(a, np.maximum(k - 1, 0)), np.maximum(b, np.minimum(k + 2, k[-1] + 1))
    c = np.concatenate([np.zeros((L.shape[0], 1), np.float64), np.cumsum(L, axis=1, dtype=np.float64)], axis=1)
    return ((c[:, b] - c[:, a]) / (b - a)).astype(np.float32)


def _par_blocs(f, x, taux, progression=None, bloc=40.0, joint=0.5):
    """f appliquée par blocs de 40 s fondus l'un dans l'autre : un long morceau ne remplit pas la mémoire."""
    n, b, j = len(x), int(bloc * taux), int(joint * taux)
    if n <= b + 2 * j:
        return f(x)
    y, i = np.zeros_like(x), 0
    while i < n:
        a, z = max(0, i - j), min(n, i + b)
        r = f(x[a:z])
        if a < i:                                                # fondu avec la fin du bloc d'avant
            w = np.linspace(0, 1, i - a, dtype=np.float32)[:, None]
            y[a:i] = y[a:i] * (1 - w) + r[:i - a] * w
        y[i:z] = r[i - a:]
        i = z
        if progression:
            progression(i / n)
    return y


def coupure(x, taux):
    """La fréquence où le son s'arrête net (Hz) : 16 000 pour un mp3 à 128 kbit/s ; 0 s'il monte normalement."""
    n, long_ = len(x), int(60 * taux)
    x = x[(n - long_) // 2:(n + long_) // 2] if n > long_ else x    # une minute au milieu suffit
    m = x.mean(axis=1) if x.ndim == 2 else x
    S = np.abs(_stft(m)[0])
    F = np.linspace(0, taux / 2, S.shape[1])
    e = 10 * np.log10((S ** 2).mean(axis=0) + 1e-12)
    e = np.convolve(e, np.ones(9) / 9, "same")
    pas = max(1, int(700 / (F[1] - F[0])))                      # une chute de plus de 14 dB en 700 Hz, qui ne remonte plus : une coupure
    for i in np.flatnonzero((F > 9000) & (F < 19000)):
        if i + pas < len(e) - 5 and e[i] - e[i + pas] > 14 and e[i + pas:-5].max() < e[i] - 12:
            return float(F[i + pas // 2])
    return 0.0


def reparer_mp3(x, taux, force=0.6, progression=None):
    """L'aigu refait au-dessus de la coupure. Renvoie x inchangé si rien n'est coupé."""
    fc = coupure(x, taux)
    if not fc or force <= 0:
        return x
    return _par_blocs(lambda b: _refaire_aigu(b, taux, force, fc), x, taux, progression)


def _refaire_aigu(x, taux, force, fc):
    y = np.empty_like(x)
    for c in range(x.shape[1]):
        S, fen, lx = _stft(x[:, c])
        nb, pas = S.shape[1], taux / 2 / (S.shape[1] - 1)
        F = np.arange(nb) * pas
        k0 = int((fc - 500) / pas)                              # le haut du son encodé est déjà rongé
        saut = k0 // 2                                          # une octave dessous
        A = np.abs(S)
        L = 20 * np.log10(A.mean(axis=0) + 1e-9)
        g = (F > 5000) & (F < fc - 800)
        pente = np.polyfit(np.log2(F[g]), L[g], 1)
        attendu = np.polyval(np.array([min(pente[0], -9.0), 0.0]), np.log2(np.maximum(F, 1)))
        T = S.copy()
        haut = np.arange(k0, nb)
        src = k0 - saut + (haut - k0) % saut
        niveau = 20 * np.log10(A[:, max(0, k0 - int(1200 / pas)):k0].mean() + 1e-9) + attendu[haut] - attendu[k0]
        ref = 20 * np.log10(A[:, src].mean(axis=0) + 1e-9)
        gain = 10 ** ((niveau - ref) / 20) * np.clip((19500 - F[haut]) / 1500, 0, 1)
        T[:, haut] = S[:, haut] + S[:, src] * (gain * force).astype(np.float32)
        y[:, c] = _istft(T, fen, lx)
    return y


def _adoucir(S, taux, force):
    """Baisse ce qui dépasse de son entourage, trame par trame, de 900 à 10 000 Hz."""
    F = np.linspace(0, taux / 2, S.shape[1])
    L = (20 * np.log10(np.abs(S) + 1e-7)).astype(np.float32)
    P = 10 ** (L / 10)                                           # en puissance : une seule note qui perce compte pour ce qu'elle est
    exces = 10 * np.log10(np.maximum(_lisser_oct(P, F, 0.4), 1e-14) / np.maximum(_lisser_oct(P, F, 2.0), 1e-14))
    bosse = exces.mean(axis=0, keepdims=True)                    # ce qui dépasse tout le temps (nasillard) et ce qui perce d'un coup
    poids = np.interp(np.log2(np.maximum(F, 1)), np.log2([700, 1100, 3500, 5500, 9000, 12000]), [0, 1, 1, 1, 0.9, 0]).astype(np.float32)
    seuil = 3.0 - 1.5 * force
    baisse = np.maximum(exces - seuil, 0) * (0.35 + 0.45 * force) + np.maximum(bosse - 1.0, 0) * 0.5 * force
    baisse = np.minimum(baisse, 3 + 6 * force) * poids
    for i in range(1, baisse.shape[0]):                          # descend vite, remonte en 60 ms : pas de scintillement
        baisse[i] = np.maximum(baisse[i], baisse[i - 1] * 0.82)
    return S * 10 ** (-baisse / 20), float(baisse[:, (F > 1000) & (F < 9000)].mean())


def embellir(x, taux, force=0.5, progression=None, ton=0.0):
    """La voix (ou le morceau) adoucie. force 0 à 1 ; ton : -1 plus chaude (du corps, moins d'aigu), 0 équilibrée, +1 plus claire.
    Même longueur, même niveau perçu."""
    if force <= 0:
        return x
    y = _par_blocs(lambda b: _embellir(b, taux, force, ton), x, taux, progression)
    r0, r1 = float(np.sqrt(np.mean(x ** 2))), float(np.sqrt(np.mean(y ** 2)))
    return (y * (r0 / r1 if r1 > 1e-9 else 1.0)).astype(np.float32)


def _embellir(x, taux, force, ton=0.0):
    F = np.linspace(0, taux / 2, N // 2 + 1)
    lf = np.log2(np.maximum(F, 1))
    # Philippe, 27/12, à l'écoute du premier essai : « un peu fort », « trop dans l'aigu » : presque plus d'air ajouté d'office
    reperes = np.log2([60, 130, 220, 400, 620, 850, 1250, 2000, 3000, 4500, 8000, 12000, 16000])
    couleur = np.interp(lf, reperes, [0, 0.4, 1.0, 0.6, 0, -0.8, -1.2, -1.6, -1.4, -0.4, 0, 0.4, 0.4]) * force * 1.2
    couleur += np.interp(lf, reperes, [0, 1.0, 3.0, 3.2, 1.0, -2.0, -2.6, -1.8, -1.6, -2.0, -2.8, -3.2, -3.2]) * -min(0.0, ton)
    couleur += np.interp(lf, reperes, [0, -0.4, -1.0, -1.4, -0.8, 0, 0, 0.6, 1.4, 1.8, 2.4, 3.0, 3.0]) * max(0.0, ton)
    # le milieu (la voix) est traité en entier, les côtés (la musique autour) à moitié : l'image stéréo ne bouge pas
    m, c = x.mean(axis=1), (x[:, 0] - x[:, 1]) / 2
    out = []
    for y, f in ((m, force), (c, force * 0.5)):
        if float(np.abs(y).max(initial=0)) < 1e-5:
            out.append(y)
            continue
        S, fen, lx = _stft(y)
        S, _b = _adoucir(S, taux, f)
        out.append(_istft(S * (10 ** (couleur * (f / force) / 20)).astype(np.float32), fen, lx))
    return np.stack([out[0] + out[1], out[0] - out[1]], axis=1).astype(np.float32)


def sans_plafond(x, crete=0.89):
    """Le niveau baissé juste assez pour ne plus toucher le plafond : rien n'est écrasé."""
    p = float(np.abs(x).max(initial=0))
    return x * (crete / p) if p > crete else x
