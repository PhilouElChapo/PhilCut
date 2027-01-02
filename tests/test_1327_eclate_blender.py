"""1.4.250 (Philippe, 02/01/2027 : « c'est le prompt qui fait générer Blender, tout est inventé », « le nombre de détails devrait être un paramètre ») :
l'éclaté par Blender d'après une phrase ou une photo : pièces vérifiées, éclatement en ordre, tout dans l'image, habillage d'après Blender."""
import math
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]
import commun                                                   # noqa: E402

app_ = commun.application()
from app import blender_scene as BS, eclate_recette as E      # noqa: E402

D = tempfile.mkdtemp(prefix="philcut-t1327-")
BRUT = {"titre": "Hamburger", "fond": "#000000", "pieces": [
    {"id": "Pain Bas", "nom": "pain du bas", "forme": "galette", "dims": [100, 100, 20], "pos": [0, 0, 10], "etage": 0, "couleur": "#b9722f", "matiere": "pain"},
    {"id": "steak", "nom": "steak", "forme": "galette", "dims": [104, 100, 17], "pos": [0, 0, 29], "etage": 1, "couleur": "#4a2618", "matiere": "viande",
     "detail": {"bosses": 99, "code": "import os"}},
    {"id": "cornichon", "nom": "cornichon", "forme": "galette", "dims": [22, 22, 4], "pos": [0, 0, 40], "etage": 2, "couleur": "#6d8a2a", "cercle": {"nombre": 5, "rayon": 27}},
    {"id": "pain_haut", "nom": "pain du dessus", "forme": "dome", "dims": [104, 104, 40], "pos": [0, 0, 62], "etage": 3, "couleur": "zut", "matiere": "inconnue"},
    {"id": "x", "forme": "rm -rf", "etage": 1.5, "pos": [0, 0, 38], "dims": [90, 90, 2]}]}


class Recette(unittest.TestCase):
    def test_nettoyee(self):
        r = E.valider(BRUT)
        self.assertEqual(len(r["pieces"]), 9)                        # 4 + 5 cornichons en cercle
        self.assertTrue(all(p["forme"] in E.FORMES and p["matiere"] in E.MATIERES for p in r["pieces"]))
        steak = next(p for p in r["pieces"] if p["id"] == "steak")
        self.assertEqual(steak["detail"], {"bosses": 1})
        self.assertAlmostEqual(max(p["dims"][0] for p in r["pieces"]), 1.4, delta=0.01)
        self.assertEqual(len({p["id"] for p in r["pieces"]}), 9)
        with self.assertRaises(ValueError):
            E.valider({"pieces": [{"id": "seul"}]})

    def test_toutes_les_formes_existent_dans_blender(self):
        self.assertEqual(set(E.FORMES) - set(BS.FORMES_FINES), {"cylindre", "sphere", "cone", "tore"})
        self.assertEqual(set(E.MATIERES), set(BS.MATIERES) - {"mie"})

    def test_les_etages_ne_se_traversent_pas(self):
        r = E.valider(BRUT)
        fin = E.ecarter(r["pieces"], 1.0)
        haut = -1
        for e in sorted({p["etage"] for p in r["pieces"]}):
            ici = [p for p in r["pieces"] if p["etage"] == e]
            self.assertGreater(min(fin[p["id"]][2] - p["dims"][2] / 2 for p in ici), haut)
            haut = max(fin[p["id"]][2] + p["dims"][2] / 2 for p in ici)

    def test_tout_reste_dans_l_image(self):
        r = E.valider(BRUT)
        for ratio in ((9, 16), (1, 1), (16, 9)):
            sc = E.scene(r, E.taille(ratio, 640), remonter=ratio != (1, 1))
            self.assertLessEqual(sc["camera"]["cles"][-1]["t"], sc["duree"])
            L, H = sc["taille"]
            for cam, rac in zip(sc["camera"]["cles"], sc["objets"][0]["cles"]):
                ox, oy, oz = cam["pos"]
                av = [b - a for a, b in zip(cam["pos"], cam["vise"])]
                n = math.sqrt(sum(x * x for x in av))
                av = [x / n for x in av]
                ht = (0.0, -av[2], av[1])
                for o in sc["objets"][1:]:
                    c = min(o["cles"], key=lambda c: abs(c["t"] - cam["t"]))
                    if abs(c["t"] - cam["t"]) > 0.02:
                        continue
                    x, y, z = E._tourner(c["pos"], rac["rot"][1], rac["rot"][2])
                    v = (x - ox, y - oy, z - oz)
                    p = sum(a * b for a, b in zip(v, av))
                    f = cam["focale"] / 36 * max(L, H)
                    self.assertLess(abs(f * v[0] / p), L / 2 + 1)
                    self.assertLess(abs(f * sum(a * b for a, b in zip(v, ht)) / p), H / 2 + 1)
            fin = sc["objets"][1]["cles"][-1]["pos"]
            self.assertEqual(fin, sc["objets"][1]["cles"][0]["pos"])     # la première pièce ne bouge pas ; l'objet remonté est le même

    def test_le_nombre_de_details_part_a_l_ia(self):
        demandes = []
        with mock.patch("app.ia.demander", lambda p, c, t, **k: demandes.append((c, t, k)) or BRUT):
            E.ecrire({}, "un hamburger", "extreme")
            E.ecrire({}, "", "simple", photo="/x/photo.png")
        self.assertIn("About 75", demandes[0][0])
        self.assertIn("About 10", demandes[1][0])
        self.assertIn("LOOK at it", demandes[1][1])
        self.assertEqual(demandes[1][2]["images"], ["/x/photo.png"])

    def test_habillage(self):
        r, vu = E.valider(BRUT), {}
        self.assertIn("pain du dessus", E.consigne_image(r))
        self.assertNotIn("second image", E.consigne_image(r))
        self.assertIn("second image", E.consigne_image(r, True))
        with mock.patch("app.generateurs_video.restyler_muse", lambda p, v, c, s, refs, *a, **k: vu.update(c=c, refs=refs)):
            E.habiller_video({}, r, "gris.mp4", "habillee.png", "s.mp4", "photo.png")
        self.assertEqual([x[1] for x in vu["refs"]], ["habillee.png", "photo.png"])
        self.assertIn("steak", vu["c"])


