"""1.4.163 : corrections relevées pendant l'essai du tarmac (19/12) : voix entraînée (pkg_resources, extrait silencieux),
mise à jour qui reprend, synchronisation espacée sans réseau, fiches en même temps, vérification des fiches sans
l'expression, questions lisibles, sauts d'image regroupés, comparaison choisie sous l'aperçu (prise reprise), figurants
acceptés, entrée dans le champ, retouche de la vraie photo de départ, journal des envois, fiches au format du moteur,
bibliothèque en arborescence."""
import io, json, os, shutil, sys, tempfile, threading, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import assistant_creation as A, generateurs_video as GV, moteur, pas_a_pas as PAP, sequence_ia as Q


def _attendre(cond, s=60):
    t = time.time()
    while time.time() - t < s:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.05)
    return False


class Voix(unittest.TestCase):
    def test_remplacant_pkg_resources(self):
        from app import pkg_resources_secours as P, labo_local as LL
        self.assertTrue(P.get_distribution("numpy").version)
        self.assertGreater(P.parse_version("1.10"), P.parse_version("1.9"))
        with self.assertRaises(P.DistributionNotFound):
            P.get_distribution("paquet-qui-n-existe-pas-1253")
        self.assertTrue(LL.manque_pkg_resources(["Traceback", "ModuleNotFoundError: No module named 'pkg_resources'"]))
        self.assertFalse(LL.manque_pkg_resources(["ModuleNotFoundError: No module named 'torch'"]))
        d = LL.dossier_secours()
        self.assertTrue(os.path.exists(os.path.join(d, "pkg_resources.py")))

    def test_nouvel_essai_avec_le_remplacant(self):
        from app import labo_local as LL
        appels = []

        def faux(genre, arguments, progression, arret, debut, fin, roles, secours=False):
            appels.append(secours)
            if not secours:
                raise LL._SansPkgResources("No module named 'pkg_resources'")
            return None
        with mock.patch.object(LL, "_lancer", faux):
            LL.lancer("voixchant", [])
        self.assertEqual(appels, [False, True])

    def test_extrait_qui_commence_par_un_silence(self):
        from app import voix_clone as VC
        d = tempfile.mkdtemp(prefix="philcut-t1253-")
        try:
            f = os.path.join(d, "voix.wav")
            moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono:d=40", "-f", "lavfi", "-i",
                           "sine=f=220:d=8:sample_rate=24000", "-filter_complex", "[0:a][1:a]concat=n=2:v=0:a=1[a]", "-map", "[a]",
                           f])
            a = VC.lire_reference(f)                       # les 30 premières secondes sont muettes
            self.assertGreater(a.size, 3 * VC.TAUX)
            vide = os.path.join(d, "vide.wav")
            moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono:d=10", vide])
            with self.assertRaises(VC.ErreurVoix):
                VC.lire_reference(vide)
        finally:
            shutil.rmtree(d, ignore_errors=True)


class _Reponse(io.BytesIO):
    def __init__(self, donnees, code, longueur, couper=None):
        super().__init__(donnees)
        self.status = code
        self.headers = {"Content-Length": str(longueur)}
        self._couper = couper

    def getcode(self):
        return self.status

    def read(self, n=-1):
        if self._couper is not None and self.tell() >= self._couper:
            raise ConnectionResetError("connexion coupée")
        return super().read(min(n, (self._couper - self.tell()) if self._couper is not None else n) if n > 0 else n)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class MiseAJour(unittest.TestCase):
    def test_reprend_apres_une_coupure(self):
        from app import mise_a_jour as M
        d = tempfile.mkdtemp(prefix="philcut-t1253-maj-")
        contenu = os.urandom(3_000_000)
        demandes = []

        def ouvrir(req, _t):
            rg = req.headers.get("Range")
            demandes.append(rg)
            if not rg:
                return _Reponse(contenu, 200, len(contenu), couper=1_200_000)
            debut = int(rg.split("=")[1].rstrip("-"))
            return _Reponse(contenu[debut:], 206, len(contenu) - debut)
        try:
            with mock.patch.object(M, "dossier_telechargement", lambda: d), \
                    mock.patch.object(M, "fichier_valide", lambda f: os.path.getsize(f) == len(contenu)):
                f = M.recuperer("https://x/releases/download/v9.9.9/PhilCut_Setup.exe", ouvrir=ouvrir, attente=lambda s: None)
            with open(f, "rb") as g:
                self.assertEqual(g.read(), contenu)
            self.assertEqual(demandes[0], None)
            self.assertTrue(demandes[1].startswith("bytes=1"))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_reseau_absent(self):
        from app import mise_a_jour as M
        d = tempfile.mkdtemp(prefix="philcut-t1253-maj-")

        def ouvrir(req, _t):
            raise OSError("getaddrinfo failed")
        try:
            with mock.patch.object(M, "dossier_telechargement", lambda: d):
                with self.assertRaises(RuntimeError) as e:
                    M.recuperer("https://x/releases/download/v9.9.9/PhilCut_Setup.exe", ouvrir=ouvrir, essais=3,
                                attente=lambda s: None)
            self.assertIn("reprendra", str(e.exception))
        finally:
            shutil.rmtree(d, ignore_errors=True)


