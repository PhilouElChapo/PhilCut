"""1.4.89 : Goodies au style des vignettes (A2), mannequin articulé du brouillon 3D, personnages et objets de ma bibliothèque
dessinés d'après leur fiche et joués par un mannequin, raccord dessin → plan 3D (fondu gratuit, puis remèdes proposés)."""
import copy, json, os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import brouillon3d as B3, mannequin as MQ, goodies as GO, goodies_vignette as GVI, motion_pro as MP, raccord3d as RC


def png(d, nom, couleur="gray"):
    from PySide6.QtGui import QImage, QColor
    ch = os.path.join(d, nom)
    q = QImage(80, 120, QImage.Format_RGB32)
    q.fill(QColor(couleur))
    q.save(ch)
    return ch


class GoodiesVignette(unittest.TestCase):
    def test_pack_et_rendu(self):
        self.assertIn("vignette", GO.PACKS)
        self.assertEqual(GO.PACKS["vignette"]["goodies"], list(GVI.GENRES))
        for gid in GVI.GENRES:
            self.assertIn(gid, GO.GENRES)
            self.assertIn(gid, GO.FLUIDES)
            for kit, _n in GVI.kits():
                g = {"genre": gid, "debut": 1.0, "fin": 5.0, "options": {"texte": GVI.DEFAUTS[gid][3], "kit": kit}}
                cache = {}
                vide = GO.image(g, 0.5, 120, cache=cache)              # avant le début : rien
                plein = GO.image(g, 3.5, 120, cache=cache)              # tout est arrivé (et coché)
                fini = GO.image(g, 4.99, 120, cache=cache)              # fondu de sortie
                a = [sum(im.pixelColor(x, y).alpha() for x in range(0, 120, 4) for y in range(0, 120, 4))
                     for im in (vide, plein, fini)]
                self.assertEqual(a[0], 0, (gid, kit))
                self.assertGreater(a[1], 0, (gid, kit))
                self.assertLess(a[2], a[1], (gid, kit))

    def test_arrivee_progressive(self):
        def opaques(g, t):
            im = GO.image(g, t, 160, cache={})
            return sum(1 for x in range(0, 160, 3) for y in range(0, 160, 3) if im.pixelColor(x, y).alpha() > 40)
        f = {"genre": "vg_fleche", "debut": 0, "fin": 4, "options": {"kit": "chaine"}}
        self.assertLess(opaques(f, 0.15), opaques(f, 0.4))
        self.assertLess(opaques(f, 0.4), opaques(f, 1.5))
        li = {"genre": "vg_liste", "debut": 0, "fin": 6, "options": {"kit": "chaine", "texte": "A OK, B OK, C NON"}}
        self.assertLess(opaques(li, 0.2), opaques(li, 0.6))

    def test_titre_deux_couleurs(self):
        self.assertEqual(GVI.titre_et_accents("3 erreurs *à éviter*"), ("3 erreurs à éviter", "à éviter"))
        self.assertEqual(GVI.titre_et_accents("Le résultat final"), ("Le résultat final", "final"))
        g = {"genre": "vg_liste", "options": {"texte": "a, b, c, d, e, f"}}
        self.assertGreater(GVI.duree_conseillee(g), GVI.duree_conseillee({"genre": "vg_titre"}))

    def test_poser_et_inspecteur(self):
        from app.fenetre import Fenetre
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        from app import dialogues_effets_plus as DEP
        with mock.patch.object(DEP.GalerieGoodies, "exec", return_value=1), \
                mock.patch.object(DEP.GalerieGoodies, "choix", return_value="vg_liste"):
            ed.nouveau_goodie()
        g = ed.projet.goodies[-1]
        self.assertEqual(g["genre"], "vg_liste")
        self.assertEqual(g["options"]["kit"], "elegant")
        self.assertGreaterEqual(g["fin"] - g["debut"], 4.0)
        if hasattr(ed, "inspecteur") and hasattr(ed.inspecteur, "montrer_goodie"):
            ed.inspecteur.montrer_goodie(g)
        d = DEP.GalerieGoodies(ed, ed.params)
        d.famille.setCurrentIndex(d.famille.findData("vignette"))
        self.assertEqual(d.liste.count(), 5)
        d.liste.setCurrentRow(1)
        d._animer()
        d.done(0)


