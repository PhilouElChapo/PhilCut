"""1.4.221 (Philippe, 27/12 : « seulement si erreur, ce bouton » ; d'abord la fiche, puis inventé si ça rebloque)."""
import os, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import cv2
import numpy as np
from app import bibliotheque_creations as B, film_motion as F, generateurs_video as GV, refus_images as R
from app.dialogues_refus import DialogueRefus


def png(c=90):
    return cv2.imencode(".png", np.full((360, 640, 3), c, np.uint8))[1].tobytes()


class Refus(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1292-")
        p = mock.patch.object(B, "dossier", lambda p: os.path.join(self.d, "b"))
        p.start()
        self.addCleanup(p.stop)
        self.p = {"clef_gemini": "x"}
        f = {}
        for k, n in enumerate(("planche", "gros_plan1", "gros_plan2", "photo1")):
            f[n] = os.path.join(self.d, n + ".png")
            with open(f[n], "wb") as g:
                g.write(png(40 + 20 * k))
        self.e = B.garder(self.p, "personnage", "Manager", "Femme de 35 ans, cheveux châtains", f,
                          {"mode": "inspire", "accord": True, "tenue": {"id": "t", "en": "light blue shirt, beige trousers"}})
        self.film = {"titre": "Phimax", "dossier": self.d, "taille": [1280, 720], "mes_images": [], "plans": [
            {"titre": "Tarmac", "genre": "filme", "texte": "La Manager marche.", "en": "x", "duree": 8, "images": [], "blender": False}]}

    def plan(self):
        return self.film["plans"][0]

    def test_dabord_sans_les_gros_plans(self):
        b = F.qui(self.p, self.plan())[0]
        self.assertEqual(len(b["gros_plans"]), 2)
        self.plan()["brouillon"] = {"b": {"consigne": "@Image3 is her face", "video": "v"}}
        self.assertEqual(R.sans_gros_plans(self.film, 0, [b], {b["gros_plans"][0]}), 1)
        self.assertEqual(F.qui(self.p, self.plan())[0]["gros_plans"], b["gros_plans"][1:])
        self.assertNotIn(b["gros_plans"][0], [c for _n, c in F.envois(self.p, self.film, 0)])           # ce qui est montré est ce qui part
        self.assertEqual(self.plan()["brouillon"]["b"], {"video": "v"})                                   # le brouillon reste
        self.assertEqual(len(F.qui(self.p, {"texte": "La Manager."})[0]["gros_plans"]), 2)                # les autres plans ne changent pas
        self.assertEqual(len(B.lire(self.p, "personnage", self.e["id"])["fichiers"]), 4)

    def test_puis_visage_invente_sans_photo(self):
        from app import ia
        recu = []

        def avec(params, consigne, images, **k):
            recu.append((consigne, list(images)))
            return png(200)
        b = F.qui(self.p, self.plan())[0]
        with mock.patch.object(ia, "generer_image", lambda p, c, **k: recu.append((c, [])) or png(180)), mock.patch.object(ia, "generer_image_refs", avec), \
                mock.patch("app.sequence_ia._anglais", lambda t, x: t):
            fiche, gros = R.inventer(self.p, b, "Femme inventée")
        self.assertIn("INVENTED", recu[0][0])
        self.assertIn("light blue shirt", recu[0][0])
        miennes = set(self.e["fichiers"].values())
        self.assertFalse(miennes & {i for _c, im in recu for i in im})                                    # ni photo, ni ancienne fiche, ni gros plan
        self.assertEqual(recu[1][1], [fiche])
        avant = {n: open(c, "rb").read() for n, c in self.e["fichiers"].items()}
        self.film["plans"].append(dict(self.plan(), titre="B"))
        R.garder(self.film, 0, b, "Femme inventée", fiche, gros, partout=False)
        x = F.qui(self.p, self.plan())[0]
        self.assertEqual((open(x["fiche"], "rb").read(), len(x["gros_plans"]), x["description"]), (png(180), 1, "Femme inventée"))
        self.assertFalse(miennes & {c for _n, c in F.envois(self.p, self.film, 0)})
        self.assertEqual(F.qui(self.p, self.film["plans"][1])[0]["fiche"], self.e["fichiers"]["planche"])       # décochée : ce plan seulement
        R.garder(self.film, 0, b, "Femme inventée", fiche, gros)
        self.assertEqual(F.qui(self.p, self.film["plans"][1])[0]["description"], "Femme inventée")
        e = B.lire(self.p, "personnage", self.e["id"])                                                    # « la bibliothèque n'est pas touchée »
        self.assertEqual({n: open(c, "rb").read() for n, c in e["fichiers"].items()}, avant)
        self.assertEqual((e["description"], e["donnees"], e["modifie"]), (self.e["description"], self.e["donnees"], self.e["modifie"]))
        self.assertFalse(os.path.exists(os.path.join(self.d, "b", "_corbeille")))
        R.revenir(self.film, 0)
        self.assertEqual(F.qui(self.p, self.plan())[0]["fiche"], self.e["fichiers"]["planche"])

    def test_fenetre(self):
        d = DialogueRefus(None, self.p, self.film, 0)
        self.assertFalse(d.b_fiche.isEnabled() or d.b_invente.isEnabled())
        self.assertIn("600", d.b_fiche.styleSheet())
        for (i, ch), c in d.cases.items():
            c.setChecked("gros_plan" in ch)
        self.assertTrue(d.b_fiche.isEnabled() and d.b_invente.isEnabled())
        d.show()
        app.processEvents()
        d.grab().save(os.environ.get("VUE", os.path.join(self.d, "v.png")))
        with mock.patch.object(R, "inventer", lambda p, b, t, av, arret: (self.e["fichiers"]["planche"],) * 2), mock.patch.object(R, "garder") as g:
            d.inventer()
            fin = time.time() + 5
            while d.tache is not None and time.time() < fin:
                app.processEvents()
                time.sleep(0.01)
            self.assertFalse(g.called)                                                                     # rien n'est gardé sans mon clic
            d.garder(self.e["id"])
            self.assertTrue(g.called and d.change)
        self.plan()["refus"] = 2                                                                            # deuxième refus : l'inventé est conseillé
        d2 = DialogueRefus(None, self.p, self.film, 0)
        self.assertIn("600", d2.b_invente.styleSheet())

    def test_seulement_apres_un_refus(self):
        from app.dialogues_film_motion import DialogueFilmMotion
        from test_garde_fous import _fenetre
        _f, ed = _fenetre()
        self.addCleanup(lambda: setattr(ed.projet, "modifie", False))
        ed.params["clef_fal"] = "a:b"
        film = dict(self.film, texte="x", absents=[])
        d = DialogueFilmMotion(ed, film)
        d._test_oui = True

        def filmer(erreur):
            with mock.patch.object(F, "filmer", side_effect=erreur), mock.patch.object(F, "manque", return_value=""):
                d.faire(0)
                fin = time.time() + 5
                while d.tache is not None and time.time() < fin:
                    app.processEvents()
                    time.sleep(0.01)
        self.assertTrue(d.b_refus.isHidden())
        filmer(GV.ErreurGenerateur("réseau"))
        self.assertTrue(d.b_refus.isHidden())                                                               # une autre erreur : pas de bouton
        filmer(GV.ContenuRefuse("refusé"))
        self.assertFalse(d.b_refus.isHidden())
        self.assertEqual(film["plans"][0]["refus"], 1)
        d._test_refus = lambda x: (x.cases[next(c for c in x.cases if "gros_plan1" in c[1])].setChecked(True), x.sans_gros_plans())
        with mock.patch.object(F, "filmer") as g:
            d.images_refusees()
            self.assertFalse(g.called)                                                                      # rien ne repart tout seul
        self.assertEqual(len(film["plans"][0]["sans"]), 1)
        with mock.patch.object(F, "duree_recue", return_value=None):
            d._fait(0, "")
        self.assertIn("changées", d.b_refus.text())                                                         # accepté : on peut encore revenir
        d._test_refus = lambda x: x.revenir()
        d.images_refusees()
        self.assertTrue(d.b_refus.isHidden())


if __name__ == "__main__":
    unittest.main(exit=False)
    sys.stdout.flush()
    os._exit(0)
