"""1.4.231 (Philippe, 30/12) : les images ne se mélangent plus (fiche, gros plans, photos, lieu), chaque résultat va dans sa fiche."""
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun

APP = commun.application()
from app import assistant_creation as A, bibliotheque_creations as B, harmoniser as H, ia, images_fiche as IF, motion_pro as MP
from app import sequence_ia as Q
from app import dialogues_bibliotheque_creations as DB
from test_1292_images_refusees import png


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-test1300-")
        self.envois = []
        self.params = {"clef_gemini": "x"}

        def refs(_p, consigne, images, **_k):
            self.envois.append((consigne, [os.path.basename(i) for i in images], list(images)))
            return png(200 + len(self.envois) % 50)

        def seul(_p, consigne, **_k):
            self.envois.append((consigne, [], []))
            return png(100 + len(self.envois) % 50)
        for cible, nom, par in ((B, "dossier", lambda p: os.path.join(self.d, "biblio")), (ia, "generer_image_refs", refs),
                                (ia, "generer_image", seul), (ia, "max_refs_image", lambda *a, **k: 8),
                                (Q, "_anglais", lambda t, *a, **k: t), (Q, "dossier", lambda s: self.d)):
            m = mock.patch.object(cible, nom, par)
            m.start()
            self.addCleanup(m.stop)

    def f(self, nom, c, age=0):
        p = os.path.join(self.d, nom + ".png")
        with open(p, "wb") as x:
            x.write(png(c))
        if age:
            os.utime(p, (time.time() - age,) * 2)
        return p

    def manager(self, mode="invente", nom="Manager", **plus):
        f = {**{f"image{k}": self.f(f"image{k}", 20 * k, 900) for k in range(1, 6)}, "planche": self.f("planche", 150, 500),
             "gros_plan1": self.f("gros_plan1", 160, 400), "gros_plan2": self.f("gros_plan2", 170, 400)}
        return B.garder({}, "personnage", nom, "vingt ans", f, dict({"mode": mode, "accord": True}, **plus))

    def carte(self, e):
        c = B.vers_carte(e, {"type": "personne"})
        p = dict(Q.personnage(e["nom"], e["description"]), genre="personne", source="bibliotheque",
                 **{k: c[k] for k in ("planche", "images", "gros_plans", "mode", "biblio", "biblio_genre")})
        seq = Q.nouvelle()
        seq["personnages"], seq["plans"], seq["moteur"] = [p], [Q.plan(f"{e['nom']} marche.", [e["nom"]])], "muse-2-ref"
        return seq, p


