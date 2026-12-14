"""1.4.130 (Philippe, 14/12 : calques avec opacité, tampon de duplication, batterie / basse / autres séparés)."""
import os, sys, tempfile, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app.fenetre import Fenetre as _F
_F.bienvenue = lambda self, *a, **k: None
import numpy as np
from app import atelier_image as AI


def image():
    img = np.zeros((200, 300, 4), np.uint8)
    img[:, :, 3] = 255
    img[:, :, :3] = (20, 20, 20)
    img[40:80, 40:80, :3] = (0, 0, 250)                            # un carré rouge en haut à gauche
    return img


class Atelier(unittest.TestCase):
    def setUp(self):
        from app.dialogues_atelier_image import DialogueAtelierImage
        self.d = tempfile.mkdtemp(prefix="philcut-t1227-")
        self.dlg = DialogueAtelierImage(None, AI.ecrire(image(), os.path.join(self.d, "a.png")), params={})

    def test_dupliquer_la_zone_et_opacite(self):
        dlg = self.dlg
        dlg.dupliquer_zone()
        self.assertEqual(len(dlg.calques), 0)                      # il faut d'abord une zone
        m = np.zeros((200, 300), np.uint8)
        m[40:80, 40:80] = 255
        dlg.toile.poser_masque(m)
        avant = dlg.img
        dlg.dupliquer_zone()
        self.assertEqual(len(dlg.calques), 1)
        self.assertIs(dlg.img, avant)                              # l'image n'a pas changé
        c = dlg.calques[0]
        c.setPos(200, 140)                                         # la copie posée ailleurs
        dlg.toile.scene_.clearSelection()
        c.setSelected(True)
        dlg.selection_changee()
        self.assertEqual(dlg.s_opacite.value(), 100)
        gardes = []
        dlg.hote.garder = gardes.append
        dlg.s_opacite.setValue(50)
        self.assertAlmostEqual(c.opacite, 0.5)
        self.assertAlmostEqual(c.opacity(), 0.5)
        img, _m = dlg._poser(dlg.img, c)
        self.assertEqual(tuple(int(v) for v in img[60, 60, :3]), (0, 0, 250))          # l'original est toujours là
        r = int(img[140, 200, 2])
        self.assertTrue(110 <= r <= 150, r)                        # la copie à moitié fondue dans le fond sombre
        dlg.s_opacite.setValue(100)
        self.assertEqual(int(dlg._poser(dlg.img, c)[0][140, 200, 2]), 250)
        dlg.s_opacite.setValue(40)
        dlg.memoriser()
        dlg.s_opacite.setValue(100)
        dlg.revenir()
        self.assertAlmostEqual(dlg.calques[0].opacite, 0.4)        # l'opacité fait partie des étapes


class FausseSession:
    class _E:
        name = "mix"
        shape = [1, 2, 343980]

    def get_inputs(self):
        return [self._E()]

    def run(self, _sorties, entrees):
        b = entrees["mix"]
        return [np.stack([b * 0.1, b * 0.2, b * 0.3, b * 0.4], axis=1)]


class Instruments(unittest.TestCase):
    def test_pistes_d_instruments(self):
        from app import separation as S
        anc = (S.manquant, S.session)
        S.manquant = lambda params=None: None
        S.session = lambda chemin=None, params=None: FausseSession()
        try:
            d = tempfile.mkdtemp(prefix="philcut-t1227-")
            src = commun.musique_test(d, "m.mp3", duree=3)
            r = S.separer(src, os.path.join(d, "s"))
            self.assertEqual(sorted(r), ["bruits", "musique", "voix"])
            r = S.separer(src, os.path.join(d, "s"), instruments=True)
            self.assertEqual(sorted(r), ["autres", "basse", "batterie", "bruits", "musique", "voix"])
            bat, bas = S.lire(r["batterie"]), S.lire(r["basse"])
            self.assertAlmostEqual(float(np.abs(bas).mean() / max(1e-9, np.abs(bat).mean())), 2.0, delta=0.2)
        finally:
            S.manquant, S.session = anc

    def test_fenetre(self):
        from app.fenetre import Fenetre
        from app.dialogues_separation import DialogueSeparation
        f = Fenetre([])
        ed = f._editeur_ou_nouveau()
        v = commun.video_test(os.environ["APPDATA"], "sep1227.mp4", duree=3)
        m = ed.projet.ajouter_media(v, {"duree": 3.0})
        c = ed.projet.ajouter_clip(m["id"])
        ed.rafraichir()
        d = DialogueSeparation(ed, c)
        self.assertTrue(d.cases["batterie"].isHidden())
        d.instruments.setChecked(True)
        self.assertFalse(d.cases["batterie"].isHidden())
        self.assertFalse(d.cases["musique"].isChecked())           # pas deux fois la musique
        self.assertTrue(all(d.cases[k].isChecked() for k in ("batterie", "basse", "autres")))
        d.resultat = {k: v for k in ("voix", "musique", "bruits", "batterie", "basse", "autres")}
        self.assertEqual(d.gardees(), ["voix", "bruits", "batterie", "basse", "autres"])
        d.instruments.setChecked(False)
        self.assertTrue(d.cases["musique"].isChecked())
        self.assertEqual(d.gardees(), ["voix", "musique", "bruits"])
        d.resultat = None
        d.close()


if __name__ == "__main__":
    unittest.main()
