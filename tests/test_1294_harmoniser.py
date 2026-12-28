"""1.4.224 (Philippe, 28/12) : harmoniser pour la vidéo ; première image principale, les autres secondaires ; tout réuni, là où il le faut."""
import os, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from PySide6.QtWidgets import QLabel, QPushButton
from app import assistant_creation as A, bibliotheque_creations as B, film_motion as F, harmoniser as H, ia, motion_pro as MP, sequence_ia as Q
from app.dialogues_harmoniser import DialogueHarmoniser
from test_1292_images_refusees import png
from test_1286_tenue_composee import png as img


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1294-")
        p = mock.patch.object(B, "dossier", lambda p: os.path.join(self.d, "b"))
        p.start()
        self.addCleanup(p.stop)
        self.p = {"clef_gemini": "x"}
        self.e = self.fiche("Directrice", ("planche", "gros_plan1", "gros_plan2", "gros_plan3", "image1"))
        self.recu = []

    def fiche(self, nom, roles, genre="personnage", **d):
        f = {}
        for k, r in enumerate(roles):
            f[r] = os.path.join(self.d, f"{nom}_{r}.png")
            with open(f[r], "wb") as g:
                g.write(png(20 + 12 * k + len(nom)))
        return B.garder(self.p, genre, nom, "Femme brune", f, dict({"mode": "reel", "accord": True}, **d))

    def faux(self, params, consigne, images, **k):
        self.recu.append((consigne, list(images), k.get("legendes")))
        return png(100 + 20 * len(self.recu))

    def dessiner(self, e, choix, *a, **k):
        with mock.patch.object(ia, "generer_image_refs", self.faux), mock.patch.object(Q, "_anglais", lambda t, x: t):
            return H.dessiner(self.p, e, choix, *a, **k)


class Vues(Base):
    def test_la_premiere_commande(self):
        f = self.e["fichiers"]
        r = self.dessiner(self.e, [f["gros_plan2"], f["gros_plan1"]], "cheveux châtains")
        self.assertEqual(len(r), 3)
        c, images, dit = self.recu[0]
        self.assertEqual(images, [f["gros_plan2"], f["gros_plan1"], f["planche"]])                 # la fiche donne la tenue
        self.assertIn("MASTER", dit[0])
        self.assertIn("OUTFIT", dit[2])
        self.assertIn("FIRST image wins", c)
        self.assertTrue(all("cheveux châtains" in x[0] for x in self.recu))
        self.assertEqual([x[1][0] for x in self.recu[1:]], [r[0], r[0]])                            # les deux autres partent de la face
        self.assertIn("three-quarter", self.recu[1][0])
        self.assertIn("profile", self.recu[2][0])

    def test_une_seule_a_refaire(self):
        r = self.dessiner(self.e, [self.e["fichiers"]["gros_plan1"]], "", "profile", self.e["fichiers"]["gros_plan3"])
        self.assertEqual((len(r), len(self.recu), self.recu[0][1][0]), (1, 1, self.e["fichiers"]["gros_plan3"]))

    def test_elles_partent_a_la_place_des_autres(self):
        avant = {r: open(p, "rb").read() for r, p in self.e["fichiers"].items()}
        self.assertEqual(H.etat(self.e), "a_faire")
        e = H.garder(self.p, self.e, self.dessiner(self.e, [self.e["fichiers"]["gros_plan1"]]), ["image1", "gros_plan2", "planche"], "douce")
        video = [e["fichiers"][f"gros_plan_video{k}"] for k in (1, 2, 3)]
        self.assertEqual(H.etat(e), "faite")
        self.assertEqual({r: open(e["fichiers"][r], "rb").read() for r in avant}, avant)             # rien n'est perdu
        carte = B.vers_carte(e, {"type": "personne"})
        self.assertEqual(carte["gros_plans"], video)
        self.assertEqual(Q.gros_plans(carte), video)                                                 # le pas à pas et les clips
        self.assertNotIn("gros plans", str(A.change_dans_bibliotheque(self.p, dict(carte))))
        b = MP.bibliotheque_citee(self.p, "La Directrice marche.")[0]
        self.assertEqual((b["gros_plans"], b["video"]), (video, "faite"))
        self.assertEqual([r for _n, r, _p in H.sources(e)][:2], ["image1", "gros_plan2"])            # mon ordre est retenu
        e2 = B.garder(self.p, "personnage", e["nom"], "", None, {"tenue": {"id": "pret:smoking"}}, e["id"])
        self.assertEqual(H.etat(e2), "ancienne")                                                     # la tenue a changé : c'est dit
        e = H.retirer(self.p, e2)
        self.assertEqual(len(H.gros_plans(e["fichiers"])), 3)

    def test_accord(self):
        self.assertFalse(H.accord_manque(self.e))
        self.assertTrue(H.accord_manque(self.fiche("Inconnue", ("image1",), accord=False)))
        self.assertFalse(H.accord_manque(self.fiche("Inventée", ("image1",), mode="invente", accord=False)))

    def test_tenue_et_ses_details(self):
        t = B.garder(self.p, "tenue", "Bal", "robe rouge, collier", {"image_tenue": img(), "image1": img("#00ff00")})
        t = H.garder(self.p, t, self.dessiner(t, [p for _n, _r, p in H.sources(t)]), [])
        self.assertIn("jewellery", self.recu[2][0])
        porte = {"id": "biblio:" + t["id"], "image": t["fichiers"]["image_tenue"], "en": "red dress, necklace"}
        self.assertEqual(H._details_tenue(self.p, porte), [t["fichiers"]["image_tenue"], t["fichiers"]["gros_plan_video3"]])
        self.recu.clear()
        with mock.patch.object(ia, "generer_image_refs", self.faux), mock.patch.object(Q, "_anglais", lambda x, _t: x):
            Q.planche_personnage(Q.nouvelle(), {"nom": "Eva", "description": "une femme", "tenue": porte, "images": []}, self.p)
        self.assertEqual(self.recu[0][1][-1], t["fichiers"]["gros_plan_video3"])                     # le collier de près arrive à la fiche