class TestCeQuiPart(Base):
    def partent(self, seq):
        return [os.path.basename(x["image"]) for x in Q.references_proposees(seq, seq["plans"][0]) if x["propose"]]

    def test_invente_la_fiche_et_les_gros_plans_ia_partent_jamais_les_photos(self):
        e = self.manager()
        seq, p = self.carte(e)
        self.assertEqual(self.partent(seq), ["gros_plan1.png", "gros_plan2.png", "planche.png"])
        for r in ("gros_plan1", "gros_plan2"):
            e = B.retirer_fichier({}, e, r)
        self.assertEqual(self.partent(seq), ["planche.png"], "retirer les gros plans ne fait pas revenir les photos")
        self.assertIn("image1.png", [os.path.basename(x["image"]) for x in Q.references_proposees(seq, seq["plans"][0])], "elles se cochent encore")
        self.assertTrue(A.reprendre_de_bibliotheque({}, p))
        self.assertEqual(p["gros_plans"], [])

    def test_une_vraie_personne_garde_ses_photos(self):
        seq, _p = self.carte(self.manager("reel"))
        self.assertEqual(self.partent(seq), ["gros_plan1.png", "gros_plan2.png", "planche.png", "image1.png"], "comme avant")

    def test_de_cote_nulle_part_mais_jamais_efface(self):
        e = self.manager()
        seq, p = self.carte(e)
        e = IF.regler({}, e, "gros_plan1", False)
        self.assertEqual(self.partent(seq), ["gros_plan2.png", "planche.png"], "la création en cours suit la bibliothèque")
        self.assertIn("avant", [x["role"] for x in Q.references_proposees(seq, seq["plans"][0])])
        self.assertTrue(os.path.exists(e["fichiers"]["gros_plan1"]))
        self.assertEqual([os.path.basename(x) for x in MP.bibliotheque_citee({}, "Manager marche")[0]["gros_plans"]], ["gros_plan2.png"])
        e = IF.regler({}, e, "gros_plan1", True)
        self.assertEqual(self.partent(seq)[0], "gros_plan1.png")
        e = IF.regler({}, e, "gros_plan1", False)
        e = B.retirer_fichier({}, e, "gros_plan1")
        e = B.garder({}, "personnage", "Manager", "", {"gros_plan1": self.f("neuf", 33)}, None, e["id"])
        self.assertEqual(IF.de_cote(e), [], "un nouveau gros plan sous le même nom part")

    def test_les_vieilles_fiches_sont_signalees_pas_changees(self):
        e = B.garder({}, "personnage", "Ancien", "x", {"gros_plan1": self.f("g", 10, 5000), "planche": self.f("p", 20, 10)}, {"mode": "invente"})
        self.assertEqual([os.path.basename(x) for x in IF.gros_plans(e)], ["gros_plan1.png"], "rien n'est écarté sans le dire")
        self.assertEqual(IF.d_avant(e), ["gros_plan1"])
        self.assertEqual(H.coches(e), ["planche"], "mais Harmoniser part de la fiche neuve")

    def test_la_fiche_remplacee_est_a_la_corbeille(self):
        e = self.manager()
        with open(e["fichiers"]["planche"], "rb") as x:
            avant = x.read()
        B.garder({}, "personnage", "Manager", "", {"planche": self.f("neuve", 5)}, None, e["id"])
        coin = os.path.join(self.d, "biblio", "_corbeille", "_fichiers", "personnage", e["id"])
        with open(os.path.join(coin, os.listdir(coin)[0]), "rb") as x:
            self.assertEqual(x.read(), avant)

    def test_le_lieu_part_d_office(self):
        seq, _p = self.carte(self.manager())
        seq["lieux"] = [{"nom": "Bureau", "description": "", "planche": self.f("quatre", 60), "images": [self.f("vue", 70)]}]
        seq["plans"][0]["lieu"] = "Bureau"
        self.assertIn("vue.png", self.partent(seq))
        self.assertNotIn("quatre.png", self.partent(seq), "une vraie vue plutôt que la planche à quatre vues")
        seq["lieux"][0]["images"] = []
        self.assertIn("quatre.png", self.partent(seq))
        seq["moteur"] = "kling-o3-ref"
        self.assertNotIn("quatre.png", self.partent(seq), "un moteur aux places comptées : comme avant")


class TestLaFiche(Base):
    def fiche(self, **p):
        base = dict({"nom": "M", "description": "vingt ans", "genre": "personne"}, **p)
        Q.planche_personnage(Q.nouvelle(), base, self.params)
        return base, self.envois[-1]

    def test_toutes_les_photos_partent_meme_avec_une_tenue(self):
        photos = [self.f(f"image{k}", 20 * k) for k in range(1, 6)]
        _p, (c, noms, _i) = self.fiche(mode="inspire", images=photos, tenue={"id": "t", "en": "shirt", "image": self.f("tenue", 77)})
        self.assertEqual(noms, ["image1.png", "image2.png", "image3.png", "image4.png", "image5.png", "tenue.png"])
        self.assertIn("DESCRIPTION wins", c)

    def test_invente_avec_une_tenue_en_image_reste_invente(self):
        _p, (c, noms, _i) = self.fiche(mode="invente", images=[self.f("image1", 20)], tenue={"id": "t", "en": "shirt", "image": self.f("tenue", 77)})
        self.assertEqual(noms, ["tenue.png"])
        self.assertIn("INVENTED", c)
        self.assertNotIn("EXACTLY that same person", c)

    def test_changer_la_tenue_garde_le_visage_invente(self):
        gp = self.f("gros", 44)
        p, (c, noms, _i) = self.fiche(mode="invente", planche=self.f("actuelle", 55), planche_tenue="a", gros_plans=[gp],
                                      tenue={"id": "b", "en": "red dress", "image": self.f("tenue", 77)})
        self.assertEqual(noms, ["actuelle.png", "tenue.png"])
        self.assertIn("EXACTLY that same person", c)
        self.assertEqual(Q.gros_plans(p), [gp], "même visage : ses gros plans vont encore")

    def test_un_visage_neuf_dans_la_creation_ecarte_les_anciens(self):
        gp = self.f("gros", 44)
        p, _e = self.fiche(mode="invente", gros_plans=[gp])
        self.assertEqual(Q.gros_plans(p), [])
        self.assertTrue(os.path.exists(gp))