class Fenetre(unittest.TestCase):
    def setUp(self):
        from PySide6.QtGui import QColor, QPixmap
        from app.dialogues_eclate import DialogueEclate
        self.im = os.path.join(D, "i.png")
        p = QPixmap(90, 160)
        p.fill(QColor("#333"))
        p.save(self.im)
        self.v1, self.v2 = (os.path.join(D, n) for n in ("v1.mp4", "v2.mp4"))
        for v in (self.v1, self.v2):
            open(v, "wb").close()
        for m in (mock.patch("app.eclate_recette.dossier_eclates", lambda: D), mock.patch("app.blender.trouver", lambda p=None: "/x/blender")):
            m.start()
            self.addCleanup(m.stop)
        self.recus = []
        self.d = DialogueEclate(None, {"clef_fal": "x", "clef_claude": "y"}, mock.Mock(ajouter=self.recus.append))
        self.d._test_oui = self.d._test_sans_lecteur = True
        self.addCleanup(self.d.close)

    def attendre(self):
        t0 = time.time()
        while time.time() - t0 < 15:
            app_.processEvents()
            if self.d.tache is None:
                app_.processEvents()
                return
            time.sleep(0.01)
        self.fail("trop long")

    def test_du_texte_a_la_video_habillee(self):
        d = self.d
        d.show()
        self.assertFalse(d.b_inventer.isEnabled())
        d.t.setPlainText("un hamburger")
        self.assertTrue(d.b_inventer.isEnabled())
        regl, envoyes = [], []

        def images(p, r, g, dos, belles, *a):
            regl.append(g)
            return [(f"n{k}", self.im, {}) for k in range(6 if belles else 2)]

        def habiller(p, r, f, s, photo=None, m="", resolution="1K"):
            envoyes.append(f)
            return self.im
        with mock.patch.object(E, "ecrire", lambda *a: E.valider(BRUT)), mock.patch.object(E, "images", images), \
                mock.patch.object(E, "video", lambda p, r, g, s, b, *a: {"fichier": self.v1, "nu": self.v1, "ouverte": self.im, "donnees": ""}), mock.patch.object(E, "habiller_image", habiller), \
                mock.patch.object(E, "habiller_video", lambda p, r, g, h, s, *a: self.v2):
            d.inventer()
            self.attendre()                                          # les pièces
            self.attendre()                                          # puis l'aperçu, tout seul
            self.assertEqual(len(d.projet["images"]), 2)
            self.assertIn("steak", d.l_pieces.text())
            d.s_ecart.setValue(150)
            d.six_images()
            self.attendre()
            self.assertEqual(regl[-1]["ecart"], 1.5)
            d.video()
            self.attendre()
            self.assertEqual(d.choisi()["genre"], "video")
            d.habiller()
            self.attendre()
        self.assertEqual(len(envoyes), 1)
        self.assertEqual(len(d.projet["videos"]), 2)                 # celle de Blender reste
        d.poser()
        self.assertEqual(self.recus, [self.v2])
        self.assertEqual(E.mes_eclates()[0]["recette"]["titre"], "Hamburger")
        d.reprendre("neuf")
        self.assertIsNone(d.projet["recette"])
        self.assertLessEqual(d.minimumSizeHint().height(), 768)
        self.assertLessEqual(d.minimumSizeHint().width(), 1024)


if __name__ == "__main__":
    unittest.main()