class Fenetres(Base):
    def attendre(self, d):
        fin = time.time() + 5
        while d.tache is not None and time.time() < fin:
            app.processEvents()
            time.sleep(0.01)

    def test_choisir_dessiner_garder(self):
        d = DialogueHarmoniser(None, self.p, self.e)
        self.assertIn("★", d.liste.item(0).text())
        self.assertIn("secondaire", d.liste.item(1).text())
        self.assertFalse(d.b_garder.isEnabled())
        d.liste.setCurrentRow(2)
        d.principale()
        self.assertEqual(d.choix()[0], self.e["fichiers"]["gros_plan3"])
        self.assertIn("★ Gros plan 3", d.liste.item(0).text())
        self.assertLess(d.minimumSizeHint().height(), 700)
        with mock.patch.object(ia, "generer_image_refs", self.faux), mock.patch.object(Q, "_anglais", lambda t, x: t):
            d.dessiner()
            self.attendre(d)
        self.assertEqual(H.etat(B.lire(self.p, "personnage", self.e["id"])), "a_faire")               # rien n'est gardé sans mon clic
        d.show()
        app.processEvents()
        d.grab().save(os.environ.get("VUE", os.path.join(self.d, "v.png")))
        d.garder()
        self.assertEqual(H.etat(d.entree), "faite")
        self.assertEqual(d.entree["donnees"]["video_ordre"][0], "gros_plan3")
        d = DialogueHarmoniser(None, self.p, d.entree)                                                # rouverte : on reprend où on en était
        self.assertTrue(all(d.images))
        self.assertEqual(d.choix()[0], d.e["fichiers"]["gros_plan3"])

    def test_deja_dessinees_gratuit(self):
        """1.4.225 (Philippe, 28/12) : la Directrice avait déjà son trio (1, 3, 4) ; la brune, deuxième, partait à leur place."""
        d = DialogueHarmoniser(None, self.p, self.e)
        self.assertFalse(d.b_telles.isEnabled())                 # quatre cochées
        from PySide6.QtCore import Qt
        for k in (1, 3):
            d.liste.item(k).setCheckState(Qt.Unchecked)
        self.assertTrue(d.b_telles.isEnabled())
        with mock.patch.object(ia, "generer_image_refs", side_effect=AssertionError("payant")):
            d.b_telles.click()
            d.b_garder.click()
        f = d.entree["fichiers"]
        self.assertEqual([open(p, "rb").read() for p in H.gros_plans(f)], [open(f[r], "rb").read() for r in ("gros_plan1", "gros_plan3")])

    def test_copie_d_envoi_hors_bibliotheque(self):
        from app import generateurs_video as GV
        p = self.e["fichiers"]["gros_plan2"]
        c = GV.assez_grande(p, 5000)
        self.assertTrue(c.endswith("_5000.png") or c != p)
        self.assertNotEqual(os.path.dirname(c), os.path.dirname(p))
        with open(p[:-4] + "_512.png", "wb") as g:
            g.write(png(200))
        self.assertNotIn(p[:-4] + "_512.png", Q.gros_plans({"planche": self.e["fichiers"]["planche"]}))

    def test_la_fiche_dit_ou_on_en_est(self):
        from app.dialogues_bibliotheque_creations import DialogueBibliothequeCreations
        from PySide6.QtWidgets import QWidget
        ed = QWidget()
        ed.params = self.p
        d = DialogueBibliothequeCreations(ed)
        d.remplir(self.e["id"])
        textes = lambda: [w.text() for w in d.findChildren(QLabel) + d.findChildren(QPushButton)]      # noqa: E731
        self.assertTrue(any("○ Vues pour la vidéo" in t for t in textes()))
        self.assertIn("Harmoniser pour la vidéo…", textes())

        def faire(x):
            with mock.patch.object(ia, "generer_image_refs", self.faux), mock.patch.object(Q, "_anglais", lambda t, y: t):
                x.dessiner()
                self.attendre(x)
            x.garder()
        d._test_harmonie = faire
        d.harmoniser()
        self.assertEqual(H.etat(d.courante), "faite")
        d.sans_harmonie()
        self.assertEqual(H.etat(d.courante), "a_faire")


