"""1.4.192 : trouver les visages d'une image, sans rien installer.

OpenCV 5.1 (celui des exécutables) n'a plus la détection « Haar » : recadrage, analyse des rushs et portraits ne voyaient plus aucun visage,
en silence. Le petit détecteur YuNet (230 Ko, licence MIT) est livré dans catalogue/visages. Un verrou : ces fonctions tournent en tâche."""
import threading

import cv2

_verrou = threading.Lock()
_detecteur = None


def _charger():
    global _detecteur
    if _detecteur is None:
        from .catalogue_ligne import _livre
        import numpy as np
        with open(_livre("visages/yunet.onnx"), "rb") as f:            # lu en Python : OpenCV rate les chemins accentués de Windows
            _detecteur = cv2.FaceDetectorYN.create("onnx", np.frombuffer(f.read(), np.uint8), np.empty(0, np.uint8), (320, 320), 0.6, 0.3, 200)
    return _detecteur


def trouver(img, mini=20, seuil=0.7):
    """[(x, y, l, h)] des visages, du plus grand au plus petit, en pixels de l'image (BGR ou grise)."""
    if img is None or not img.size:
        return []
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    H, L = img.shape[:2]
    k = min(1.0, 960 / max(H, L))
    petit = cv2.resize(img, (max(16, int(L * k)), max(16, int(H * k))), interpolation=cv2.INTER_AREA) if k < 1 else img
    with _verrou:
        d = _charger()
        d.setInputSize((petit.shape[1], petit.shape[0]))
        _ok, res = d.detect(petit)
    out = []
    for r in res if res is not None else []:
        x, y, w, h = (float(v) / k for v in r[:4])
        x0, y0 = max(0, int(x)), max(0, int(y))
        w, h = min(L - x0, int(w)), min(H - y0, int(h))
        if float(r[14]) >= seuil and min(w, h) >= mini:
            out.append((x0, y0, w, h))
    return sorted(out, key=lambda v: -v[2] * v[3])
