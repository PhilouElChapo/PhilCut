"""1.4.196 (Philippe, 25/12 0h01) : premier vrai film. Muse à 5 s, consigne trop longue, refus en clair, brouillon gardé, tenue et fiche
justes, alias et surbrillance, arrivée sur le plan suivant, sons réunis."""
import json, os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import cv2
import numpy as np
from app import bibliotheque_creations as BC, bruitages, film_motion as F, generateurs_video as GV, motion_pro as MP, moteur, surbrillance as SB
from test_1266_eclate_blender_lent import film as video


def image(d, nom, c=90):
    ch = os.path.join(d, nom + ".png")
    cv2.imwrite(ch, np.full((360, 640, 3), c, np.uint8))
    return ch


class Moteurs(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1273-")

    def test_muse_garde_la_duree(self):
        v = video(os.path.join(self.d, "b.mp4"), 9)
        with mock.patch.object(GV, "televerser", return_value="u"), mock.patch.object(GV, "attendre_fal") as f:
            GV.restyler_muse({"clef_fal": "a:b"}, v, "x", os.path.join(self.d, "s.mp4"))
            self.assertEqual(f.call_args[0][2]["duration"], 9)
            GV.retoucher_muse({"clef_fal": "a:b"}, v, "x", os.path.join(self.d, "s2.mp4"))
            self.assertEqual(f.call_args[0][2]["duration"], 9)
        self.assertEqual((GV.duree_rendue(2), GV.duree_rendue(99)), (4, 30))

    def test_consigne_trop_longue(self):
        long = "@Video1 is the guide. @Image1 is the REAL SET. @Image2 is Directrice. " + " ".join(
            f"{k}-{k + 1} s: Directrice walks slowly past the wooden table number {k} while the camera glides to the left, very smooth." for k in range(40))
        self.assertGreater(len(long), 2500)
        court = "@Video1 @Image1 @Image2 " + "0-9 s: she walks. " * 20
        with mock.patch("app.ia.demander", return_value=court):
            self.assertEqual(MP.condenser({}, long, 2500), court.strip())
        for mauvais in ({"side_effect": RuntimeError("pas de clef")}, {"return_value": "0-9 s: she walks. " * 20}):       # sans IA, ou images oubliées
            with mock.patch("app.ia.demander", **mauvais):
                r = MP.condenser({}, long, 2500)
            self.assertLessEqual(len(r), 2500)
            self.assertTrue(all(x in r for x in ("@Video1", "@Image1", "@Image2", "39-40 s")), r[-200:])         # jamais coupée à la fin
        self.assertEqual(MP.condenser({}, long, None), long)
        for i in ("seedance-guide", "kling-o3-guide"):
            self.assertEqual(GV.guide(i)["max_consigne"], 2500)
        self.assertLessEqual(len(GV.ajuster_corps({"prompt": long}, "HTTP 422 : String should have at most 2500 characters")["prompt"]), 2500)

    def test_refus_en_clair(self):
        import io, urllib.error
        e = urllib.error.HTTPError("u", 422, "x", {}, io.BytesIO(b'{"detail":[{"type":"content_policy_violation"}]}'))
        with mock.patch("urllib.request.urlopen", side_effect=e), self.assertRaises(GV.ContenuRefuse) as x:
            GV._http("https://x", "k", {})
        self.assertNotIn("422", str(x.exception))
        self.assertIsNone(GV.ajuster_corps({"prompt": "x"}, str(x.exception)))                  # jamais relancé tout seul


class Bibliotheque(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1273-")
        self.p = mock.patch.object(BC, "dossier", lambda *_a: self.d)
        self.p.start()

    def tearDown(self):
        self.p.stop()

    def test_fiche_avant_vignette_alias_et_noms(self):
        portrait, fiche = image(self.d, "portrait", 10), image(self.d, "enpied", 200)
        BC.garder({}, "personnage", "Directrice", "brune", {"image1": portrait, "planche": fiche, "gros_plan1": portrait},
                  {"vignette": "image1", "tenue": {"id": "pret:smoking", "en": "black tuxedo"}, "alias": ["la patronne"]})
        BC.garder({}, "personnage", "Pilote", "x", {"planche": fiche})
        BC.garder({}, "personnage", "Pilote Maxime", "x", {"image1": portrait})
        b = MP.bibliotheque_citee({}, "La Directrice salue Pilote Maxime.")
        self.assertEqual({x["nom"] for x in b}, {"Directrice", "Pilote Maxime"})                 # « Pilote » n'est pas appelé en plus
        dr = next(x for x in b if x["nom"] == "Directrice")
        self.assertTrue(np.all(cv2.imread(dr["fiche"]) == 200))                                  # la fiche en tenue, pas le portrait
        self.assertEqual((len(dr["gros_plans"]), dr["faite"], F.habit(dr)), (1, True, "black tuxedo"))
        self.assertIn("Directrice wears black tuxedo", F.tenues_en(b))
        self.assertFalse(next(x for x in b if x["nom"] == "Pilote Maxime")["faite"])
        self.assertEqual([x["nom"] for x in MP.bibliotheque_citee({}, "Le pilote et la patronne")], [x["nom"] for x in MP.bibliotheque_citee(
            {}, "Directrice, Pilote")])


class Surbrillance(unittest.TestCase):
    def test_reperer(self):
        t = "La Secrétaire va sur la piste avec @Copilote et le Pilote Maxime."
        vus = SB.reperer(t, [["tarmac", "la piste"], ["Secrétaire"], ["Pilote"], ["Pilote Maxime"]])
        self.assertEqual([(t[a:b].strip("@"), r) for a, b, r in vus], [("Secrétaire", 1), ("la piste", 0), ("Pilote Maxime", 3)])
        self.assertEqual([n for _a, _b, n in SB.manquants(t, vus)], ["Copilote"])

    def test_fenetre_motion(self):
        from test_garde_fous import _fenetre
        from app.dialogues_motion_libre import DialogueMotionLibre
        _f, ed = _fenetre()
        d = tempfile.mkdtemp(prefix="philcut-t1273-")
        m = DialogueMotionLibre(ed)
        m._mes_images = [{"id": "lieu_2", "chemin": image(d, "l"), "role": "telle", "decor": True}]
        n = []
        m.description.textChanged.connect(lambda: n.append(1))
        m.description.setPlainText("La Zébulonne attend sur la piste.")
        m._montrer_mes_images()
        self.assertEqual(len(n), 1)                                                             # colorer ne « modifie » pas le texte
        self.assertIn("pas nommée", m.liste_images.item(0).text())
        self.assertIn("Zébulonne", m.l_noms.text())
        m.liste_images.setCurrentRow(0)
        m.changer_alias("la piste")
        self.assertNotIn("pas nommée", m.liste_images.item(0).text())
        self.assertIn("la piste", m.liste_images.item(0).text())
        self.assertEqual(MP.mes_images_valides(m._mes_images)[0]["alias"], ["la piste"])
        self.assertIn("also called: la piste", MP._texte_mes_images(m._mes_images))
        m.ecrire_nom()
        self.assertEqual(m.description.toPlainText().count("la piste"), 2)
        self.assertLess(m.minimumSizeHint().width(), 1024)
        self.assertIn("google", m.services())
        m._suivi_en_cours.oublier()


class Film(unittest.TestCase):
    def setUp(self):
        from test_garde_fous import _fenetre
        self.f, self.ed = _fenetre()
        self.d = tempfile.mkdtemp(prefix="philcut-t1273-")
        self.ed.params["clef_fal"] = "a:b"
        self.fiche = image(self.d, "dir", 30)
        self.gens = [{"id": "directrice", "nom": "Directrice", "genre": "personnage", "description": "", "fiche": self.fiche, "faite": False,
                      "gros_plans": [], "tenue": None, "mots": ["directrice"]}]
        self.p = mock.patch.object(MP, "bibliotheque_citee", lambda _p, t: self.gens if "Directrice" in t else [])
        self.p.start()
        plan = {"genre": "filme", "duree": 8, "images": [], "suite": False, "blender": False, "chemin": "", "en": "she walks"}
        self.film = {"titre": "T", "texte": "La Directrice", "taille": [1920, 1080], "dossier": self.d, "absents": ["Directrice", "Zorro"],
                     "mes_images": [{"id": "hangar", "chemin": image(self.d, "h"), "role": "telle", "decor": True},
                                    {"id": "tarmac", "chemin": image(self.d, "t"), "role": "telle", "decor": True}],
                     "plans": [dict(plan, titre="A", texte="La Directrice marche.", lieu="hangar", blender=True),
                               dict(plan, titre="B", texte="La Directrice arrive avec le Copilote.", lieu="tarmac")]}

    def tearDown(self):
        self.p.stop()
        self.ed.projet.modifie = False

    def test_arrivee_modele_et_envois(self):
        p = self.film["plans"][0]
        self.assertEqual(F.arrivee(self.film, 0), "")
        p["vers_suivant"], p["blender"] = True, False
        with mock.patch.object(GV, "generer", return_value="x") as g:
            F.filmer(self.ed.params, self.film, 0)
        self.assertEqual((g.call_args[0][1], g.call_args[1]["image_fin"]), ("muse-2-ref", self.film["mes_images"][1]["chemin"]))
        self.assertEqual([c for _n, c in F.envois(self.ed.params, self.film, 0)],
                         [self.film["mes_images"][0]["chemin"], self.fiche, self.film["mes_images"][1]["chemin"]])
        self.assertEqual(F.duree_max(self.ed.params, p), 30)
        p["modele"] = "kling-o3-ref"
        self.assertEqual((F.modele_de(self.ed.params, p)["id"], F.duree_max(self.ed.params, p)), ("kling-o3-ref", 15))
        p["modele"] = "grok-15-ref"                                                             # pas de clef xAI : Muse
        self.assertEqual(F.modele_de(dict(self.ed.params, clef_xai=""), p)["id"], "muse-2-ref")

    def test_refus_puis_retour_au_brouillon(self):
        from app.dialogues_film_motion import DialogueFilmMotion
        d = DialogueFilmMotion(self.ed, self.film)
        d._test_oui = True
        self.assertLess(d.minimumSizeHint().width(), 1000)
        self.assertIn("Zorro", d.avis.text())
        self.assertNotIn("Directrice", d.avis.text())                                           # sa fiche est là maintenant
        self.assertIn("en pied", d.l_alerte.text())
        self.assertFalse(d.vers.isHidden())
        faits, vus = [], []

        def brouillon(params, film, k, *a):
            faits.append(k)
            plan, images = F.preparer_guide(params, film, k)
            b = {"video": video(os.path.join(self.d, "b.mp4"), 2), "scene": {"duree": 8, "objets": [{"id": "directrice", "forme": "oeuf"}],
                                                                                "camera": {"cles": []}}, "positions": {}}
            F.garder_brouillon(film, k, plan, b, images)
            return plan, images, dict(b, modele_guide=F.GUIDE)

        def lancer(travail, titre, fin):
            try:
                r = travail(mock.Mock(arret_demande=lambda: False))
            except GV.ErreurGenerateur as e:
                d._maj()
                d.etat.setText("✕ " + str(e))
                return
            fin(r)

        def choisir(dlg):
            vus.append(dlg.modele["id"])
            dlg.brouillon["modele_guide"] = "seedance-guide"
            return True
        d._test_brouillon = choisir
        with mock.patch.object(F, "brouillon", brouillon), mock.patch.object(d, "_lancer", lancer), \
                mock.patch.object(F, "filmer_guide", side_effect=[GV.ContenuRefuse("refusé"), video(os.path.join(self.d, "ok.mp4"), 2)]) as g:
            d.faire(0)
            self.assertIn("refusé", d.etat.text())
            self.assertIn("Revoir le brouillon", d.b_faire.text())
            self.assertTrue(d.b_faire.isEnabled())
            json.dumps(self.film)                                                               # gardé avec le film, reprise comprise
            self.fiche2 = image(self.d, "neuve", 200)
            self.gens[0] = dict(self.gens[0], fiche=self.fiche2)
            d.b_faire.click()
        self.assertEqual(faits, [0])                                                            # un seul brouillon payé
        self.assertEqual(vus, ["muse-guide", "seedance-guide"])                                 # le modèle choisi est retenu
        self.assertEqual(g.call_args[0][4]["directrice"]["chemin"], self.fiche2)                  # la fiche refaite est prise
        self.assertTrue(os.path.isfile(self.film["plans"][0]["chemin"]))
        self.film["plans"][0]["texte"] += " Autre chose."
        self.assertIsNone(F.brouillon_garde(self.ed.params, self.film, 0))
        d.liste.setCurrentRow(1)
        self.assertIn("Copilote", d.l_alerte.text())
        d._suivi_en_cours.oublier()

    def test_brouillon_traduit(self):
        from app.dialogues_brouillon3d import DialogueBrouillon3D
        b = {"video": video(os.path.join(self.d, "c.mp4"), 2), "scene": {"duree": 8, "objets": [], "camera": {"cles": []}}, "positions": {}}
        d = DialogueBrouillon3D(None, self.ed.params, b, "she walks", GV.guide("muse-guide"), 8, self.d)
        self.assertEqual(d.description(), "she walks")
        d._ajouter_texte("\nfin")
        self.assertEqual(d.description(), "she walks\nfin")
        self.assertTrue(hasattr(d.texte, "source"))
        self.assertLess(d.minimumSizeHint().width(), 1000)


class Reunir(unittest.TestCase):
    def test_sons_dans_le_plan(self):
        from test_garde_fous import _fenetre
        from app import transfo as TF
        _f, ed = _fenetre()
        d, p = tempfile.mkdtemp(prefix="philcut-t1273-"), ed.projet
        p.d["clips"] = []
        v = p.ajouter_media(video(os.path.join(d, "v.mp4"), 3), moteur.sonder(os.path.join(d, "v.mp4")))
        c = p.ajouter_clip(v["id"], "video", 2.0, 0.0, 3.0)
        z = os.path.join(d, "z.wav")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=300:d=30", z])
        s = bruitages.poser_musique(p, z, 2.5, 2.0)
        longue = bruitages.poser_musique(p, z, 0.0, 25.0)
        self.assertEqual([x["id"] for x in TF.sons_sous(p, c)], [s["id"]])                       # la musique du film reste à part
        sortie = TF.reunir_sons(p, c, [s], os.path.join(d, "r.mp4"))
        f = moteur.sonder(sortie)
        self.assertTrue(f["audio"])
        self.assertAlmostEqual(f["duree"], 3, delta=0.2)
        TF.remplacer_par_reuni(p, c, [s], p.ajouter_media(sortie, f))
        self.assertEqual({x["id"] for x in p.clips}, {c["id"], longue["id"]})
        self.assertEqual((c["debut"], c["muet"], c["volume"]), (2.0, False, 1.0))
        p.modifie = False


if __name__ == "__main__":
    unittest.main()