class Synchro(unittest.TestCase):
    def test_essais_espaces_sans_reseau(self):
        from app.fenetre import Fenetre
        from app.reseau import erreur_reseau
        self.assertTrue(erreur_reseau(OSError("[Errno 11001] getaddrinfo failed")))
        self.assertFalse(erreur_reseau(ValueError("mot de passe refusé")))

        er = erreur_reseau

        class F:
            erreur_reseau = staticmethod(er)
        f = F()
        with mock.patch("app.journal.ecrire") as ecrire:
            self.assertTrue(Fenetre._synchro_resultat(f, OSError("getaddrinfo failed")))
            self.assertFalse(Fenetre._synchro_permise(f))
            Fenetre._synchro_resultat(f, OSError("getaddrinfo failed"))
            self.assertEqual(f._synchro_echecs, 2)
            self.assertEqual(ecrire.call_count, 1)                 # une seule ligne au journal pendant la coupure
            Fenetre._synchro_resultat(f, None)
            self.assertTrue(Fenetre._synchro_permise(f))
            self.assertEqual(ecrire.call_count, 2)                 # « réseau revenu »


class Fiches(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1253-f-")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def _png(self, nom):
        f = os.path.join(self.d, nom)
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=64x64", "-frames:v", "1", f])
        return f

    def test_en_meme_temps(self):
        seq = {"personnages": [dict(Q.personnage(f"P{k}"), planche=self._png(f"p{k}.png"), description="x") for k in range(5)],
               "plans": []}
        en_cours, maxi, verrou = [0], [0], threading.Lock()

        def planche(s, p, params):
            with verrou:
                en_cours[0] += 1
                maxi[0] = max(maxi[0], en_cours[0])
            time.sleep(0.3)
            with verrou:
                en_cours[0] -= 1
            p["planche_format"] = "muse"
        textes = []
        t0 = time.time()
        with mock.patch.object(Q, "planche_personnage", planche), mock.patch("app.journal.ecrire") as ecrire:
            n = Q.refaire_fiches_muse(seq, {}, lambda f, t="": textes.append(t))
        self.assertEqual(n, 5)
        self.assertGreater(maxi[0], 1)
        self.assertLess(time.time() - t0, 1.3)
        self.assertTrue(any("en cours" in t for t in textes))
        self.assertEqual(ecrire.call_count, 5)

    def test_expression_ignoree(self):
        p = {"nom": "Femme brune", "description": "grand sourire, cheveux bruns", "planche": self._png("f.png")}
        r = {"contradictions": [{"quoi": "expression", "texte": "grand sourire", "image": "neutre"},
                                {"quoi": "boucles d'oreilles", "texte": "une", "image": "deux"}],
             "description_corrigee": "expression neutre"}
        with mock.patch("app.ia.demander", return_value=r):
            v = A.verifier_fiche({}, p)
        self.assertEqual(v, {"contradictions": [], "description_corrigee": ""})
        r["contradictions"].append({"quoi": "cheveux", "texte": "bruns", "image": "blonds"})
        r["description_corrigee"] = "grand sourire, cheveux blonds"
        with mock.patch("app.ia.demander", return_value=r):
            v = A.verifier_fiche({}, p)
        self.assertEqual([c["quoi"] for c in v["contradictions"]], ["cheveux"])
        self.assertIn("EXPRESSION", A.CONSIGNE_FICHE)

    def test_format_du_moteur(self):
        vieux = self._png("planche_P.png")
        avant = os.path.join(self.d, "planche_P_avant_muse.png")
        shutil.copy(vieux, avant)
        p = dict(Q.personnage("P"), planche=vieux, planche_format="muse", format_fiche="muse", planches_avant=[avant],
                 description="x")
        q = dict(Q.personnage("Q"), planche=self._png("planche_Q.png"), planche_format="muse", format_fiche="muse",
                 description="y")
        seq = {"personnages": [p, q], "plans": [], "moteur": "grok-15-ref"}
        params = {"clef_xai": "x", "clef_fal": "f"}
        liste = Q.fiches_autre_format(seq, params, "grok-15-ref")
        self.assertEqual([(x["nom"], g) for x, g in liste], [("P", True), ("Q", False)])
        self.assertEqual(Q.fiches_autre_format(seq, params, "muse-2-ref"), [])
        refaites = []
        with mock.patch.object(Q, "planche_personnage", lambda s, x, pr: refaites.append(x["nom"])):
            n = Q.fiches_au_format(seq, params, "grok-15-ref")
        self.assertEqual((n, refaites), (1, ["Q"]))
        self.assertEqual((p["planche_format"], p["format_fiche"]), ("", ""))
        self.assertTrue(any(x.endswith("_muse.png") for x in p["planches_avant"]))


class Fenetres(unittest.TestCase):
    def test_question_sans_zone_qui_defile(self):
        from PySide6.QtWidgets import QMessageBox
        from app import ecran
        m = QMessageBox()
        m.setText("Avant de payer la vidéo, faire vérifier par l'IA que la description de chaque personne dit la même chose "
                  "que sa fiche (cheveux, coiffure, couvre-chef, tenue) ? " * 6)
        m.addButton("Oui", QMessageBox.YesRole)
        m.show()
        app.processEvents()
        ecran.ajuster(m)
        ecran._defilant(m, ecran.place(m))
        self.assertFalse(getattr(m, "_defilant", False))
        m.close()


class Sauts(unittest.TestCase):
    def test_regroupes(self):
        self.assertEqual(PAP.regrouper_sauts([3.29, 3.46, 6.12, 6.29, 6.46]), [(3.29, 3.46), (6.12, 6.46)])
        self.assertEqual(PAP.regrouper_sauts([]), [])

    def test_images_doublees_ne_sont_pas_des_sauts(self):
        d = tempfile.mkdtemp(prefix="philcut-t1253-s-")
        try:
            f = os.path.join(d, "v.mp4")
            # un mouvement régulier à 24 i/s remis à 30 i/s : une image sur quatre est doublée
            moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=24:d=4", "-vf", "fps=30",
                           "-pix_fmt", "yuv420p", f])
            self.assertEqual(PAP.sauts(f), [])
        finally:
            shutil.rmtree(d, ignore_errors=True)