class Mannequin(unittest.TestCase):
    def scene(self, n=1, gestes=None):
        objets = [{"id": f"perso{k}", "forme": "mannequin", "couleur": "#334466", "fiche": "directrice",
                   "gestes": gestes or [{"t": 0, "geste": "salut"}, {"t": 2, "geste": "presente"}, {"t": 4, "geste": "marche"}],
                   "cles": [{"t": 0, "pos": [k, 0, 0], "rot": [0, 0, 0]}]} for k in range(n)]
        return {"duree": 6, "objets": objets + [{"id": "bureau", "forme": "cube"}], "principal": "perso0"}

    def test_deplier(self):
        s = B3.valider(self.scene())
        ids = [o["id"] for o in s["objets"]]
        self.assertIn("perso0_main_d", ids)
        self.assertEqual(len(ids), 28)                              # 27 pièces + le bureau
        racine = next(o for o in s["objets"] if o["id"] == "perso0")
        self.assertEqual(racine["forme"], "pivot")
        self.assertEqual(racine["fiche"], "directrice")
        self.assertEqual([g["geste"] for g in racine["mannequin"]["gestes"]], ["salut", "presente", "marche"])
        self.assertEqual(s["principal"], "perso0")
        coude = next(o for o in s["objets"] if o["id"] == "perso0_cou_d")
        self.assertGreater(len(coude["cles"]), 10)                  # salut et marche : allers-retours
        self.assertTrue(all(o["parent"] in ids for o in s["objets"] if o["parent"]))
        s2 = B3.valider(s)                                          # revalidé (fabriquer) : rien ne se déplie deux fois
        self.assertEqual(sorted(o["id"] for o in s2["objets"]), sorted(ids))
        r = B3.replier(s2)                                          # pour l'IA : un seul objet par personne
        self.assertEqual([o["forme"] for o in r["objets"]], ["mannequin", "cube"])
        self.assertEqual(B3.replier(B3.valider(r))["objets"], r["objets"])

    def test_limites_et_gestes(self):
        s = B3.valider(self.scene(6))
        formes = [o["forme"] for o in s["objets"] if not o.get("partie_de")]
        self.assertEqual(formes.count("pivot"), MQ.MAX_MANNEQUINS)
        self.assertEqual(formes.count("cylindre"), 2)               # au-delà : une simple silhouette
        for g in MQ.GESTES:
            for ph in (0, 1):
                self.assertTrue(all(abs(a) <= 180 for v in MQ._pose(g, ph).values() for a in v), g)
        self.assertEqual(MQ.gestes_valides([{"t": 2, "geste": "inconnu"}, {"t": 1, "geste": "montre"}], 6),
                         [(0.0, "debout"), (1.0, "montre")])
        s = B3.valider(self.scene(gestes=[{"t": 0, "geste": "assis"}]))
        b = next(o for o in s["objets"] if o["id"] == "perso0_bassin")
        self.assertLess(b["cles"][0]["pos"][2], 0.6)                # assis : le bassin descend

    def test_consigne(self):
        c = B3._consigne(1280, 720, 6, False) + B3._personnages([{"id": "directrice", "nom": "Directrice", "description": "x"}])
        self.assertIn('"mannequin"', c)
        self.assertIn("salut_militaire", c)
        self.assertIn("LIBRARY CHARACTERS", c)
        self.assertNotIn("{gestes}", c)

    def test_vraie_scene_bpy(self):
        try:
            import bpy  # noqa: F401
        except ImportError:
            self.skipTest("bpy absent")
        import bpy as B
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
        import blender_scene as BS
        s = B3.valider(self.scene())
        objets, cam = BS.construire(B, s)
        B.context.scene.frame_set(30)
        pos = BS.positions(B, objets, cam, 30)
        self.assertIn("perso0", pos)
        self.assertIsNone(B.data.objects["perso0"].data)            # la racine est un repère invisible


