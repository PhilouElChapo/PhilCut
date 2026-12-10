"""1.4.87 : vignettes — nouveaux styles (élégant, minimal, cinéma, ma charte, chaîne YouTube), liste en étiquette ou fine,
médaillon rond, image refaite par l'IA (fausse IA ici), et la vignette animée en intro."""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import cv2
import numpy as np
from app import vignette as V, vignette_animee as VA

SORTIES = os.environ.get("PHILCUT_VUES")          # un dossier : les images y sont gardées pour les regarder


def scene():
    img = np.zeros((720, 1280, 3), np.uint8)
    img[:] = (120, 95, 70)
    cv2.rectangle(img, (0, 470), (1280, 720), (70, 80, 90), -1)
    cv2.circle(img, (760, 360), 150, (60, 140, 220), -1)
    return img


def recette(kit):
    r = V.nouvelle_recette()
    r.update(kit=kit, titre="On termine le placo", accent_mots="placo", source2_t=1.0)
    r["zones"] = [{"couleur": "rouge", "points": [[0.44, 0.22], [0.75, 0.22], [0.75, 0.78], [0.44, 0.78]]},
                  {"couleur": "bleu", "points": [[0.03, 0.05], [0.42, 0.05], [0.42, 0.36], [0.03, 0.36]]},
                  {"couleur": "jaune", "points": [[0.58, 0.44], [0.62, 0.44], [0.62, 0.50], [0.58, 0.50]]},
                  {"couleur": "vert", "points": [[0.04, 0.48], [0.36, 0.48], [0.36, 0.86], [0.04, 0.86]],
                   "texte": "Couloir OK, Salle de bain OK, Cuisine NON"},
                  {"couleur": "violet", "points": [[0.80, 0.06], [0.97, 0.06], [0.97, 0.36], [0.80, 0.36]]}]
    return r


class Styles(unittest.TestCase):
    def test_chaque_style_se_dessine(self):
        img, img2 = scene(), np.full((720, 1280, 3), (40, 170, 60), np.uint8)
        vues = {}
        for k in ("punchy", "elegant", "minimal", "cinema", "charte", "chaine"):
            q, infos = V.composer(recette(k), img, img2, 1280, 720)
            a = V._depuis_qimage(q)
            vues[k] = a
            self.assertGreater(infos["taille_titre"], 20, k)
            # le médaillon : l'image verte dans son cercle
            self.assertGreater(int(a[150, 1132, 1]), 140, k)
            if SORTIES:
                cv2.imwrite(os.path.join(SORTIES, f"style_{k}.png"), a)
        for k in ("elegant", "minimal", "cinema", "chaine"):
            self.assertGreater(float(np.abs(vues[k].astype(int) - vues["punchy"].astype(int)).mean()), 1.0, k)
        # étiquette blanche de la liste « chaîne » ; pas dans « élégant »
        zone = (slice(360, 600), slice(60, 440))
        self.assertGreater(float((vues["chaine"][zone].min(axis=2) > 235).mean()), 0.2)
        self.assertLess(float((vues["elegant"][zone].min(axis=2) > 235).mean()), 0.1)

    def test_charte(self):
        params = {"charte_active": "x", "chartes": {"x": {"id": "x", "nom": "Moi", "couleurs": {"accent": "#12ab34"},
                                                           "police_titre": "Nunito"}}}
        avant = dict(V.KITS["charte"])
        try:
            V.appliquer_charte(params)
            self.assertEqual(V.KITS["charte"]["accent"].lower(), "#12ab34")
            self.assertEqual(V.KITS["charte"]["police"], "Nunito")
        finally:
            V.KITS["charte"] = avant

    def test_image_par_l_ia(self):
        from app import ia
        vu = {}

        def gem(params, octets, consigne, zones_png=None):
            vu["c"] = consigne
            return cv2.imencode(".png", np.full((360, 640, 3), 99, np.uint8))[1].tobytes()
        with mock.patch.object(ia, "retoucher_image", gem):
            r = V.fond_ia({}, scene(), "gemini")
        self.assertEqual(r.shape, (720, 1280, 3))
        self.assertIn("same scene", vu["c"])
        self.assertIn("No text", vu["c"])


class Animee(unittest.TestCase):
    def test_parties_et_horaire(self):
        pp = VA.parties(recette("elegant"), scene(), scene(), 640, 360)
        noms = [x[0] for x in pp]
        self.assertEqual(noms, ["fond", "titre", "liste", "medaillon", "fleches"])
        t = VA.horaire(noms[1:], 3.0)
        self.assertEqual(len(t), 4)
        self.assertGreaterEqual(t[0], 0.3)
        self.assertLessEqual(t[-1] + VA.DUREE_ENTREE, 3.0 - 0.75)
        self.assertEqual(t, sorted(t))
        # au début : le fond seul (assombri par l'ouverture) ; à la fin : la vignette entière
        fin = VA.image(pp, t, 2.99, 3.0)
        q, _i = V.composer(recette("elegant"), scene(), scene(), 640, 360)
        self.assertLess(float(np.abs(fin.astype(int) - V._depuis_qimage(q).astype(int)).mean()), 2.0)
        milieu = VA.image(pp, t, t[0] + 0.01, 3.0)
        self.assertGreater(float(np.abs(fin.astype(int) - milieu.astype(int)).mean()), 1.0)

    def test_film(self):
        from app import moteur
        d = SORTIES or tempfile.mkdtemp()
        s = VA.fabriquer(recette("chaine"), scene(), scene(), os.path.join(d, "intro.mp4"), 2.0, 640, 360, cadence=15)
        f = moteur.sonder(s)
        self.assertAlmostEqual(f["duree"], 2.0, delta=0.2)
        with self.assertRaises(ValueError):
            VA.fabriquer(dict(V.nouvelle_recette(), zones=[]), scene(), None, os.path.join(d, "vide.mp4"), 2.0, 640, 360)

    def test_fenetre(self):
        from app.dialogues_vignette import DialogueStyles, DialogueVignetteAnimee
        from app.widgets import debordements
        kits = [k for k, v in V.KITS.items() if not v.get("_derive")]
        images = [V.composer(recette(k), scene(), scene(), 320, 180)[0] for k in kits]
        d = DialogueStyles(None, kits, images)
        d.show()
        app.processEvents()
        self.assertEqual(len(d.boutons), len(kits))
        d.boutons[1].click()
        self.assertEqual(d.choix, kits[1])
        d2 = DialogueVignetteAnimee(None, lambda duree, t: "")
        d2.show()
        app.processEvents()
        self.assertEqual(debordements(d2), [])
        d2.close()


if __name__ == "__main__":
    unittest.main()
