"""1.4.75 (Philippe, 09/12) : avant / après sur l'image avec une barre à glisser, fusion des objets, débruiter (SCUNet ou
OpenCV), harmoniser avec IC-Light « fbc » (sur ce poste), effacer en cloud avec l'ombre et le reflet ; barres de défilement
plus visibles, onglets arrondis, boutons-menus qui s'ouvrent au survol."""
import os
import sys
import tempfile
import textwrap
import unittest
from unittest import mock

import commun
commun.application()
import cv2
import numpy as np
from PySide6.QtCore import QPointF
from app import atelier_image as AI, labo_local as LL

FAUX = textwrap.dedent('''
    import sys, cv2
    a = sys.argv[1:]
    def v(k):
        return a[a.index(k) + 1] if k in a else ""
    assert a[0] == "lumiere" and v("--fond"), a
    im = cv2.imread(v("--image"), cv2.IMREAD_UNCHANGED)
    im[..., :3] = (0, 255, 0)
    cv2.imwrite(v("--sortie"), im)
    print("PHILCUT 1.000 fini", flush=True)
''')


def _scene():
    f = np.zeros((240, 400, 4), np.uint8)
    f[:] = (170, 150, 120, 255)
    return f


def _attendre(dl):
    for t in dl.taches:
        t.wait(20000)
    commun.application().processEvents()
    commun.application().processEvents()


class Atelier(unittest.TestCase):
    def setUp(self):
        from app.dialogues_atelier_image import DialogueAtelierImage
        d = tempfile.mkdtemp()
        self.d = d
        self.src = AI.ecrire(_scene(), os.path.join(d, "s.png"))
        self.dl = DialogueAtelierImage(None, self.src, None, {})

    def tearDown(self):
        self.dl.close()

    def test_avant_apres(self):
        dl = self.dl
        dl._changer(AI.eclairer(dl.img, "gauche", "#ffffff", 0.6, relief=False))
        dl.b_compare.setChecked(True)
        c = dl.toile.compare
        self.assertTrue(c.isVisible())
        self.assertEqual(c.pix.width(), 400)
        c.glisser(QPointF(100, 50))
        self.assertAlmostEqual(c.t, 0.25)
        dl.c_compare.setCurrentIndex(1)
        self.assertEqual(c.mode, "haut")
        c.glisser(QPointF(10, 60))
        self.assertAlmostEqual(c.t, 0.25)
        dl.c_compare.setCurrentIndex(2)
        self.assertTrue(c.montrer_avant)
        c.basculer()
        self.assertFalse(c.montrer_avant)
        img = dl.toile.grab()                     # le dessin ne plante pas
        self.assertFalse(img.isNull())
        dl.b_compare.setChecked(False)
        self.assertFalse(c.isVisible())

    def test_fusionner(self):
        dl = self.dl
        obj = np.zeros((40, 40, 4), np.uint8)
        obj[:] = (0, 0, 255, 255)
        ch = AI.ecrire(obj, os.path.join(self.d, "o.png"))
        dl._nouveau_calque(obj, ch, (200, 120))
        self.assertEqual(len(dl.calques), 1)
        dl.fusionner()
        self.assertEqual(len(dl.calques), 0)
        self.assertGreater(int(dl.img[120, 200, 2]), 200)
        self.assertTrue(dl.b_annuler.isEnabled())

    def test_debruiter_zone(self):
        dl = self.dl
        rng = np.random.default_rng(1)
        bruit = dl.img.copy()
        bruit[:, :, :3] = np.clip(bruit[:, :, :3].astype(int) + rng.integers(-40, 40, bruit[:, :, :3].shape), 0, 255).astype(np.uint8)
        dl._changer(bruit)
        m = np.zeros((240, 400), np.uint8)
        m[:, :200] = 255
        dl.toile.poser_masque(m)
        dl.debruiter()
        _attendre(dl)
        g = dl.img[:, :200, :3].astype(float).std(axis=(0, 1)).mean()
        d = dl.img[:, 200:, :3].astype(float).std(axis=(0, 1)).mean()
        self.assertLess(g, d * 0.6)              # la zone choisie seule est débruitée

    def test_effacer_cloud_avec_ombre(self):
        dl = self.dl
        dl.params["ia_confirmer_cout"] = False
        m = np.zeros((240, 400), np.uint8)
        m[50:100, 50:100] = 255
        dl.toile.poser_masque(m)
        with mock.patch("app.ia.retoucher_image", return_value=AI.png(dl.img)) as r:
            dl.effacer_cloud()
            _attendre(dl)
        self.assertIn("cast shadow", r.call_args[0][2])
        dl.avec_ombre.setChecked(False)
        dl.toile.poser_masque(m)
        with mock.patch("app.ia.retoucher_image", return_value=AI.png(dl.img)) as r:
            dl.effacer_cloud()
            _attendre(dl)
        self.assertNotIn("cast shadow", r.call_args[0][2])

    def test_harmoniser_ic(self):
        dl = self.dl
        script = os.path.join(self.d, "faux.py")
        open(script, "w", encoding="utf-8").write(FAUX)
        obj = np.zeros((40, 40, 4), np.uint8)
        obj[:] = (0, 0, 255, 255)
        dl._nouveau_calque(obj, AI.ecrire(obj, os.path.join(self.d, "o.png")), (200, 120))
        with mock.patch.dict(os.environ, {"PHILCUT_LABO_PYTHON": sys.executable, "PHILCUT_LABO_SCRIPT": script,
                                          "PHILCUT_LABO_MODELES": "iclight_fbc=/x"}), mock.patch.object(LL, "lent", return_value=""):
            dl.harmoniser_ic()
            _attendre(dl)
        self.assertEqual(len(dl.calques), 0)
        px = dl.img[120, 200]
        self.assertGreater(int(px[1]), int(px[2]) + 80)       # l'objet a pris la « lumière » rendue par le moteur