class Bibliotheque(unittest.TestCase):
    def setUp(self):
        from app.fenetre import Fenetre
        self.f = Fenetre()
        self.f.bienvenue = lambda *a, **k: None
        self.ed = self.f.nouveau_projet("16:9")
        self.d = tempfile.mkdtemp()
        from app import bibliotheque_creations as B
        B.garder(self.ed.params, "personnage", "Directrice", "tailleur bleu, cheveux courts", {"planche": png(self.d, "dir.png")})
        B.garder(self.ed.params, "personnage", "Paul Pilote", "uniforme", {"planche": png(self.d, "pil.png")})
        B.garder(self.ed.params, "objet", "Phimax A320", "avion", {"planche": png(self.d, "av.png")})

    def test_citee(self):
        b = MP.bibliotheque_citee(self.ed.params, "La DIRECTRICE salue, puis Paul arrive ; l'avion décolle.")
        self.assertEqual([x["nom"] for x in b], ["Directrice", "Paul Pilote"])
        self.assertTrue(all(os.path.exists(x["fiche"]) for x in b))
        self.assertEqual(MP.bibliotheque_citee(self.ed.params, "une secrétaire"), [])

    def test_preparer_dessiner_filmer(self):
        from app import ia
        biblio = MP.bibliotheque_citee(self.ed.params, "la directrice présente le Phimax A320")
        vu = {}

        def demander(params, consigne, texte, **k):
            vu["texte"] = texte
            return {"complexite": 2, "images": [{"id": "directrice", "en": "a director"}, {"id": "logo", "en": "logo"}],
                    "plans3d": [{"id": "plan", "en": "she presents", "duree": 5, "refs": ["directrice"]}]}
        with mock.patch.object(ia, "demander", demander):
            prep = MP.preparer(self.ed.params, {"description": "x"}, True, False, True, biblio)
        self.assertIn("MY LIBRARY", vu["texte"])
        img = prep["images"][0]
        self.assertEqual(img["nom_biblio"], "Directrice")
        self.assertNotIn("fiche", prep["images"][1])
        appels = {}

        def refs(params, consigne, images, **k):
            appels["refs"] = (consigne, images)
            return open(img["fiche"], "rb").read()
        with mock.patch.object(ia, "generer_image_refs", refs), mock.patch.object(ia, "generer_image", side_effect=AssertionError):
            r = MP.dessiner(self.ed.params, img, self.d)
        self.assertTrue(os.path.exists(r["chemin"]))
        self.assertEqual(appels["refs"][1], [img["fiche"]])
        self.assertIn("reference sheet", appels["refs"][0])
        images = {"directrice": dict(r, en="a director", fiche=img["fiche"], nom_biblio="Directrice", genre_biblio="personnage")}
        with mock.patch.object(B3, "ecrire", lambda p, d, t, du, **k: vu.__setitem__("persos", k.get("personnages")) or {}):
            MP.scene_plan3d(self.ed.params, prep["plans3d"][0], (1280, 720), self.d, images)
        self.assertEqual(vu["persos"][0]["id"], "directrice")
        from app import generateurs_video as GV
        envoi = {}
        with mock.patch.object(MP, "modele_guide", lambda p: dict(GV.guide("kling-o3-guide"))), \
                mock.patch.object(B3, "consigne_video", lambda *a: "c"), \
                mock.patch.object(GV, "generer_guide", lambda p, i, b, ch, *a, **k: envoi.__setitem__("ch", ch)):
            res = MP.filmer_plan3d(self.ed.params, prep["plans3d"][0], {"video": "b.mp4", "scene": {}, "positions": {}},
                                   images, self.d)
        self.assertEqual(envoi["ch"], [r["chemin"], img["fiche"]])         # le dessin, puis la fiche
        self.assertEqual(res["refs"], ["directrice"])

    def test_bouton_fenetre(self):
        dl = self.ed.animation_libre()
        dl._test_biblio = "Directrice"
        dl.description.setPlainText("Elle salue,")
        e = dl.citer_biblio()
        self.assertEqual(e["nom"], "Directrice")
        # 1.4.108 : sur sa propre ligne, dit comme un personnage (pas un mot collé au texte, que l'IA prenait pour un titre)
        t = dl.description.toPlainText()
        self.assertTrue(t.startswith("Elle salue,\n"))
        self.assertIn("Directrice (à utiliser, pas un texte à afficher)", t)
        dl.close()


