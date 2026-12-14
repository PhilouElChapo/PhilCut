"""1.4.129 — réglages de base d'une image dans l'Atelier image (Philippe, 14/12 : « on a oublié des choses simples »)."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import numpy as np

from tests import commun  # noqa: F401
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
from app import atelier_image as AI
from app import reglages_image as RI


def _image(l=400, h=300):
    img = np.zeros((h, l, 4), np.uint8)
    img[:, :, 3] = 255
    img[:, :, 0] = np.linspace(40, 200, l, dtype=np.uint8)[None, :]
    img[:, :, 1] = 90
    img[:, :, 2] = np.linspace(60, 160, h, dtype=np.uint8)[:, None]
    return img


def test_reglages_tons_et_couleurs():
    img = _image()
    assert RI.appliquer(img, RI.neutre()) is img
    clair = RI.appliquer(img, dict(RI.neutre(), luminosite=40))
    assert clair[:, :, :3].mean() > img[:, :, :3].mean() + 15 and (clair[:, :, 3] == 255).all()
    nb = RI.appliquer(img, dict(RI.neutre(), saturation=-100))
    assert int(np.abs(nb[:, :, 0].astype(int) - nb[:, :, 2].astype(int)).max()) <= 2
    chaud = RI.appliquer(img, dict(RI.neutre(), temperature=60))
    assert chaud[:, :, 2].mean() > img[:, :, 2].mean() and chaud[:, :, 0].mean() < img[:, :, 0].mean()
    m = np.zeros(img.shape[:2], np.uint8)
    m[100:200, 100:200] = 255
    z = RI.appliquer(img, dict(RI.neutre(), luminosite=60), m)
    assert (z[10, 10] == img[10, 10]).all() and z[150, 150, 1] > img[150, 150, 1] + 20
    sombre = (img.astype(np.float32) * 0.4).astype(np.uint8)
    sombre[:, :, 3] = 255
    r = RI.auto(sombre)
    assert r["contraste"] > 0 and RI.appliquer(sombre, r)[:, :, :3].max() > sombre[:, :, :3].max()


def test_forme():
    img = _image()
    assert RI.boite_format((400, 300), 1.0) == (50, 0, 350, 300)
    assert RI.boite_format((400, 300), 1.0, (0, 0)) == (0, 0, 300, 300)
    assert RI.recadrer(img, (50, 0, 350, 300)).shape[:2] == (300, 300)
    assert RI.redimensionner(img, largeur=200).shape[:2] == (150, 200)
    t = RI.tourner(img, 1)
    assert t.shape[:2] == (400, 300) and (t[0, -1] == img[0, 0]).all()
    assert (RI.tourner(RI.tourner(img, 1), -1) == img).all()
    assert (RI.retourner_haut_bas(img)[0] == img[-1]).all()
    d = RI.redresser(img, 5)
    assert d.shape[0] < 300 and d.shape[1] < 400 and (d[:, :, 3] == 255).all()


def test_texte_et_copies():
    t = RI.texte_image("PhiMax", taille=80, couleur="#ffcc00", contour="#000000")
    assert t.shape[2] == 4 and t[:, :, 3].max() == 255 and t[0, 0, 3] == 0
    d = tempfile.mkdtemp(prefix="philcut-t1224-")
    img = _image()
    img[:50, :, 3] = 0
    for ext in (".jpg", ".png", ".webp", ".pdf"):
        f = RI.enregistrer(img, os.path.join(d, "copie" + ext))
        assert os.path.getsize(f) > 200
    assert AI.lire(os.path.join(d, "copie.png"))[0, 0, 3] == 0
    assert tuple(int(x) for x in AI.lire(os.path.join(d, "copie.jpg"))[0, 0, :3]) >= (250, 250, 250)   # fond blanc


def test_onglet_reglages():
    from app.dialogues_atelier_image import DialogueAtelierImage
    d = tempfile.mkdtemp(prefix="philcut-t1224-")
    src = AI.ecrire(_image(), os.path.join(d, "a.png"))
    dlg = DialogueAtelierImage(None, src, params={})
    assert "Réglages" in [dlg.onglets.tabText(k) for k in range(dlg.onglets.count())]
    dlg.s_reglages["luminosite"].setValue(50)
    dlg._apercu_reglages()
    assert dlg.historique == [] and dlg._apercu_actif                      # un aperçu, pas encore une étape
    avant = dlg.img
    dlg.appliquer_reglages()
    assert len(dlg.historique) == 1 and dlg.img[:, :, :3].mean() > avant[:, :, :3].mean()
    assert dlg.s_reglages["luminosite"].value() == 0
    dlg.revenir()
    assert dlg.img is avant
    dlg.c_format.setCurrentIndex(dlg.c_format.findText("1:1"))
    dlg.recadrer()
    assert dlg.img.shape[:2] == (300, 300) and dlg.sp_largeur.value() == 300
    dlg.sp_largeur.setValue(150)
    dlg.changer_taille()
    assert dlg.img.shape[:2] == (150, 150)
    dlg.tourner(1)
    dlg.revenir(), dlg.revenir(), dlg.revenir()
    assert dlg.img.shape[:2] == (300, 400)
    dlg.b_compare.setChecked(True)                                         # avant / après après un recadrage : pas d'erreur
    dlg.recadrer()
    dlg.b_compare.setChecked(False)
    dlg.revenir()
    dlg.e_texte.setText("PhiMax")
    dlg.poser_texte()
    assert len(dlg.calques) == 1
    dlg.tourner(1)                                                         # objets posés : il faut d'abord fusionner
    assert dlg.img.shape[:2] == (300, 400) and "Fusionnez" in dlg.etat.text()
    f = dlg.enregistrer_sous(os.path.join(d, "copie.webp"))
    assert f and os.path.getsize(f) > 100
    dlg.s_reglages["contraste"].setValue(30)                               # réglage visible non appliqué : gardé quand même
    gardes = []
    dlg.hote.garder = gardes.append
    dlg.garder()
    assert gardes and not (AI.lire(gardes[0])[:, :, :3] == dlg.img[:, :, :3]).all()


def test_retouches_toutes_pretes():
    assert AI.consigne_recette("enlève le poteau") == "enlève le poteau"
    for _k, lib, c in AI.RECETTES:
        assert AI.consigne_recette(lib) == c and c.isascii()
    from app.dialogues_atelier_image import DialogueAtelierImage
    d = tempfile.mkdtemp(prefix="philcut-t1224-")
    dlg = DialogueAtelierImage(None, AI.ecrire(_image(), os.path.join(d, "a.png")), params={})
    assert dlg.c_recette.count() == len(AI.RECETTES) + 1
    dlg.c_recette.activated.emit(1)
    assert dlg.phrase.text() == dlg.c_recette.itemText(1)
    recu = []
    dlg._confirmer = lambda *a, **k: True
    AI.retoucher_phrase, vrai = (lambda p, i, m, demande, *a, **k: (recu.append(demande), i)[1]), AI.retoucher_phrase
    try:
        t = dlg.retoucher_phrase()
        for tt in dlg.taches:
            tt.wait(5000)
        app.processEvents()
    finally:
        AI.retoucher_phrase = vrai
    assert recu and recu[0].isascii() and recu[0] == AI.consigne_recette(dlg.c_recette.itemText(1))


if __name__ == "__main__":
    for n, f in sorted(globals().items()):
        if n.startswith("test_"):
            f()
            print("ok", n)
