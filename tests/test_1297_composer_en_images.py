"""1.4.227 (Philippe, 28/12 22h35 : « on n'a pas les images, ni la possibilité de modifier ou d'ajouter ; quand je sélectionne je ne les vois pas »)."""
import os, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget
from app import bibliotheque_creations as B, catalogue_prompts as CP, ia, pieces_a_moi as PM, sequence_ia as Q, tenue_composee as TC, tenue_video as TV, tenues as T
from app import vignettes_tenue as V
from app.dialogues_pieces import ChoisirPiece
from app.dialogues_tenue_composee import DialogueComposer
from app.widgets import debordements
from test_1286_tenue_composee import png


def une(**k):
    return TC.nettoyer({"pour": "f", "pieces": [k]})["pieces"][0]


def voir(w, nom):
    d = os.environ.get("VUES")
    if d:
        w.show()
        app.processEvents()
        w.grab().save(os.path.join(d, nom + ".png"))


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1297-")
        for cible, v in (("app.bibliotheque_creations.dossier", lambda p: os.path.join(self.d, "b")), ("app.config.dossier_donnees", lambda: self.d)):
            p = mock.patch(cible, v)
            p.start()
            self.addCleanup(p.stop)
        self.parent = QWidget()
        self.parent.params = {}                              # comme depuis la bibliothèque : pas de timeline

    def attendre(self, d):
        fin = time.time() + 5
        while d.tache is not None and time.time() < fin:
            app.processEvents()
            time.sleep(0.01)


class Images(Base):
    def test_chaque_piece_a_son_image(self):
        for fam, _n in TC.FAMILLES:
            for p in [une(piece=k) for k, _x in TC.pieces("f", fam)] + [p for _x, p in TC.modeles("f", fam)]:
                self.assertFalse(V.vignette(p).isNull())
                if fam in V.DESSINEES:
                    im = V.vignette(p).toImage()
                    self.assertGreater(len({im.pixel(x, y) for x in range(0, im.width(), 7) for y in range(0, im.height(), 7)}), 3, p)

    def test_l_image_suit_les_reglages(self):
        vue = lambda **k: V.vignette(une(**k)).toImage()      # noqa: E731
        self.assertNotEqual(vue(piece="collier", matiere="or"), vue(piece="collier", matiere="argent_metal"))
        self.assertNotEqual(vue(piece="collants", couleur="noir"), vue(piece="collants", couleur="rouge"))
        p = TC.regle("collier_perles")
        self.assertTrue(V.photo(p))                          # la photo du catalogue
        self.assertFalse(V.photo(dict(p, matiere="or")))     # changé : la photo de perles ne serait plus vraie

    def test_modeles_connus(self):
        for k in TC.MODELES:
            self.assertIsNotNone(CP.entree(k), k)
            p, voulu = TC.regle(k), TC.MODELES[k]
            for c, v in voulu.items():
                self.assertEqual(sorted(p[c]) if isinstance(v, list) else p[c], sorted(v) if isinstance(v, list) else v, (k, c))
        self.assertTrue(all(CP.entree(k) for k in TC.PHOTOS.values()))


