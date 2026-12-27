"""Smule Renaissance Small (MIT) → ONNX, comparé au modèle d'origine, puis essayé par app/renaissance.py sur une voix abîmée exprès.
    python outils_dev/renaissance_onnx.py <copie du dépôt> <poids .pt> <sortie .onnx> <dossier de voix d'essai>"""
import glob
import os
import subprocess
import sys
import time

import numpy as np
import torch

depot, poids, sortie, voix = sys.argv[1:5]
sys.path.insert(0, os.path.abspath(depot))
sys.path.insert(1, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from model import Renaissance  # noqa: E402

m = Renaissance()
m.load_state_dict(torch.load(poids, map_location="cpu", weights_only=True))
m.eval().float()
essai = torch.randn(1, 2049, 180, 2)
with torch.no_grad():
    torch.onnx.export(m, (essai,), sortie, input_names=["spectre"], output_names=["restaure"], opset_version=17, dynamo=False,
                      dynamic_axes={"spectre": {2: "trames"}, "restaure": {2: "trames"}})
from app import renaissance as R  # noqa: E402

s = R.session(sortie)
executer = lambda X: s.run(None, {"spectre": X})[0]            # noqa: E731
pire = 0.0
for t in (40, 180, 377):                                      # d'autres longueurs que celle de la conversion
    x = torch.randn(1, 2049, t, 2)
    with torch.no_grad():
        a = m(x).numpy()
    pire = max(pire, float(np.abs(a - executer(x.numpy())).max() / np.abs(a).max()))
print(f"::notice title=Conversion::écart le plus grand avec le modèle d'origine : {pire:.1e}, {os.path.getsize(sortie) / 1e6:.0f} Mo")
assert pire < 2e-3


def lire(f):
    b = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-ac", "1", "-ar", "48000", "-t", "20", "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(b, np.float32).copy()


def ecart(a, b):
    """Distance entre deux spectres (dB), là où la voix est présente."""
    A, B = (20 * np.log10(np.abs(R.spectre(x)[0, ..., 0] + 1j * R.spectre(x)[0, ..., 1]) + 1e-4) for x in (a, b))
    ok = A > A.max() - 60
    return float(np.sqrt(np.mean((A - B)[ok] ** 2)))


def filtre(x, *a):
    b = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ac", "1", "-ar", "48000", "-i", "-", *a, "-f", "f32le", "-"], input=x.tobytes(),
                       capture_output=True).stdout
    y = np.frombuffer(b, np.float32).copy()[:len(x)]
    return np.pad(y, (0, len(x) - len(y)))


def metallique(x):
    """Phases brouillées : le défaut typique d'une voix refaite par un modèle."""
    X = R.spectre(x)
    c = (X[0, ..., 0] + 1j * X[0, ..., 1]) * np.exp(1j * np.random.default_rng(1).uniform(-1.6, 1.6, X.shape[1:3]))
    return R.son(np.stack([c.real, c.imag], axis=-1)[None], len(x))


for f in sorted(glob.glob(os.path.join(voix, "*.wav")))[:4]:
    x = lire(f)
    if len(x) < 48000 * 2:
        continue
    x = x / np.abs(x).max() * 0.7
    for nom, y in (("bande coupée à 7 kHz", filtre(x, "-af", "lowpass=f=7000:p=2,lowpass=f=7000:p=2")), ("écho", filtre(x, "-af", "aecho=0.8:0.8:60|120:0.5|0.3")),
                   ("saturée", np.clip(x * 4, -0.7, 0.7) / 1.6), ("métallique", metallique(x)), ("intacte", x)):
        t0 = time.time()
        z = R.restaurer(y, executer=executer)
        d = time.time() - t0
        k = np.fft.irfft(np.fft.rfft(z, 2 * len(z)) * np.conj(np.fft.rfft(y, 2 * len(y))))
        lag = int(np.argmax(k))
        lag = lag - len(k) if lag > len(k) // 2 else lag
        print(f"::notice title={os.path.basename(f)[:20]} {nom}::distance à la voix propre {ecart(x, y):.1f} → {ecart(x, z):.1f} dB, décalage {lag} "
              f"échantillons, {d / (len(x) / 48000):.2f} s par seconde de son")
