"""1.4.124 (Philippe, 13/12 21h34) : 3e étape des zones de couleur. Sur la partie jaune, les éléments de la vignette arrivent
par-dessus le film qui continue ; la flèche suit la zone jaune (suivi gratuit), le titre reste fixe ; vidéo transparente
posée au-dessus, rien n'est coupé."""
import os, sys, tempfile, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from PySide6.QtWidgets import QApplication
import numpy as np
from app import moteur, vignette as V, vignette_film as VF
from test_zones import _video_motif, _projet


def recette():
    r = V.nouvelle_recette("film")
    r.update(titre="Le motif avance", kit="clean", source_t=0.0, zones=[
        {"couleur": "bleu", "points": [[0.55, 0.05], [0.95, 0.05], [0.95, 0.25], [0.55, 0.25]]},
        {"couleur": "jaune", "points": [[30 / 640, 130 / 360], [120 / 640, 130 / 360], [120 / 640, 220 / 360], [30 / 640, 220 / 360]]}])
    return r


def images(mov, temps, L, H):
    out = []
    for t in temps:
        brut = moteur.sortie(["-ss", str(t), "-i", mov, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgba", "pipe:1"])
        out.append(np.frombuffer(brut, np.uint8).reshape(H, L, 4))
    return out


class SurLeFilm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.mkdtemp()
        cls.video = _video_motif(cls.d)
        cls.p = _projet(cls.video)

    def test_fleche_suit_titre_fixe(self):
        mov = VF.fabriquer(self.p, recette(), 0.0, 2.8, os.path.join(self.d, "anim.mov"))
        f = moteur.sonder(mov)
        self.assertAlmostEqual(float(f["duree"]), 2.8, delta=0.15)
        L, H = VF._taille(self.p)
        a, b = images(mov, (1.2, 2.2), L, H)
        self.assertEqual(a[0, 0, 3], 0)                                   # transparent hors des éléments
        # titre (zone bleue, en haut à droite) : présent et immobile
        za, zb = a[:int(H * 0.22), int(L * 0.55):, 3], b[:int(H * 0.22), int(L * 0.55):, 3]
        self.assertGreater(za.sum(), 1000)
        self.assertLess(abs(int(za.sum()) - int(zb.sum())) / za.sum(), 0.1)
        # flèche / cercle de la zone jaune : se déplace vers la droite avec le motif (120 px/s sur 640)
        def centre_x(im):
            al = im[int(H * 0.3):, :int(L * 0.75), 3].astype(float)
            ys, xs = np.nonzero(al > 60)
            return xs.mean() if len(xs) else None
        ca, cb = centre_x(a), centre_x(b)
        self.assertIsNotNone(ca)
        self.assertGreater(cb - ca, L * 0.08)                             # 1 s plus tard : nettement plus à droite
        # aucun reste de l'image de départ : les pixels à demi transparents sont gris ou noirs (ombre), pas des barres de couleur
        demi = (a[..., 3] > 20) & (a[..., 3] < 200)
        if demi.sum() > 50:
            rgb = a[..., :3][demi].astype(int)
            self.assertLess(np.median(rgb.max(axis=1) - rgb.min(axis=1)), 90)

    def test_sans_partie_jaune(self):
        from app.fenetre import Fenetre
        from app.dialogues_vignette import DialogueVignette
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        dl = DialogueVignette(ed, recette(), usage="image")
        dl.resultat = dl.resultat or object()
        ed.timeline.zone = [None, None]
        self.assertIsNone(dl.animer_sur_film())
        self.assertIn("jaune", dl.etat.text())
        dl.close()


if __name__ == "__main__":
    unittest.main()