class Figurants(unittest.TestCase):
    def _seq(self):
        seq = {"personnages": [dict(Q.personnage("Hôtesse"), genre="personne"), dict(Q.personnage("Pilote Maxime"), genre="personne"),
                               dict(Q.personnage("Femme brune"), genre="personne")], "plans": []}
        pl = Q.plan("Les deux femmes font un selfie ; les agents de piste chargent les bagages. L'hôtesse et le pilote Maxime "
                    "s'approchent et leur serrent la main.", ["Femme brune", "Hôtesse", "Pilote Maxime"], duree=8)
        seq["plans"].append(pl)
        return seq, pl

    def test_acceptes_et_entree_dans_le_champ(self):
        seq, pl = self._seq()
        self.assertFalse([r for r in A.relire_plans(seq) if "sans fiche" in r["probleme"]])
        pl["entrent"] = ["Hôtesse", "Pilote Maxime"]
        for texte in (Q.consigne_muse(seq, pl, traduire=False), Q.consigne_grok(seq, pl, traduire=False),
                      Q.consigne(seq, pl, traduire=False, courte=False)):
            self.assertIn("enter the frame naturally", texte)
            self.assertIn("Extras such as ground staff", texte)
            self.assertIn("Character A and Character B start just outside the first frame", texte)
        self.assertIn("main characters", Q.consigne_muse(seq, pl, traduire=False))

    def test_verification_du_depart(self):
        r = {"ok": False, "pourquoi": "l'hôtesse et le pilote ne sont pas sur l'image", "absents": ["Hôtesse", "pilote maxime"],
             "action_proposee": "Les deux femmes sourient ; deux agents de piste s'approchent et leur serrent la main."}
        with mock.patch("app.ia.demander", return_value=r) as dem:
            v = Q.depart_et_action({}, "/tmp/x.png", "L'hôtesse et le pilote Maxime s'approchent.", ["Hôtesse", "Pilote Maxime"])
        self.assertEqual(v["action_proposee"], "")                       # elle remplaçait les personnages : écartée
        self.assertEqual(v["absents"], ["Hôtesse", "Pilote Maxime"])
        self.assertIn("Hôtesse, Pilote Maxime", dem.call_args[0][1])
        self.assertIn("vraie vie", dem.call_args[0][1])
        r2 = {"ok": False, "pourquoi": "", "absents": ["Hôtesse"], "action_proposee": ""}
        with mock.patch("app.ia.demander", return_value=r2):
            self.assertTrue(Q.depart_et_action({}, "/tmp/x.png", "L'hôtesse arrive.", ["Hôtesse"])["ok"])


