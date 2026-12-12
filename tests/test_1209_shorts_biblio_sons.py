"""1.4.110 (Philippe, 13/12 00h47-00h54) : style « shorts animés » (dessin animé dans un monde 3D, d'après le skill libre
claude-animated-shorts) ; « Animation / plan fini » dans la bibliothèque, repris d'un projet à l'autre ; les bruitages mêlés
dans le fichier gardé (ils disparaissaient) ; deux personnages ne partagent plus un dessin."""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import bruitages as BR, moteur, motion_libre as ML, motion_pro as MP

P3 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "motion", "philcut3d", "index.js")


class Shorts(unittest.TestCase):
    def test_p3_sait_le_look(self):
        js = open(P3, encoding="utf-8").read()
        for mot in ('o.look === "cartoon"', "class PasseEncre", "Etalonnage", "card(src", "MeshToonMaterial", "golden:", "roll"):
            self.assertIn(mot, js)

    def test_consigne(self):
        a = ML.fiche("un pilote atterrit")
        self.assertEqual(ML.consigne_style(a), "")
        a["style_film"] = "shorts"
        c = ML.consigne_style(a)
        self.assertIn('look: "cartoon"', c)
        self.assertIn("<canvas>", c)                                        # gratuit : personnages dessinés par le code
        a.setdefault("libre", {})["ressources"] = {"images": {"pilote": {"en": "pilot"}}}
        self.assertIn("S.card(IMG.id", ML.consigne_style(a))                 # enrichi : les dessins
        self.assertEqual(ML.consigne_style(a, trois=False), "")
        self.assertIn("S.card(", ML.CONSIGNE_3D_API)

    def test_fenetre(self):
        from app.fenetre import Fenetre
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        dl = f.nouveau_projet("16:9").animation_libre()
        dl.style_film.setCurrentIndex(dl.style_film.findData("shorts_code"))
        self.assertTrue(dl.pro_3d.isChecked())
        self.assertFalse(dl.pro_dessins.isChecked())
        self.assertFalse(dl.pro_videos.isChecked())
        self.assertFalse(dl.pro_guide.isChecked())
        self.assertEqual(dl.moteur_choisi(), "hyperframes")
        self.assertEqual(dl.lire()["style_film"], "shorts")
        dl.style_film.setCurrentIndex(dl.style_film.findData("shorts_riche"))
        self.assertTrue(dl.pro_dessins.isChecked() and dl.pro_videos.isChecked())
        dl.style_film.setCurrentIndex(0)
        self.assertEqual(dl.lire()["style_film"], "")
        dl.close()


class Personnages(unittest.TestCase):
    def test_regle_et_fiche(self):
        self.assertIn("NEVER share one drawing", MP.CONSIGNE_PREPARER)
        prep = {"images": [{"id": "pilote_maxime_body"}, {"id": "pilote_maxime_arm"}, {"id": "copilot_body"}]}
        MP.lier_biblio(prep, [{"id": "pilote_maxime", "nom": "Pilote Maxime", "genre": "personnage", "fiche": "f.png"}])
        self.assertEqual([i.get("nom_biblio") for i in prep["images"]], ["Pilote Maxime", "Pilote Maxime", None])


class Sons(unittest.TestCase):
    def test_bruitages_dans_le_fichier(self):
        d = tempfile.mkdtemp()
        v = commun.video_test(d, "anim.mp4", duree=3, son=False)
        s = BR.melanger(v, [(0.5, "whoosh"), (2.0, "impact"), (1.0, "inconnu")], os.path.join(d, "anim_son.mp4"))
        f = moteur.sonder(s)
        self.assertTrue(f["audio"])
        self.assertAlmostEqual(float(f["duree"]), 3.0, delta=0.2)
        self.assertEqual(BR.melanger(v, [], os.path.join(d, "x.mp4")), v)


class Bibliotheque(unittest.TestCase):
    def test_garder_et_reprendre(self):
        from app.fenetre import Fenetre
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        d = tempfile.mkdtemp()
        v = commun.video_test(d, "phimax.mp4", duree=2, son=False)
        open(v + ".motion.json", "w").write("{}")
        m = ed.projet.ajouter_media(v, moteur.sonder(v))
        e = ed.media_vers_biblio(m["id"], "Phimax Airlines")
        self.assertEqual(e["genre"], "animation")
        self.assertIn("recette", e["fichiers"])
        ed2 = f.nouveau_projet("16:9")                                   # un autre projet
        ed2._test_biblio = "Phimax Airlines"
        m2 = ed2.media_depuis_biblio()
        self.assertEqual(m2["nom"], "Phimax Airlines")
        self.assertTrue(os.path.exists(m2["chemin"]))
        self.assertIn(m2, ed2.projet.medias)

    def test_resultat_garde_avec_les_sons(self):
        from app.fenetre import Fenetre
        from app.dialogues_motion import ResultatAnimation
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        d = tempfile.mkdtemp()
        v = commun.video_test(d, "a.mp4", duree=2, son=False)
        a = ML.fiche("x")
        a["genre"] = "libre"
        a["titre"] = "Essai sons"
        a.setdefault("libre", {})["sons"] = [(0.3, "ding")]
        r = ResultatAnimation(ed, v, a)
        e = r.garder_biblio()
        self.assertTrue(e["fichiers"]["video"])
        self.assertTrue(moteur.sonder(e["fichiers"]["video"])["audio"])     # les bruitages sont dans le fichier
        self.assertTrue(any(x["chemin"].endswith("a_son.mp4") for x in ed.projet.medias))


if __name__ == "__main__":
    unittest.main()