class Composer(Base):
    def test_choisir_regler_ajouter(self):
        d = DialogueComposer(self.parent, None, True)
        vus = []

        def choisir(c):
            c.aller("bijou")
            noms = [c.liste.item(i).text() for i in range(c.liste.count())]
            self.assertGreater(len(noms), 30)
            self.assertFalse(c.liste.item(0).icon().isNull())
            c.liste.setCurrentRow(next(i for i in range(c.liste.count()) if c.liste.item(i).data(Qt.UserRole).get("modele") == "pendentif_coeur"))
            c.prendre()
            c.aller("collants")
            c.liste.setCurrentRow(next(i for i in range(c.liste.count()) if c.liste.item(i).data(Qt.UserRole)["piece"] == "collants"))
            c.prendre()
            self.assertIn("2", c.etat.text())
            c.cherche.setText("lunettes de vue")
            self.assertGreater(c.liste.count(), 0)
            c.cherche.clear()

            def ma_piece(m):
                self.assertFalse(m.b_ok.isEnabled())
                m.nom.setText("Collier de Lou")
                m.champ.mettre("chaîne fine, pendentif avion")
                m.choisir(png())
                voir(m, "mapiece")
                m.valider()
                return True
            c._test_piece = ma_piece
            c.aller("bijou")
            c.neuve()
            self.assertIn("★ Collier de Lou", [c.liste.item(i).text() for i in range(c.liste.count())])
            self.assertEqual(debordements(c), [])
            voir(c, "choisir")
            vus.append(1)
        d._test_choisir = choisir
        d.choisir_piece()
        self.assertEqual((vus, d.liste.count()), ([1], 3))
        self.assertTrue(d.b_valider.isEnabled())             # sans dessin, si l'on veut
        d.liste.setCurrentRow(0)
        avant = d.dessins.vue.pixmap().toImage()
        d.combos["matiere"].setCurrentIndex(d.combos["matiere"].findData("argent_metal"))
        self.assertNotEqual(d.dessins.vue.pixmap().toImage(), avant)          # en grand, à ses réglages
        self.assertTrue(d.b_mienne.isHidden())
        d.liste.setCurrentRow(2)
        self.assertFalse(d.b_mienne.isHidden())

        def modifier(m):
            m.ranger.setChecked(False)                       # pour cette tenue seulement
            m.champ.mettre("chaîne épaisse")
            m.valider()
            return True
        d._test_piece = modifier
        d.modifier_piece()
        self.assertEqual(d.compo["pieces"][2]["fr"], "chaîne épaisse")
        self.assertEqual(PM.toutes({}, "bijou")[0]["fr"], "chaîne fine, pendentif avion")      # la bibliothèque n'a pas bougé
        voir(d, "composer")
        self.assertEqual(debordements(d), [])
        self.assertLessEqual(max(d.minimumSizeHint().height(), d.height()), 700)
        vu = []
        with mock.patch.object(ia, "generer_image_refs", lambda p, c, i, **k: (vu.append((c, i)), open(png(), "rb").read())[1]), \
                mock.patch.object(Q, "_anglais", lambda t, x: "EN " + t):
            d.dessiner()
            self.attendre(d)
        self.assertEqual(vu[0][1], [d.compo["pieces"][2]["image"]])            # ma photo part avec
        self.assertIn("tights covering", vu[0][0])
        self.assertIn("EN chaîne épaisse", vu[0][0])
        d.valider()
        t = d.resultat
        self.assertTrue(t["image"] and t["composition"]["pieces"][2]["en"])
        self.assertFalse(TC.valide(t))                                         # une photo à soi : les services qui ont leur filtre
        self.assertEqual(TV.moteur_pour({"clef_fal": "a:b"}, t, "wearact"), "muse")
        d2 = DialogueComposer(self.parent, t["composition"], True)             # rouverte avec tous ses choix
        self.assertEqual(d2.compo, t["composition"])

    def test_vue_d_ensemble(self):
        """22h42, sa capture : « ça c'est super, mais non modifiable ni améliorable par IA »."""
        from app import assistant_idee as I
        d = DialogueComposer(self.parent, None, True)
        self.assertEqual((d.onglets.currentIndex(), len(d.rangs)), (0, 16))

        def prendre(k, modele):
            c = d.rangs[k]
            i = next(i for i in range(c.count()) if isinstance(c.itemData(i), dict) and modele in (c.itemData(i).get("modele"), c.itemData(i).get("cat")))
            self.assertFalse(c.itemIcon(i).isNull())
            c.setCurrentIndex(i)
            c.activated.emit(i)
        for k, m in (("haut", "chemisier_soie"), ("bas", "pantalon_cuir"), ("veste", "cape"), ("chaussures", "bottes_hautes"), ("accessoire", "foulard"),
                     ("collier", "collier_perles"), ("pendentif", "pendentif_medaillon"), ("boucles", "boucles_emeraude"), ("bracelet", "bracelet_diamants"),
                     ("bague", "bague_alliance")):
            prendre(k, m)
        c = d.rangs["collants"]
        i = next(i for i in range(c.count()) if isinstance(c.itemData(i), dict) and c.itemData(i)["piece"] == "collants")
        c.activated.emit(i)
        c = d.rangs["matiere"]
        c.activated.emit(c.findData("paillettes"))
        self.assertEqual(len(d.compo["pieces"]), 11)                     # sa tenue entière, et des collants en plus
        self.assertIn("paillettes", d.champ.texte())
        self.assertIn("with sequins", TC.anglais(d.compo))
        prendre("bas", "jupe_crayon")                                    # la jupe remplace le pantalon
        self.assertEqual((len(d.compo["pieces"]), len([p for p in d.compo["pieces"] if TC.rang(p) == "bas"])), (11, 1))
        voir(d, "ensemble")
        self.assertEqual(debordements(d), [])
        self.assertLessEqual(max(d.minimumSizeHint().height(), d.height()), 700)
        d.regler_rang("collier")
        self.assertEqual((d.onglets.currentIndex(), d.piece()["modele"]), (1, "collier_perles"))
        d.combos["couleur"].setCurrentIndex(d.combos["couleur"].findData("rose"))
        self.assertIn("rose", d.rangs["collier"].currentText())          # réglée, elle se voit dans la vue d'ensemble
        self.assertIn("rose", d.champ.texte())
        # le texte : amélioré par l'IA, et les choix restent
        d._test_proposition = lambda _d, vieux, neuf, _p: neuf
        vu = []
        with mock.patch.object(I, "ameliorer_texte", lambda p, t, quoi, ctx, n: (vu.append((quoi, ctx)), ("Une silhouette élégante, " + t, ""))[1]):
            d.champ.b.click()
            self.attendre(d)
            self.assertTrue(d.champ.texte().startswith("Une silhouette élégante"))
            self.assertEqual(len(d.compo["pieces"]), 11)
            prendre("lunettes", "lunettes_soleil")                       # changée depuis : mon texte est gardé, et c'est dit
            self.assertTrue(d.champ.texte().startswith("Une silhouette élégante"))
            self.assertIn("Améliorer", d.etat.text())
            d.champ.b.click()
            self.attendre(d)
        self.assertEqual(vu[0], ("tenue", ""))
        self.assertIn("unettes de soleil", vu[1][1])
        d.valider()
        t = d.resultat
        self.assertTrue(t["description"].startswith("Une silhouette"))
        self.assertEqual(t["en"], "")                                    # il sera traduit au moment de dessiner
        d2 = DialogueComposer(self.parent, t["composition"], True)
        self.assertTrue(d2.champ.texte().startswith("Une silhouette"))
        self.assertFalse(TC.valide(TC.en_tenue(t["composition"], png())))
        d2.reprendre_choix()
        self.assertFalse(d2.champ.texte().startswith("Une silhouette"))
        self.assertTrue(d2.b_listes.isHidden())

    def test_gants_et_lunettes_sur_la_tete(self):
        """29/12 : « on a oublié les gants ; que Gemini puisse générer le gant et les lunettes sur la tête »."""
        d = DialogueComposer(self.parent, None, True)
        c = d.rangs["gants"]
        self.assertGreater(c.count(), 2)
        c.activated.emit(1)
        self.assertEqual(d.compo["pieces"][0]["piece"], "gants")
        self.assertTrue(V.photo(d.compo["pieces"][0]))
        lunettes = une(piece="lunettes_soleil", details=["sur_la_tete"])
        compo = {"pour": "f", "pieces": [une(piece="gants", matiere="cuir", couleur="noir", details=["gants_longs"]), lunettes]}
        vu = []
        with mock.patch.object(ia, "generer_image", lambda p, c, **k: (vu.append(c), open(png(), "rb").read())[1]):
            TC.dessiner({}, compo)
            TC.dessiner({}, {"pour": "f", "pieces": compo["pieces"][:1]})
        for t in ("leather pair of gloves", "up to the elbow", "worn on top of the head", "pair of gloves and pair of glasses"):
            self.assertIn(t, vu[0])
        self.assertIn(TC.BIJOUX_VISIBLES, vu[1])

    def test_ma_piece_depuis_la_vue(self):
        d = DialogueComposer(self.parent, None, True)

        def ma_piece(m):
            m.nom.setText("Bague de Lou")
            m.valider()
            return True
        d._test_piece = ma_piece
        c = d.rangs["bague"]
        c.activated.emit(c.findData("neuve"))
        self.assertEqual(d.compo["pieces"][0]["nom"], "Bague de Lou")
        self.assertIn("★ Bague de Lou", [c.itemText(i) for i in range(c.count())])

    def test_pieces_livrees_et_wearact(self):
        p = [une(piece="collants", couleur="noir"), TC.regle("montre")] + [x for _n, x in TC.modeles("f", "bijou") if x["piece"] == TC.PERSO][:1]
        f = png()
        self.assertTrue(TC.valide(TC.en_tenue({"pour": "f", "pieces": p}, f)))
        p[2] = dict(p[2], en="anything else")
        self.assertFalse(TC.valide(TC.en_tenue({"pour": "f", "pieces": p}, f)))

    def test_une_piece_n_est_pas_une_tenue(self):
        PM.faire({}, "bijou", "Bague de Lou", "bague en argent")
        self.assertNotIn("Bague de Lou", [t["nom"] for t in T.toutes({})])
        x = PM.toutes({})[0]
        self.assertEqual(PM.faire({}, "bijou", "Bague de Lou", "bague en or", "", True, x)["entree"], x["entree"])
        self.assertEqual([p["fr"] for p in PM.toutes({})], ["bague en or"])

    def test_plus_de_dix(self):
        for i in range(12):
            PM.faire({}, "bijou", f"Bague {i}")
        self.assertEqual(len(PM.toutes({}, "bijou")), 12)
        c = ChoisirPiece(self.parent, {}, "h", lambda p: "")
        self.assertGreater(c.liste.count(), 0)