class Film(Base):
    def test_personne_n_est_oublie(self):
        self.fiche("Secrétaire", ("planche", "gros_plan1", "gros_plan2"))
        film = {"titre": "T", "dossier": self.d, "taille": [1280, 720], "mes_images": [], "plans": [
            {"titre": "A", "genre": "filme", "texte": "La Directrice et la Secrétaire marchent.", "en": "x", "duree": 8, "images": [], "blender": True}]}
        plan, images = F.preparer_guide(self.p, film, 0)
        dit = [images[i]["en"] for i in plan["refs"]]
        self.assertFalse(any("close-up" in t for t in dit[:2]))                                       # les deux fiches d'abord
        self.assertIn("Directrice, close-up", dit[2])
        self.assertIn("Secrétaire, close-up", dit[3])
        chemins, _l = MP.references_plan(plan, images, {"max_images": 4}, {})
        self.assertEqual(len(chemins), 4)
        v = os.path.join(self.d, "v.mp4")
        open(v, "wb").close()
        F.garder_brouillon(film, 0, plan, {"video": v, "scene": {"objets": [{"id": "d", "forme": "oeuf"}]}, "consigne": "@Image3"}, images)
        with mock.patch("app.brouillon3d.personnes", return_value=[1]):
            self.assertEqual(F.brouillon_garde(self.p, film, 0)[2].get("consigne"), "@Image3")
            H.garder(self.p, self.e, self.dessiner(self.e, [self.e["fichiers"]["gros_plan1"]]), [])
            self.assertIsNone(F.brouillon_garde(self.p, film, 0)[2].get("consigne"))                  # les images ont changé : réécrite

    def test_bouton_dans_le_film(self):
        from app.dialogues_film_motion import DialogueFilmMotion
        from test_garde_fous import _fenetre
        _f, ed = _fenetre()
        self.addCleanup(lambda: setattr(ed.projet, "modifie", False))
        ed.params.update(self.p)
        film = {"titre": "T", "texte": "x", "absents": [], "dossier": self.d, "taille": [1280, 720], "mes_images": [], "plans": [
            {"titre": "A", "genre": "filme", "texte": "La Directrice marche.", "en": "x", "duree": 8, "images": [], "blender": False}]}
        d = DialogueFilmMotion(ed, film)
        b = [x for x in d.zone_envois.findChildren(QPushButton) if x.text().startswith("Harmoniser")]
        self.assertEqual(len(b), 1)
        d._test_harmonie = lambda x: setattr(x, "entree", H.garder(self.p, x.e, self.dessiner(x.e, [x.e["fichiers"]["gros_plan1"]]), []))
        b[0].click()
        self.assertEqual(len(F.envois(ed.params, film, 0)), 4)
        self.assertIn("trois vues", d.etat.text())


if __name__ == "__main__":
    unittest.main(exit=False)
    sys.stdout.flush()
    os._exit(0)