class PhotoDeDepart(unittest.TestCase):
    def test_retouche_de_la_vraie_photo(self):
        d = tempfile.mkdtemp(prefix="philcut-t1253-p-")
        try:
            photo = os.path.join(d, "WhatsApp Image.jpg")
            moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "color=c=blue:s=64x64", "-frames:v", "1", photo])
            fiche = os.path.join(d, "planche_h.png")
            shutil.copy(photo, fiche)
            seq = {"personnages": [dict(Q.personnage("Hôtesse"), planche=fiche), dict(Q.personnage("Femme brune"))], "plans": []}
            pl = Q.plan("L'hôtesse arrive.", ["Hôtesse", "Femme brune"], duree=8)
            pl["image"] = photo
            seq["plans"].append(pl)
            self.assertTrue(Q.depart_est_photo(seq, 0))
            pl2 = dict(pl, image=os.path.join(d, "plan01_depart_123.png"))
            shutil.copy(photo, pl2["image"])
            self.assertFalse(Q.depart_est_photo({"plans": [pl2]}, 0))
            with mock.patch.object(Q, "dossier", lambda s: d), \
                    mock.patch("app.ia.generer_image_refs", return_value=open(photo, "rb").read()) as gen:
                f = Q.retoucher_depart_photo(seq, 0, {}, "l'hôtesse debout au loin près de l'avion")
            refs, legendes = gen.call_args[0][2], gen.call_args[1]["legendes"]
            self.assertEqual(refs, [photo, fiche])
            self.assertEqual(legendes[0], "THE REAL PHOTO TO EDIT")
            self.assertIn("Keep it exactly as it is", gen.call_args[0][1])
            self.assertEqual(pl["image"], f)
            self.assertEqual(pl["images_avant"], [photo])
        finally:
            shutil.rmtree(d, ignore_errors=True)


class JournalDesEnvois(unittest.TestCase):
    def test_note(self):
        with mock.patch("app.journal.ecrire") as ecrire:
            GV.noter_envoi("muse-2-ref", "Shot.", 8, "/a/depart.png", [("Character A", ["/a/fiche_a.png"])], None, None)
        lignes = " ".join(c[0][1] for c in ecrire.call_args_list)
        self.assertIn("Character A = fiche_a.png", lignes)
        self.assertIn("départ depart.png", lignes)
        self.assertIn("consigne : Shot.", lignes)