class Film(Base):
    def test_la_tenue_part_avec_la_fiche(self):
        """22h47 : « pourquoi refaire la fiche, puisqu'on envoie la tenue en théorie »."""
        from app import film_motion as F
        t = {"id": "biblio:x", "nom": "Bal", "description": "robe rouge", "en": "red dress", "image": png("#ff0000")}
        e = B.garder({}, "personnage", "Directrice", "Femme brune", {"planche": png(), "gros_plan1": png()}, {"tenue": t, "accord": True})
        film = {"titre": "T", "dossier": self.d, "taille": [1280, 720], "mes_images": [], "plans": [
            {"titre": "A", "genre": "filme", "texte": "La Directrice marche.", "en": "x", "duree": 8, "images": [], "blender": True}]}
        plan, images = F.preparer_guide({}, film, 0)
        self.assertEqual([images[i]["chemin"] for i in plan["refs"]][1], t["image"])        # après la fiche, avant le visage
        self.assertIn("EXACT CLOTHES", images[plan["refs"][1]]["en"])
        self.assertIn(t["image"], [c for _n, c in F.envois({}, film, 0)])                   # et je la vois avant de payer
        vu = {}
        with mock.patch("app.generateurs_video.generer", lambda *a, **k: vu.update(k)):
            F.filmer({}, film, 0)
        self.assertIn([t["image"]], [i for _n, i in vu["references"]])
        B.garder({}, "personnage", "Directrice", "Femme brune", None, {"planche_tenue": T.marque(t)}, e["id"])      # fiche refaite avec elle
        self.assertNotIn(t["image"], [c for _n, c in F.envois({}, film, 0)])


