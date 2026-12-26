"""1.4.210 : la tenue composée dans des listes (WearAct), et la tenue libre (Muse, Grok). Aucun service n'est appelé."""
import json, os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage
from app import bibliotheque_creations as B, calcul_modal as CM, ia, moteur, sequence_ia as Q, tenue_composee as TC, tenue_video as TV

# les deux vêtements des photos de Philippe (26/12) : le pantalon en cuir et la veste de sa compagne
PANTALON = {"piece": "pantalon", "coupe": "droite", "longueur": "longue", "matiere": "cuir", "couleur": "camel", "couleur2": "", "motif": "uni",
            "details": ["couture_genou", "passants", "poches_cavalieres"]}
VESTE = {"piece": "blouson", "coupe": "ajustee", "longueur": "taille", "matiere": "cuir", "couleur": "cognac", "couleur2": "", "motif": "uni",
         "details": ["col_montant", "epaules_matelassees", "fermeture", "poches_zippees"]}


def png(couleur="#a9825a"):
    f = os.path.join(tempfile.mkdtemp(prefix="philcut_tc_"), "t.png")
    im = QImage(300, 400, QImage.Format_RGB32)
    im.fill(QColor(couleur))
    im.save(f)
    return f


def attendre(d):
    t = d.tache
    assert t.wait(60000)
    for _i in range(20):
        app.processEvents()


class Listes(unittest.TestCase):
    def test_tout_vient_des_listes(self):
        c = TC.nettoyer({"pour": "f", "pieces": [dict(PANTALON, couleur="transparent", details=["couture_genou", "nu", "lacets"]),
                                                {"piece": "maillot"}, {"piece": ["jupe"]}, "robe", dict(VESTE, texte="libre")]})
        self.assertEqual([p["piece"] for p in c["pieces"]], ["pantalon", "blouson"])
        self.assertEqual((c["pieces"][0]["couleur"], c["pieces"][0]["details"]), ("", ["couture_genou"]))
        self.assertNotIn("texte", c["pieces"][1])
        self.assertEqual(TC.nettoyer({"pour": "h", "pieces": [{"piece": "jupe"}]})["pieces"], [])
        for x in (None, [], {"pieces": "x"}, {"pieces": [{"piece": "robe", "details": "x", "couleur": []}]}):
            TC.nettoyer(x)
        for f, _n in TC.FAMILLES:
            self.assertTrue(TC.pieces("f", f))
        self.assertGreater(len(TC.pieces("h", "chaussures")), 6)

    def test_les_vetements_des_photos_se_disent(self):
        en = TC.anglais({"pour": "f", "pieces": [PANTALON, VESTE]})
        for mot in ("women's straight-cut camel tan smooth leather trousers", "seam across each knee", "cognac brown", "stand-up collar",
                    "quilted shoulder", "zip"):
            self.assertIn(mot, en)

    def test_lire_ne_laisse_passer_que_les_listes(self):
        vu = {}

        def faux(params, consignes, texte, images=None, json_attendu=False, max_jetons=0):
            vu.update(texte=texte, images=images)
            return {"pour": "f", "pieces": [dict(VESTE), {"piece": "bikini"}], "hors_listes": ["logo au dos"]}
        with mock.patch.object(ia, "demander", faux):
            c, hors = TC.lire({}, "plus court", "photo.jpg", {"pour": "f", "pieces": [VESTE]})
        self.assertEqual(c["pieces"], [VESTE])
        self.assertEqual(hors, ["logo au dos"])
        self.assertIn("Composition actuelle", vu["texte"])
        self.assertEqual(vu["images"], ["photo.jpg"])

    def test_seul_le_texte_des_listes_est_dessine(self):
        vu = {}
        with mock.patch.object(ia, "generer_image", lambda p, c: (vu.update(c=c), open(png(), "rb").read())[1]):
            f = TC.dessiner({}, {"pour": "f", "pieces": [dict(PANTALON, note="phrase libre")]})
        self.assertTrue(os.path.exists(f))
        self.assertNotIn("phrase libre", vu["c"])
        with self.assertRaises(ValueError):
            TC.dessiner({}, {"pour": "f", "pieces": []})