class Comparaison(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1253-c-")
        self.video = os.path.join(self.d, "v.mp4")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x240:d=2:r=24", "-pix_fmt", "yuv420p", self.video])

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_prise_reprise_et_choix_sous_l_apercu(self):
        from app.fenetre import Fenetre
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        ed.params.update({"clef_fal": "f", "clef_xai": "x"})
        m = ed.projet.ajouter_media(self.video, moteur.sonder(self.video))
        c = ed.projet.ajouter_clip(m["id"], "video", 0.0)
        dl = ed.assistant_creation(c)
        dl.apercu.charger = lambda *a, **k: None
        dl.apercu.arreter = lambda: None
        dl.apercu.show = lambda: None
        deja = os.path.join(self.d, "deja_muse.mp4")
        shutil.copy(self.video, deja)
        pl = Q.plan("x", [], duree=5)
        pl.update(fichier=deja, fait_par="muse-2-ref")
        dl.seq["plans"] = [pl]
        dl.seq["moteur"] = "muse-2-ref"
        dl.l_plans.clear()
        dl.l_plans.addItem("1")
        dl.l_plans.setCurrentRow(0)
        dl._test_oui, dl._test_reutiliser = True, True
        faits = []

        def fab(s, i, params, mv, progression=None, arret=None):
            faits.append(mv)
            g = os.path.join(self.d, f"ui_{mv}.mp4")
            shutil.copy(self.video, g)
            return g
        with mock.patch.object(Q, "dossier", lambda s: self.d):
            dl.comparer_moteurs(fabriquer=fab)
            self.assertTrue(_attendre(lambda: dl.seq["plans"][0].get("comparaison", {}).get("moteurs")))
        self.assertEqual(faits, ["grok-15-ref"])                         # la prise Muse déjà faite est reprise
        self.assertEqual(dl.seq["plans"][0]["comparaison"]["fichiers"]["muse-2-ref"], deja)
        dl.pages.setCurrentIndex(dl.pages.count() - 1) if False else None
        dl._maj_comparaison()
        self.assertFalse(dl.b_garder_gauche.isHidden())                  # le choix attend sous l'aperçu
        self.assertIn("Muse", dl.b_garder_gauche.text())
        dl._garder_cote(1)
        self.assertEqual(dl.seq["plans"][0]["moteur_garde"], "grok-15-ref")
        self.assertEqual(dl.seq["plans"][0]["comparaison"]["choisi"], "grok-15-ref")
        dl._maj_comparaison()
        self.assertTrue(dl.b_garder_gauche.isHidden())
        dl.close()


class Bibliotheque(unittest.TestCase):
    def test_familles_et_arbre(self):
        from app import bibliotheque_creations as B
        from app.fenetre import Fenetre
        tous = [g for _k, _n, gs in B.FAMILLES for g in gs]
        self.assertEqual(sorted(tous), sorted(B.GENRES))
        self.assertEqual(B.famille("voix")[0], "musique")
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        B.garder(ed.params, "voix", "Voix d'essai 1253", "douce", None, {"role": "narration"})
        B.garder(ed.params, "objet", "Falcon d'essai 1253", "avion", None, None)
        dl = ed.bibliotheque_creations()
        dl.remplir()
        familles = [dl.arbre.topLevelItem(k) for k in range(dl.arbre.topLevelItemCount())]
        self.assertTrue(familles[0].text(0).startswith("Tout"))
        musique = next(x for x in familles if x.data(0, 0x0100) == ("famille", "musique"))
        dl.arbre.setCurrentItem(musique)
        noms = [dl.liste.item(k).text().split("\n")[0] for k in range(dl.liste.count())]
        self.assertIn("Voix d'essai 1253", noms)
        self.assertNotIn("Falcon d'essai 1253", noms)
        musique = next(dl.arbre.topLevelItem(k) for k in range(dl.arbre.topLevelItemCount())
                       if dl.arbre.topLevelItem(k).data(0, 0x0100) == ("famille", "musique"))   # l'arbre a été refait
        voix = next(musique.child(k) for k in range(musique.childCount()) if musique.child(k).data(0, 0x0100) == ("genre", "voix"))
        dl.arbre.setCurrentItem(voix)
        self.assertEqual(dl.filtre.currentData(), "voix")
        dl.close()


if __name__ == "__main__":
    unittest.main()