class Raccord(unittest.TestCase):
    def video(self, d):
        from app import moteur
        ch = os.path.join(d, "v.mp4")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "color=red:s=320x180:d=2:r=30", "-f", "lavfi", "-i",
                       "color=blue:s=320x180:d=2:r=30", "-f", "lavfi", "-i", "sine=d=4", "-filter_complex",
                       "[0:v][1:v]concat=n=2:v=1[v]", "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                       "-shortest", ch])
        return ch

    def test_coupure_puis_fondu(self):
        d = tempfile.mkdtemp()
        v = self.video(d)
        anim = {"libre": {"videos_poses": [{"id": "p", "debut": 2.0, "duree": 2.0, "role": "plan"},
                                            {"id": "feu", "debut": 1.0, "duree": 1.0}]}}
        self.assertEqual(RC.instants(anim), [(2.0, "p", "entree"), (4.0, "p", "sortie")])
        c = RC.coupures(v, anim)
        self.assertEqual([(x["t"], x["sens"]) for x in c], [(2.0, "entree")])
        RC.fondre(v, [2.0])
        self.assertEqual(RC.coupures(v, anim), [])
        self.assertTrue(os.path.exists(os.path.join(d, "v_sans_fondu.mp4")))
        from app import moteur
        self.assertAlmostEqual(moteur.sonder(v)["duree"], 4.0, delta=0.1)
        depart = RC.image_a(os.path.join(d, "v_sans_fondu.mp4"), 2.0, os.path.join(d, "dep.png"))
        import cv2
        self.assertGreater(cv2.imread(depart)[5, 5, 2], 200)               # l'image d'avant : rouge

    def test_remedes(self):
        from app import generateurs_video as GV
        d = tempfile.mkdtemp()
        br = os.path.join(d, "brouillon_p.mp4")
        open(br, "wb").write(b"x")
        json.dump({"duree": 5, "taille": [1280, 720], "objets": [{"id": "a"}]}, open(os.path.join(d, "brouillon_p_scene.json"), "w"))
        anim = {"description": "un avion", "taille": [1280, 720],
                "libre": {"videos_poses": [{"id": "p", "debut": 3.0, "duree": 5.0, "role": "plan"}],
                          "ressources": {"images": {"avion": {"chemin": png(d, "a.png"), "en": "plane"}},
                                         "videos": {"p": {"chemin": os.path.join(d, "vid_p.mp4"), "duree": 5.0, "brouillon": br,
                                                          "refs": ["avion"], "en": "exploded", "positions": {}}}}}}
        cp = {"t": 3.0, "id": "p", "sens": "entree"}
        with mock.patch.object(MP, "modele_guide", lambda p: dict(GV.guide("kling-o3-guide"))):
            p2, p3 = RC.prix_remedes({}, anim, cp)
        self.assertGreater(p3, p2)
        appel = {}

        def filmer(params, plan, brouillon, images, dossier, *a, **k):
            appel.update(plan=plan, brouillon=brouillon, images=images)
            return {"chemin": os.path.join(dossier, "nouveau.mp4"), "duree": float(plan["duree"]), "role": "plan"}
        v = Raccord.video(self, d)
        with mock.patch.object(MP, "filmer_plan3d", filmer):
            RC.refaire_avec_depart({}, anim, cp, v, d)
        self.assertEqual(appel["plan"]["refs"][0], "depart")
        self.assertIn("START FRAME", appel["images"]["depart"]["en"])
        self.assertEqual(appel["brouillon"]["scene"]["taille"], [1280, 720])
        self.assertTrue(anim["libre"]["ressources"]["videos"]["p"]["chemin"].endswith("nouveau.mp4"))
        with mock.patch.object(MP, "filmer_plan3d", filmer):
            rq = RC.filmer_tout_3d({}, anim, cp, 3.0, {"video": br, "scene": {}}, "whole")
        self.assertEqual(appel["plan"]["duree"], 8)
        self.assertIn("3 s earlier", rq)

    def test_fenetre_propose(self):
        from app.fenetre import Fenetre
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        dl = ed.animation_libre()
        dl._test_oui = True
        a = {"taille": [1280, 720], "libre": {"videos_poses": [{"id": "p", "debut": 2.0, "duree": 3.0, "role": "plan"}]}}
        cp = {"t": 2.0, "id": "p", "sens": "entree"}
        with mock.patch.object(MP, "modele_guide", lambda p: None):
            self.assertIsNone(dl.proposer_raccord(a, "v.mp4", cp, "depart"))       # sans modèle : rien à proposer
        from app import generateurs_video as GV
        with mock.patch.object(MP, "modele_guide", lambda p: dict(GV.guide("kling-o3-guide"))), \
                mock.patch.object(type(dl), "_raccord_depart", lambda s, *x: "d"), \
                mock.patch.object(type(dl), "_raccord_tout3d", lambda s, *x: "t"):
            self.assertEqual(dl.proposer_raccord(a, "v.mp4", cp, "depart"), "d")
            self.assertEqual(dl.proposer_raccord(a, "v.mp4", cp, "tout3d"), "t")
            self.assertIsNone(dl.proposer_raccord(a, "v.mp4", cp))
        dl.close()