class WearAct(unittest.TestCase):
    def _fabriquer(self, t):
        vu = {}
        d = tempfile.mkdtemp(prefix="philcut_tc_")
        src = os.path.join(d, "p.mp4")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=640x360:d=1:r=25", "-pix_fmt", "yuv420p", src])
        with mock.patch.object(CM, "wearact_video", lambda p, v, i, c, prog=None: (vu.update(image=i, consigne=c), (open(src, "rb").read(), 1.0))[1]):
            TV.fabriquer({}, "wearact", src, 0, 1, t, os.path.join(d, "s.mp4"))
        return vu

    def test_la_tenue_validee_part(self):
        t = TC.en_tenue({"pour": "f", "pieces": [PANTALON]}, png())
        self.assertEqual(TV.moteur_pour({}, t, "wearact"), "wearact")
        vu = self._fabriquer(t)
        self.assertEqual(vu["image"], t["image"])
        self.assertIn("Replace the person's bottom garment", vu["consigne"])
        self.assertIn("[image1]", vu["consigne"])
        self.assertIn("Keep all the other clothes", vu["consigne"])
        t["piece"] = False                                       # un pantalon seul n'est pas une tenue entière : le haut reste
        self.assertIn("Keep all the other clothes", TC.consigne_wearact(t))
        deux = TC.en_tenue({"pour": "f", "pieces": [PANTALON, {"piece": "pull"}]}, png(), False)
        self.assertIn("whole outfit", TC.consigne_wearact(deux))
        self.assertIn("worn over a plain top", TC.consigne_wearact(TC.en_tenue({"pour": "f", "pieces": [VESTE]}, png())))

    def test_le_reste_ne_part_pas(self):
        bon = TC.en_tenue({"pour": "f", "pieces": [PANTALON]}, png())
        for t in (dict(bon, image=png("#ff0000")), dict(bon, composition={"pour": "f", "pieces": [{"piece": "maillot"}]}),
                  dict(bon, composition=None), TV.essai("une phrase"), TV.essai("", png())):
            with self.assertRaises(ValueError):
                self._fabriquer(t)

    def test_gardee_elle_ressert(self):
        params = {"dossier_bibliotheque": tempfile.mkdtemp(prefix="philcut_tc_")}
        t = TC.en_tenue({"pour": "f", "pieces": [PANTALON]}, png())
        e = B.garder(params, "tenue", t["nom"], t["description"], {"image_tenue": t["image"]},
                     {"en": t["en"], "composition": t["composition"], "empreinte": t["empreinte"], "piece": True})
        B.garder(params, "tenue", "libre", "libre", {"image_tenue": png()}, None)
        ids = {x["id"] for x in TV.tenues(params, "wearact")}
        self.assertIn("biblio:" + e["id"], ids)
        self.assertEqual(sum(i.startswith("biblio:") for i in ids if i == "biblio:" + e["id"] or "libre" in i), 1)
        B.supprimer(params, "tenue", e["id"]) if hasattr(B, "supprimer") else None


class PhotosVerifiees(unittest.TestCase):
    """1.4.211 : la photo elle-même part chez WearAct quand l'IA y voit des vêtements permis."""
    def _verifier(self, categorie, n=2):
        vu = {}

        def faux(params, consignes, texte, images=None, json_attendu=False, max_jetons=0):
            vu.update(images=images, consignes=consignes)
            return {"categorie": categorie, "personne": False, "description_en": "cognac leather jacket and camel leather trousers",
                    "nom": "Blouson et pantalon en cuir"}
        with mock.patch.object(ia, "demander", faux):
            t, ok = TV.verifier_photo({}, [png("#a9552b"), png("#a9825a")][:n])
        return t, ok, vu

    def test_permises_et_refusees(self):
        for cat in ("courant", "nuit", "bain", "sport"):
            t, ok, vu = self._verifier(cat)
            self.assertTrue(ok and TV.photo_valide(t), cat)
            self.assertEqual(TV.moteur_pour({}, t, "wearact"), "wearact")
        self.assertIn("bikini", vu["consignes"])
        t, ok, _v = self._verifier("lingerie")
        self.assertTrue(ok and TV.photo_valide(t))
        for cat in ("transparent", "autre", "n'importe quoi"):
            t, ok, _v = self._verifier(cat)
            self.assertFalse(ok or TV.photo_valide(t), cat)
            self.assertEqual(TV.moteur_pour({"clef_fal": "a:b"}, t, "wearact"), "muse")

    def test_deux_photos_en_une(self):
        t, ok, vu = self._verifier("courant")
        im = QImage(t["image"])
        self.assertGreater(im.width(), im.height())                     # côte à côte
        self.assertEqual(vu["images"], [t["image"]])

    def test_wearact_recoit_la_photo(self):
        t, ok, _v = self._verifier("courant")
        vu = WearAct._fabriquer(self, t)
        self.assertEqual(vu["image"], t["image"])
        self.assertIn("whole outfit", vu["consigne"])
        self.assertIn("cognac leather jacket", vu["consigne"])
        t["piece"] = True
        self.assertIn("Keep all the other clothes", TV.consigne(t, "wearact"))
        with open(t["image"], "ab") as f:                              # image changée après la vérification : refusée
            f.write(b"x")
        with self.assertRaises(ValueError):
            WearAct._fabriquer(self, t)
        t2, _ok, _v = self._verifier("transparent")
        with self.assertRaises(ValueError):
            WearAct._fabriquer(self, t2)

    def test_lingerie_adulte_verifie(self):
        t, ok, _v = self._verifier("lingerie")
        for rep, part in (({"personnes": 1, "adulte": True}, True), ({"personnes": 1, "adulte": False, "raison": "trop jeune"}, False),
                          ("rien", False)):
            vu = []
            with mock.patch.object(ia, "demander", lambda *a, **k: (vu.append(a[3]), rep)[1]):
                if part:
                    self.assertTrue(WearAct._fabriquer(self, t))
                else:
                    with self.assertRaises(ValueError):
                        WearAct._fabriquer(self, t)
            self.assertEqual(len(vu), 1)                                 # une image du plan, regardée une fois