class Partout(Base):
    def test_fiche_de_tenue(self):
        from app.dialogues_bibliotheque_creations import DialogueBibliothequeCreations
        e = B.garder({}, "tenue", "Accueil", "mon texte à la main")
        d = DialogueBibliothequeCreations(self.parent)
        d.remplir(e["id"])

        def composer(x):
            self.assertEqual(x.phrase.text(), "mon texte à la main")
            x.ajouter("jupe")
            x.ajouter(une(piece="collants", couleur="noir"))
            x.valider()
            return True
        d._test_composer = composer
        d._test_texte = "annuler"
        d.composer_tenue()
        self.assertEqual(B.lire({}, "tenue", e["id"])["description"], "mon texte à la main")
        d._test_texte = "remplacer"
        d.composer_tenue()
        x = B.lire({}, "tenue", e["id"])
        self.assertEqual(len(x["donnees"]["composition"]["pieces"]), 2)
        d._test_composer = lambda x: self.assertEqual(x.liste.count(), 2)      # rouverte avec ses choix
        d.composer_tenue()
        d._test_oui = True
        with mock.patch.object(ia, "generer_image", lambda *a, **k: open(png(), "rb").read()):
            d.faire_image_tenue()
            self.attendre(d)
        t = next(t for t in T.toutes({}) if t["nom"] == "Accueil")
        self.assertTrue(TC.valide(t))                                          # elle va chez WearAct

    def test_nouvelle_puis_retoucher_pour_cette_fois(self):
        from app.dialogues_tenues import ChoixTenue, DialogueNouvelleTenue
        n = DialogueNouvelleTenue(None, {})

        def composer(x):
            x.ajouter("robe")
            x.valider()
            return True
        n._test_composer = composer
        n.composer()
        n.nom.setText("Bal")
        n.garder()
        c = ChoixTenue({}, n.tenue, "—")
        self.assertFalse(c.b_retoucher.isHidden())

        def retoucher(x):
            self.assertEqual(x.liste.count(), 1)
            x.ajouter(TC.regle("collier_perles"))
            x.valider()
            return True
        c._test_composer = retoucher
        c.retoucher()
        self.assertTrue(c.currentData().startswith("moment:"))
        porte = T.portee(T.trouver({}, c.currentData()))
        self.assertEqual(len(porte["composition"]["pieces"]), 2)
        self.assertEqual(len(T.trouver({}, n.tenue)["composition"]["pieces"]), 1)      # la bibliothèque n'a pas bougé
        T._DU_MOMENT.clear()
        self.assertEqual(len(T.trouver({}, T.connaitre(porte))["composition"]["pieces"]), 2)


if __name__ == "__main__":
    unittest.main(exit=False)
    sys.stdout.flush()
    os._exit(0)