class MesImages(unittest.TestCase):
    """1.4.93 : mes images (telles quelles ou modèles à redessiner), et le choix des IA vidéo dans la fenêtre."""
    def test_preparer_et_dessiner(self):
        from app import ia
        d = tempfile.mkdtemp()
        logo, piper = png(d, "logo pilotes.png", "red"), png(d, "piper.jpg", "yellow")
        mes = MP.mes_images_valides([{"id": "logo pilotes", "chemin": logo, "role": "telle"},
                                     {"chemin": piper, "role": "modele"}, {"chemin": "/absent.png", "role": "telle"}])
        self.assertEqual([m["id"] for m in mes], ["logo_pilotes", "piper"])
        vu = {}

        def demander(params, consigne, texte, **k):
            vu["texte"] = texte
            return {"complexite": 1, "images": [{"id": "piper", "en": "the plane"}, {"id": "piste", "en": "runway"}]}
        with mock.patch.object(ia, "demander", demander):
            prep = MP.preparer({}, {"description": "avion", "mes_images": mes}, True, False)
        self.assertIn("MY IMAGES", vu["texte"])
        par = {i["id"]: i for i in prep["images"]}
        self.assertTrue(par["logo_pilotes"]["telle"])                      # oubliée par l'IA : ajoutée quand même
        self.assertEqual(par["piper"]["fiche"], piper)
        self.assertEqual(MP.prix(prep, "claude-sonnet")["dessins"], 2 * MP.PRIX_IMAGE)     # le logo est gratuit
        with mock.patch.object(ia, "generer_image", side_effect=AssertionError), \
                mock.patch.object(ia, "generer_image_refs", side_effect=AssertionError):
            r = MP.dessiner({}, par["logo_pilotes"], d)
        self.assertEqual((r["largeur"], r["hauteur"]), (80, 120))
        appel = {}
        with mock.patch.object(ia, "generer_image_refs", lambda p, c, im, **k: appel.update(c=c, im=im) or open(piper, "rb").read()):
            MP.dessiner({}, par["piper"], d)
        self.assertEqual(appel["im"], [piper])
        self.assertIn("Redraw EXACTLY", appel["c"])

    def test_fenetre(self):
        from app.fenetre import Fenetre
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        dl = ed.animation_libre()
        self.assertFalse(dl.liste_images.isVisible() and dl.liste_images.count())
        d = tempfile.mkdtemp()
        dl._test_role = "telle"
        dl._test_fond = False
        dl.ajouter_mon_image(png(d, "écusson.png"))
        dl._test_role = "modele"
        dl.ajouter_mon_image(png(d, "piper.png"))
        self.assertEqual(dl.liste_images.count(), 2)
        a = dl.lire()
        self.assertEqual([(m["id"], m["role"]) for m in a["mes_images"]], [("ecusson", "telle"), ("piper", "modele")])
        dl.liste_images.setCurrentRow(0)
        dl._test_role = "modele"
        dl.changer_role_image()
        self.assertEqual(dl.lire()["mes_images"][0]["role"], "modele")
        dl.retirer_mon_image()
        self.assertEqual(len(dl.lire()["mes_images"]), 1)
        dl.appliquer_anim(dict(a))
        self.assertEqual(dl.liste_images.count(), 2)
        self.assertGreaterEqual(dl.pro_guide_par.count(), 1)
        self.assertGreaterEqual(dl.pro_video_par.count(), 1)
        if dl.pro_guide_par.count() > 1:
            dl.pro_guide_par.setCurrentIndex(1)
            self.assertEqual(ed.params["motion_pro_guide"], dl.pro_guide_par.currentData())
        dl.close()