class Parent:
    pass


class Fenetres(unittest.TestCase):
    def setUp(self):
        from PySide6.QtWidgets import QWidget
        self.p = QWidget()
        self.p.ed, self.p.params = Parent(), {}
        self.p.ed.taches, self.p.ed.encart = [], mock.Mock()

    def test_composer(self):
        from app.dialogues_tenue_composee import DialogueComposer
        from app.widgets import debordements
        d = DialogueComposer(self.p)
        d._test_oui = True
        d.show()
        self.assertFalse(d.b_dessin.isEnabled() or d.b_valider.isEnabled())
        with mock.patch.object(TC, "lire", lambda *a: (TC.nettoyer({"pour": "f", "pieces": [PANTALON, VESTE]}), ["étiquette"])):
            d.remplir_photo("photo.jpg")
            attendre(d) if d.tache else None
        self.assertEqual(d.liste.count(), 2)
        self.assertIn("étiquette", d.etat.text())
        self.assertEqual(d.combos["matiere"].currentData(), "cuir")
        with mock.patch.object(TC, "dessiner", lambda p, c: png()):
            d.dessiner()
            attendre(d)
            self.assertTrue(d.b_valider.isEnabled())
            d.combos["matiere"].setCurrentIndex(d.combos["matiere"].findData("tweed"))
            self.assertFalse(d.b_valider.isEnabled())                    # le dessin ne correspond plus aux choix
            d.dessiner()
            attendre(d)
        self.assertEqual(debordements(d), [])
        self.assertLessEqual(max(d.minimumSizeHint().height(), d.height()), 700)
        d.dessins.aller(0)                                               # revenir au premier dessin remet le cuir
        self.assertEqual(d.compo["pieces"][0]["matiere"], "cuir")
        d.liste.setCurrentRow(1)
        for i in range(d.details.count()):
            d.details.item(i).setCheckState(Qt.Checked)
        self.assertEqual(len(d.compo["pieces"][1]["details"]), TC.MAX_DETAILS)
        d.dessins.aller(0)
        d.valider()
        self.assertTrue(TC.valide(d.resultat))
        self.assertEqual(json.loads(json.dumps(d.resultat["composition"])), d.resultat["composition"])

    def test_libre(self):
        from app.dialogues_tenue_composee import DialogueLibre
        from app.widgets import debordements
        d = DialogueLibre(self.p)
        d._test_oui = True
        d.show()
        self.assertFalse(d.b_valider.isEnabled())
        d.phrase.setText("maillot une pièce rayé")
        vu = []
        with mock.patch.object(TV, "dessiner_libre", lambda p, t: png()), mock.patch.object(TV, "corriger", lambda p, i, t: (vu.append(t), png())[1]):
            d.dessiner()
            attendre(d)
            d.phrase.setText("une bande blanche de plus")
            d.dessiner()
            attendre(d)
        self.assertEqual(vu, ["une bande blanche de plus"])
        self.assertEqual(debordements(d), [])
        d.valider()
        self.assertIn("rayé, une bande", d.resultat["description"])
        self.assertIn(TV.moteur_pour({"clef_modal": "a:b"}, d.resultat, "wearact"), ("muse", "grok"))
        d = DialogueLibre(self.p)
        d._test_oui = True
        d.prendre_photo(png())
        with mock.patch.object(ia, "generer_image_refs", lambda *a, **k: open(png(), "rb").read()), mock.patch.object(Q, "_anglais", lambda a, b: a):
            d.sortir()
            attendre(d)
        self.assertEqual(len(d.dessins.liste), 2)
        d.valider()
        self.assertEqual(TV.moteur_pour({}, d.resultat, "wearact"), "muse")


if __name__ == "__main__":
    unittest.main(exit=False)
    sys.stdout.flush()
    os._exit(0)