class TestHarmoniser(Base):
    def test_la_fiche_neuve_commande(self):
        e = self.manager()
        self.assertEqual(H.coches(e), ["gros_plan1", "gros_plan2"], "inventé : ses photos ne sont pas cochées")
        e = B.garder({}, "personnage", "Manager", "", None, {"de_cote": ["gros_plan1", "gros_plan2"]}, e["id"])
        self.assertEqual(H.sources(e)[0][1], "planche")
        self.assertEqual(H.coches(e), ["planche"])
        self.assertEqual(H.etat(e), "a_faire")
        vues = H.dessiner(self.params, e, [H.sources(e)[0][2]])
        self.assertEqual(self.envois[0][1], ["planche.png"], "aucun ancien visage ne part")
        e = H.garder({}, e, vues, ["planche"])
        self.assertEqual([os.path.basename(x) for x in IF.gros_plans(e)], [f"gros_plan_video{k}.png" for k in (1, 2, 3)])
        self.assertEqual(H.etat(e), "faite")


class TestLaBonneFiche(Base):
    def ouvrir(self):
        from types import SimpleNamespace
        from PySide6.QtWidgets import QWidget
        w = QWidget()
        w.params, w.projet = self.params, SimpleNamespace()
        d = DB.DialogueBibliothequeCreations(w)
        d._test_oui = True
        self.garde = w, d
        return d

    def attendre(self, d, secondes=20):
        fin = time.time() + secondes
        while time.time() < fin:
            APP.processEvents()
            if not d._en_calcul():
                for _k in range(20):
                    APP.processEvents()
                    time.sleep(0.005)
                if not d._en_calcul():
                    return
            time.sleep(0.01)
        self.fail("calcul sans fin")

    def test_changer_de_fiche_pendant_le_calcul(self):
        a, b = self.manager(nom="Manager"), B.garder({}, "personnage", "Secrétaire", "blonde", {"planche": self.f("sec", 12)}, {"mode": "invente"})
        with open(b["fichiers"]["planche"], "rb") as x:
            avant = x.read()
        d = self.ouvrir()
        d.remplir(a["id"])
        d.faire_fiche()
        d.remplir(b["id"])
        d.desc.mettre("blonde, en train d'être corrigée")
        self.attendre(d)
        with open(B.lire({}, "personnage", b["id"])["fichiers"]["planche"], "rb") as x:
            self.assertEqual(x.read(), avant, "la fiche ouverte n'est pas touchée")
        self.assertEqual(d.courante["id"], b["id"])
        self.assertIn("corrigée", d.desc.texte(), "ni ce qu'on y écrit")
        m = B.lire({}, "personnage", a["id"])
        self.assertEqual(m["description"], "vingt ans")
        self.assertEqual(sorted(IF.de_cote(m)), ["gros_plan1", "gros_plan2"])
        self.assertIn("Manager", d.etat.text())

    def test_fiche_refaite_puis_ses_trois_gros_plans(self):
        a = self.manager()
        d = self.ouvrir()
        d._test_vues = True
        d.remplir(a["id"])
        d.faire_fiche()
        self.attendre(d)
        time.sleep(0.05)
        self.attendre(d)
        m = B.lire({}, "personnage", a["id"])
        self.assertEqual([os.path.basename(x) for x in IF.gros_plans(m)], [f"gros_plan_video{k}.png" for k in (1, 2, 3)])
        self.assertEqual(self.envois[0][1], [], "inventé : la fiche se fait d'après la description seule")
        self.assertEqual(self.envois[1][1], ["planche.png"])
        self.assertTrue(os.path.exists(m["fichiers"]["gros_plan1"]))

    def test_meme_visage(self):
        a = self.manager()
        d = self.ouvrir()
        d._test_visage = "meme"
        d.remplir(a["id"])
        d.faire_fiche()
        self.attendre(d)
        self.assertEqual(self.envois[0][1], ["actuelle.png"])
        self.assertEqual(IF.de_cote(B.lire({}, "personnage", a["id"])), [])


    def test_une_photo_ajoutee_ne_change_pas_un_invente(self):
        a = self.manager()
        d = self.ouvrir()
        d.remplir(a["id"])
        d._mode_reel()
        self.assertEqual(d.extra["mode"].currentData(), "invente")
        d._garder_gros_plan(self.f("photo_de_pres", 99), True)
        self.assertEqual(IF.de_cote(d.courante), ["gros_plan3"])
        v = B.garder({}, "personnage", "Vierge", "")
        d.remplir(v["id"])
        d._mode_reel()
        self.assertEqual(d.extra["mode"].currentData(), "reel", "une fiche encore vide : comme avant")