class Fonctions(unittest.TestCase):
    def test_a_completer(self):
        from app import packs_ia as P
        os.environ.pop("PHILCUT_LABO_MODELES", None)
        m = {"fichiers": [{"role": "iclight", "taille": 10}, {"role": "iclight_fbc", "taille": 1_700_000_000}]}
        with mock.patch.object(P, "installe", return_value=True), \
                mock.patch.object(P, "etat", return_value={"lumiere_local": {"roles": {"iclight": "a"}}}), \
                mock.patch.object(P, "modeles", return_value={"lumiere_local": m}):
            self.assertEqual(LL.a_completer("lumiere", "iclight_fbc"), 1_700_000_000)
        with mock.patch.object(P, "installe", return_value=True), \
                mock.patch.object(P, "etat", return_value={"lumiere_local": {"roles": {"iclight_fbc": "b"}}}):
            self.assertEqual(LL.a_completer("lumiere", "iclight_fbc"), 0)

    def test_debruiter_opencv(self):
        rng = np.random.default_rng(2)
        img = np.full((80, 120, 4), 128, np.uint8)
        img[:, :, :3] = np.clip(128 + rng.normal(0, 25, (80, 120, 3)), 0, 255).astype(np.uint8)
        with mock.patch.object(AI, "modele_labo", return_value=None):
            r, meth = AI.debruiter(img, 1.0)
        self.assertEqual(meth, "opencv")
        self.assertLess(r[:, :, :3].astype(float).std(), img[:, :, :3].astype(float).std() * 0.5)
        r2, _m = AI.debruiter(img, 0.0)
        self.assertTrue((r2 == img).all())

    def test_scunet_tuiles(self):
        class S:
            def get_inputs(self):
                return [type("e", (), {"name": "image"})()]

            def get_outputs(self):
                return [type("s", (), {"name": "denoised"})()]

            def run(self, noms, d):
                x = d["image"]
                assert x.shape[2] % 64 == 0 and x.shape[3] % 64 == 0
                return [x]
        a = np.random.default_rng(3).random((700, 1100, 3)).astype(np.float32)
        r = AI._scunet(a, S())
        self.assertLess(float(np.abs(r - a).max()), 1e-5)          # tuiles recollées sans couture

    def test_catalogue(self):
        sys.path.insert(0, os.path.join(commun.RACINE, "outils_dev"))
        import moteur_labo as ML
        import moteurs_creatifs as MC
        self.assertIn("iclight_fbc", [r for r, *_x in ML.MODELES["lumiere_local"]["fichiers"]])
        self.assertIn("debruiter_scunet", MC.MODELES)
        self.assertIn("debruiter_scunet", open(os.path.join(commun.RACINE, "outils_dev", "essai_atelier_image.py"),
                                               encoding="utf-8").read())
        import philcut_labo as PL
        self.assertEqual(PL.main(["autre", "--fond", "x.png"]), 2)

    def test_theme(self):
        from app import theme
        css = theme.feuille(tempfile.mkdtemp(), "sombre")
        self.assertIn("width: 16px", css)
        self.assertIn("border-top-left-radius: 9px", css)


class MenusAuSurvol(unittest.TestCase):
    def test_ouverture(self):
        from PySide6.QtCore import QEvent
        from PySide6.QtWidgets import QMenu, QPushButton, QToolButton
        from app.widgets import installer_menus_au_survol
        s = installer_menus_au_survol(commun.application())
        self.assertIs(s, installer_menus_au_survol(commun.application()))
        b = QPushButton("Ajouter…")
        b.setMenu(QMenu(b))
        self.assertTrue(s._menu_seul(b))
        t = QToolButton()
        t.setMenu(QMenu(t))
        t.setPopupMode(QToolButton.MenuButtonPopup)              # Annuler avec sa liste : pas au survol
        self.assertFalse(s._menu_seul(t))
        s.evenement(b, QEvent(QEvent.Enter))
        self.assertIs(s.bouton, b)
        self.assertTrue(s.minuteur.isActive())
        s.evenement(b, QEvent(QEvent.Leave))
        self.assertIsNone(s.bouton)
        self.assertFalse(s.minuteur.isActive())


if __name__ == "__main__":
    unittest.main()
