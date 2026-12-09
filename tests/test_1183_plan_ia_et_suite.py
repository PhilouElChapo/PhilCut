"""1.4.78 (Philippe, 09/12 16h11 : « Programme tout ») : effet sur un objet qui bouge, mise au point après coup, recherche
dans les rushes, mouvement de caméra d'un geste, relief 2,5D, courbes de vitesse, barre du bas, masque par couleur, modes
Log / HDR prévenus, retouche de peau, netteté, noms d'export, couleur par lettre et écriture de droite à gauche, liaison Grok."""
import os
import subprocess
import tempfile
import unittest
from unittest import mock

import commun
commun.application()
import cv2
import numpy as np
from app import courbes_vitesse as CV, effets as E, export, fiche, moteur, plan_ia as PI, recherche_rushes as R, titres as T
from app.projet import Projet, fin_clip

D = tempfile.mkdtemp()
VIDEO = commun.video_test(D, "a.mp4", duree=3)


def _projet():
    p = Projet()
    m = p.ajouter_media(VIDEO, moteur.sonder(VIDEO))
    p.ajouter_clip(m["id"])
    return p, m


def _texture(h=240, w=320):
    rng = np.random.default_rng(1)
    return (rng.random((h, w, 3)) * 255).astype(np.uint8)


def _netteté(img):
    return float(cv2.Laplacian(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var())


class EffetObjet(unittest.TestCase):
    def test_dedans_dehors(self):
        img = _texture()
        m = np.zeros(img.shape[:2], np.uint8)
        m[80:160, 100:220] = 255
        for e, _l in PI.EFFETS_OBJET:
            if e == "valeur":                                   # lui et le fond changent tous les deux
                v = PI.appliquer_objet(img, m, e, "dedans", 0.8, 0.0)
                self.assertGreater(v[110:130, 140:180].mean(), img[110:130, 140:180].mean())
                self.assertLess(v[:40, :60].mean(), img[:40, :60].mean())
                continue
            dedans = PI.appliquer_objet(img, m, e, "dedans", 0.8, 0.0)
            self.assertGreater(np.abs(dedans[110:130, 140:180].astype(int) - img[110:130, 140:180]).mean(), 3, e)
            self.assertLess(np.abs(dedans[:40, :60].astype(int) - img[:40, :60]).mean(), 1, e)
            dehors = PI.appliquer_objet(img, m, e, "dehors", 0.8, 0.0)
            self.assertLess(np.abs(dehors[110:130, 140:180].astype(int) - img[110:130, 140:180]).mean(), 1, e)
            self.assertGreater(np.abs(dehors[:40, :60].astype(int) - img[:40, :60]).mean(), 3, e)

    def test_passage(self):
        im, mk, out = (os.path.join(D, x) for x in ("im", "mk", "out"))
        os.makedirs(im)
        os.makedirs(mk)
        for k in range(3):
            cv2.imwrite(os.path.join(im, f"{k:05d}.jpg"), _texture())
            m = np.zeros((240, 320), np.uint8)
            m[50 + 10 * k:150, 60:200] = 255
            cv2.imwrite(os.path.join(mk, f"{k:05d}.png"), m)
        self.assertEqual(PI.traiter_objet(im, mk, out, "pixeliser", "dedans", 0.7, 0.3), 3)
        self.assertEqual(len(os.listdir(out)), 3)
        r = PI.remonter(out, 25, VIDEO, 0.0, 0.12, os.path.join(D, "objet.mp4"))
        self.assertGreater(float(moteur.sonder(r)["duree"]), 0.05)


class MiseAuPoint(unittest.TestCase):
    def test_net_au_point_flou_ailleurs(self):
        img = _texture()
        prof = np.zeros(img.shape[:2], np.float32)
        prof[:, 160:] = 1.0                                   # moitié droite proche, gauche lointaine
        net_droite = PI.flou_profondeur(img, prof, 1.0, 0.8)
        self.assertGreater(_netteté(net_droite[:, 200:]), 5 * _netteté(net_droite[:, :120]))
        net_gauche = PI.flou_profondeur(img, prof, 0.0, 0.8)
        self.assertGreater(_netteté(net_gauche[:, :120]), 5 * _netteté(net_gauche[:, 200:]))

    def test_bascule(self):
        prof = np.zeros((10, 10), np.float32)
        prof[:, 5:] = 1.0
        c = PI.cibles([(0, 0.1, 0.5), (10, 0.9, 0.5)], 11, lambda i: prof)
        self.assertAlmostEqual(c[0], 0.0)
        self.assertAlmostEqual(c[10], 1.0)
        self.assertTrue(all(a <= b for a, b in zip(c, c[1:])))
        self.assertAlmostEqual(c[5], 0.5, delta=0.01)

    def test_manque(self):
        with mock.patch.object(PI, "modele_profondeur", return_value=None):
            self.assertIn("Profondeur", PI.manque_profondeur({}))


class Vitesse(unittest.TestCase):
    def test_courbes(self):
        for k in list(CV.COURBES) + ["perso"]:
            p, m = _projet()
            m2 = p.ajouter_media(VIDEO, moteur.sonder(VIDEO))
            suivant = p.ajouter_clip(m2["id"])
            c = p.clips_piste("video")[0]
            v = CV.valeurs(k, [0.5, 1, 2, 1, 0.5])
            attendu = CV.duree_apres(c, v)
            plans = CV.appliquer(p, c, v, fluide=True)
            self.assertEqual(len(plans), len(v), k)
            self.assertAlmostEqual(fin_clip(plans[-1]) - plans[0]["debut"], attendu, delta=0.05)
            for a, b in zip(plans, plans[1:]):
                self.assertAlmostEqual(fin_clip(a), b["debut"], delta=1e-6)
            self.assertAlmostEqual(suivant["debut"], fin_clip(plans[-1]), delta=1e-6)
            self.assertTrue(any(e["id"] == "ralenti_fluide" for e in plans[np.argmin(v)]["effets"]))


class Filtres(unittest.TestCase):
    def _passe(self, f):
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", VIDEO, "-t", "1", "-vf", f, "-f", "null", "-"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, f + r.stderr[-400:])

    def test_camera(self):
        for g, _l in E.fiche("camera")["parametres"][0][4]:
            for c in E.COURBES_CAMERA:
                self._passe(E.filtre({"id": "camera", "params": {"geste": g, "courbe": c}},
                                     {"largeur": 640, "hauteur": 360, "cadence": 25, "duree": 1}))

    def test_masque_couleur_et_nettete(self):
        for mode in ("garder", "enlever", "changer", "renforcer"):
            f = E.filtre({"id": "masque_couleur", "params": {"mode": mode, "couleur": "#20c040"}}, {})
            if f is None:                                    # FFmpeg sans huesaturation (Linux ancien)
                self.assertFalse(moteur.filtre_disponible("huesaturation"))
                continue
            self._passe(f)
        for m in ("adaptative", "fine", "classique"):
            self._passe(E.filtre({"id": "nettete", "params": {"methode": m}}, {}))
        self.assertEqual(E.famille_couleur("#ff0000"), "r")
        self.assertEqual(E.famille_couleur("#0000ff"), "b")
        self.assertEqual(E.famille_couleur("#ffff00"), "y")

    def test_export_peau_et_compagnie(self):
        p, m = _projet()
        c = p.clips[0]
        c["effets"] = [{"id": "peau", "params": {}}, {"id": "masque_couleur", "params": {}}, {"id": "camera", "params": {}},
                       {"id": "nettete", "params": {}}]
        png = os.path.join(D, "peau.png")
        export.image_rendue(p, 1.0, png, largeur=640)
        self.assertTrue(os.path.getsize(png) > 1000)
        ex = export.Exportateur(p, os.path.join(D, "peau.mp4"), "whatsapp", qualite="allegee", encodeur="libx264", params={})
        ex.lancer()
        self.assertGreater(float(moteur.sonder(os.path.join(D, "peau.mp4"))["duree"]), 2.5)


class Relief(unittest.TestCase):
    def test_gestes(self):
        from app import creatif as CR
        img = _texture(180, 320)
        for mvt in ("glisse", "monte", "orbite", "recul", "vertigo", "avance"):
            s = CR.photo_3d(img, os.path.join(D, f"r_{mvt}.mp4"), 0.5, 12, mouvement=mvt, amplitude=0.08)
            self.assertGreater(float(moteur.sonder(s)["duree"]), 0.3, mvt)
        from app import effets_ia as EI
        ids = [e["id"] for e in EI.EFFETS] if hasattr(EI, "EFFETS") else []
        if ids:
            self.assertIn("v_relief_vertigo", ids)


class ModesCouleur(unittest.TestCase):
    def test_log(self):
        img = _texture()
        nb = cv2.cvtColor(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
        log = (nb.astype(np.float32) * 0.5 + 60).astype(np.uint8)        # noirs relevés, blancs tassés, terne
        self.assertTrue(fiche.ressemble_log(*fiche.mesure_log(log)))
        self.assertFalse(fiche.ressemble_log(*fiche.mesure_log(img)))
        self.assertEqual(fiche.mode_couleur(VIDEO, moteur.sonder(VIDEO)), "")
        self.assertIn("HDR", fiche.avertissement_mode("x", "hdr"))
        self.assertIn("Log", fiche.avertissement_mode("x", "log"))


class Titres(unittest.TestCase):
    def test_couleur_par_lettre(self):
        t = {"texte": "Bonjour", "debut": 0, "fin": 2, "couleur": "#ffffff", "couleurs_lettres": [[0, 3, "#ff0000"]]}
        ev = T._evenements(t, 1920, 1080, 30)[0]
        self.assertIn("{\\c&H000000FF}Bon{\\c&H00FFFFFF}jour", ev)
        t["animation"] = "machine"
        self.assertIn("\\c&H000000FF", T._evenements(t, 1920, 1080, 30)[0])

    def test_droite_a_gauche(self):
        self.assertTrue(T.droite_a_gauche("مرحبا"))
        self.assertTrue(T.droite_a_gauche("שלום"))
        self.assertFalse(T.droite_a_gauche("Bonjour"))
        self.assertEqual(T.police_pour("مرحبا", None), "Arial")
        self.assertEqual(T.police_pour("Bonjour", None), T.POLICE_DEFAUT)
        p, _m = _projet()
        p.titres.append({"texte": "مرحبا بكم", "debut": 0.2, "fin": 2.0, "couleur": "#ffffff"})
        png = os.path.join(D, "rtl.png")
        export.image_rendue(p, 1.0, png, largeur=640)
        self.assertTrue(os.path.exists(png))


class NomsExport(unittest.TestCase):
    def test_noms(self):
        d = tempfile.mkdtemp()
        a = export.nom_auto("Mon film", "projet", "youtube", d)
        self.assertEqual(os.path.basename(a), "Mon film.mp4")
        open(a, "w").close()
        self.assertEqual(os.path.basename(export.nom_auto("Mon film", "projet", "youtube", d)), "Mon film (2).mp4")
        v1 = export.nom_auto("Mon film", "projet_version", "youtube", d)
        open(v1, "w").close()
        self.assertEqual(os.path.basename(export.nom_auto("Mon film", "projet_version", "youtube", d)), "Mon film v2.mp4")
        self.assertIn("instagram", export.nom_auto("A/B", "projet_format_date", "instagram", d))
        self.assertNotIn("/B", os.path.basename(export.nom_auto("A/B", "projet", "x", d)))


class Recherche(unittest.TestCase):
    def test_dit_et_vu(self):
        p, m = _projet()
        m["mots"] = [[0.5, 0.8, "Regarde"], [0.9, 1.2, "le"], [1.3, 1.8, "décollage"], [2.0, 2.3, "magnifique"]]
        m["vu"] = [[2.5, "Un avion blanc sur la piste au coucher du soleil", "A white plane on the runway at sunset"]]
        r = R.chercher(p, "decollage")
        self.assertEqual(r[0]["genre"], "dit")
        self.assertAlmostEqual(r[0]["t"], 1.3)
        r = R.chercher(p, "coucher de soleil")
        self.assertEqual(r[0]["genre"], "vu")
        self.assertEqual(R.chercher(p, "sunset")[0]["t"], 2.5)
        self.assertEqual(R.chercher(p, "avions")[0]["genre"], "vu")              # pluriel trouvé
        self.assertEqual(R.chercher(p, "sous-marin"), [])
        self.assertAlmostEqual(R.instant_dans_montage(p, m["id"], 1.3), 1.3)
        self.assertEqual(R.instants(30)[:2], [1.25, 3.75])

    def test_decrire(self):
        p, m = _projet()
        rep = {"images": [{"i": 0, "fr": "Une mire de couleurs", "en": "colour test pattern"}]}
        with mock.patch("app.ia.demander", return_value=rep) as dem:
            R.decrire_media({}, m)
        self.assertEqual(m["vu"][0][1], "Une mire de couleurs")
        self.assertEqual(len(dem.call_args[0][3]), 1)                     # 3 s : une image
        self.assertNotIn(m, R.a_decrire(p))


class Liaison(unittest.TestCase):
    def test_grok(self):
        from app import liaison as L
        from app import dialogues_liaison as DL
        self.assertIn("grok", DL.MODES)
        self.assertIn("xAI", L.manque("grok", {}))
        self.assertGreater(L.prix_grok(5), 0.5)
        with mock.patch("app.generateurs_video.clef", return_value="k"), \
                mock.patch("app.generateurs_video.generer", return_value="x.mp4") as g:
            self.assertEqual(L.fabriquer("grok", "a.png", "b.png", "Fly over", "x.mp4", 4, {}), "x.mp4")
        kw = g.call_args[1]
        self.assertEqual(kw["image"], "a.png")
        self.assertEqual(kw["image_fin"], "b.png")


class Editeur(unittest.TestCase):
    def test_barre_et_dialogues(self):
        from app.config import Parametres
        pa = Parametres()
        pa.update(bienvenue_vue=True, maj_auto=False, synchro=False)
        pa.enregistrer()
        from app.fenetre import Fenetre
        f = Fenetre()
        f.show()
        ed = f.nouveau_projet("16:9")
        m = ed.projet.ajouter_media(VIDEO, moteur.sonder(VIDEO))
        c = ed.ajouter_a_la_timeline(m["id"])
        libs = [a[0] for a in ed.actions_contexte([c["id"]])]
        for x in ("Couper", "Vitesse", "Caméra", "Sur un objet…", "Mise au point…"):
            self.assertIn(x, libs)
        ed._maj_barre_ctx([c["id"]])
        self.assertTrue(ed.barre_ctx.isVisibleTo(ed))
        ed._maj_barre_ctx([])
        self.assertFalse(ed.barre_ctx.isVisibleTo(ed))
        n = len(ed.projet.clips)
        {a[0]: a[2] for a in ed.actions_contexte([c["id"]])}["Caméra"]()
        self.assertEqual(ed.projet.clip(c["id"])["effets"][-1]["id"], "camera")
        self.assertEqual(len(ed.projet.clips), n)
        from app.dialogues_plan_ia import DialogueEffetObjet, DialogueMiseAuPoint
        from app.dialogues_recherche_rushes import DialogueRechercheRushes
        for k in (DialogueEffetObjet, DialogueMiseAuPoint):
            d = k(ed, c)
            for t in d.taches:
                t.wait(30000)
            commun.application().processEvents()
            self.assertGreater(d.n, 10)
            d.close()
        d = DialogueRechercheRushes(ed)
        m["mots"] = [[1.0, 1.4, "bonjour"]]
        d.champ.setText("bonjour")
        d.chercher()
        self.assertEqual(d.liste.count(), 1)
        d.liste.setCurrentRow(0)
        d.aller()
        self.assertAlmostEqual(ed.timeline.position, 1.0, delta=0.05)
        d.close()
        from app.dialogues_video import DialogueTitre, DialogueVitesse, DialogueExport
        dt = DialogueTitre(ed, {"texte": "Salut", "debut": 0, "fin": 2, "couleur": "#ffffff"})
        dt._arc_en_ciel()
        self.assertEqual(len(dt.resultat()["couleurs_lettres"]), 5)
        dv = DialogueVitesse(ed, c)
        dv.courbe.setCurrentIndex(dv.courbe.findData("heros"))
        self.assertEqual(len(dv.valeurs_courbe()), 7)
        de = DialogueExport(ed, ed.projet, ed.params)
        de.modele_nom.setCurrentIndex(de.modele_nom.findData("projet_version"))
        self.assertTrue(de.chemin.text().endswith(" v1.mp4") or " v" in os.path.basename(de.chemin.text()))
        f.hide()


if __name__ == "__main__":
    unittest.main()