class TestDepartEtContinuite(Base):
    def test_image_de_depart_d_avant(self):
        e = self.manager()
        seq, p = self.carte(e)
        seq["plans"][0]["image"] = Q.image_depart(seq, 0, self.params)
        self.assertEqual(IF.depart_perime(seq, 0), [])
        B.garder({}, "personnage", "Manager", "", {"planche": self.f("neuve", 5)}, None, e["id"])
        self.assertEqual(IF.depart_perime(seq, 0), ["Manager"])

    def test_la_continuite_suit_les_plans(self):
        seq = Q.nouvelle()
        seq["plans"] = [Q.plan("a", []), Q.plan("a", []), Q.plan("a", [])]
        seq["continuite"] = {"texte": "• ordinateur : ouvert"}
        seq["plans"][1]["continuite"] = "• ordinateur : fermé"
        self.assertEqual([Q.continuite(seq, x).split()[-1] for x in seq["plans"]], ["ouvert", "fermé", "fermé"])
        self.assertIn("fermé", Q.consigne(seq, seq["plans"][2], self.params))
        self.assertIn("ouvert", Q.consigne(seq, seq["plans"][0], self.params))


class TestNomPartiel(Base):
    def test_directrice_pour_directrice_phimax(self):
        from app.dialogues_assistant_creation import DialogueAssistant as D
        a = B.garder({}, "personnage", "Directrice Phimax", "x", {"planche": self.f("p", 5)}, {"mode": "invente"})
        o = mock.Mock(spec=["params", "seq", "_noms_des_cartes"])
        o.params, o.seq = {}, {}
        o._noms_des_cartes = lambda: []
        for t in ("La Directrice entre", "la directrice entre", "DIRECTRICE"):
            self.assertEqual([x[0] for x in D._noms_du_recit(o, t)], ["Directrice Phimax"], t)
            self.assertEqual([x["nom"] for x in D._biblio_sans_carte(o, t)], ["Directrice Phimax"], t)
        self.assertEqual(len(D._noms_du_recit(o, "La Directrice Phimax entre")), 1)
        b = B.garder({}, "personnage", "Directrice Paris", "x", {"planche": self.f("q", 6)}, {"mode": "invente"})
        o = mock.Mock(spec=["params", "seq", "_noms_des_cartes", "w_choix_noms", "_montrer_choix_noms"])
        o.params, o.seq = {}, {"choix_biblio": {"directrice": a["id"]}}
        o._noms_des_cartes = lambda: []
        self.assertEqual([x[0] for x in D._noms_du_recit(o, "La directrice")], ["Directrice Phimax"], "celle qui a été choisie")
        self.assertEqual({i for _n, i in o._montrer_choix_noms.call_args[0][0]["directrice"][1]}, {a["id"], b["id"]})


if __name__ == "__main__":
    unittest.main()