class BlenderPreferences(unittest.TestCase):
    """1.4.90 : Blender se télécharge depuis Préférences › IA locale, dans la file des téléchargements, comme les IA."""
    def test_cocher_telecharger_decocher_retirer(self):
        from app import blender as BL, telechargements as TL
        from app.preferences import DialoguePreferences
        from app.config import Parametres
        from PySide6.QtWidgets import QMessageBox, QWidget
        pa = Parametres()
        pa["synchro_secrets"] = False
        d0 = tempfile.mkdtemp()

        class FauxFen(QWidget):
            def telecharger_pack(self, k): pass
            def installer_ia(self, k): pass
            def voir_telechargements(self): self.vu = True
        fen = FauxFen()
        fen.telechargements = TL.GestionTelechargements(pa)
        appels = []

        def faux_installer(progression=None, arret=lambda: False):
            exe = os.path.join(d0, "blender", "5.3.1", "blender.exe" if BL._systeme() == "windows" else "blender")
            os.makedirs(os.path.dirname(exe), exist_ok=True)
            open(exe, "w").write("x")
            appels.append(1)
            progression and progression(1.0, "ok")
            return exe
        with mock.patch.object(BL, "dossier", lambda: os.path.join(d0, "blender")), \
                mock.patch.object(BL, "_installes_poste", lambda: []), \
                mock.patch.object(BL, "installer", faux_installer), \
                mock.patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            d = DialoguePreferences(fen, pa)
            self.assertFalse(d.case_blender.isChecked())
            self.assertTrue(d.case_blender.isEnabled())
            d.case_blender.setChecked(True)
            d.valider()
            fen.telechargements.attendre()
            app.processEvents()
            self.assertEqual(appels, [1])
            self.assertTrue(BL.installe_ici())
            t = next(x for x in fen.telechargements.travaux if x["cle"] == "blender")
            self.assertEqual(t["etat"], TL.FINI)
            d = DialoguePreferences(fen, pa)
            self.assertTrue(d.case_blender.isChecked())
            self.assertIn("✓", d.case_blender.text())
            d.case_blender.setChecked(False)
            d.valider()
            self.assertFalse(BL.installe_ici())
        with mock.patch.object(BL, "_installes_poste", lambda: ["/usr/bin/blender"]), \
                mock.patch.object(BL, "dossier", lambda: os.path.join(d0, "rien")):
            d = DialoguePreferences(fen, pa)
            self.assertFalse(d.case_blender.isEnabled())          # celui du poste : PhilCut n'y touche pas
            self.assertTrue(d.case_blender.isChecked())
            d.reject()


if __name__ == "__main__":
    unittest.main(verbosity=1)
