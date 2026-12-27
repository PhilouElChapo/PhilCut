"""Boite aux lettres de PhilCut sur un emplacement de synchronisation : Drive « en direct » (sans l'application de
bureau), NAS (Synology, WebDAV), FTP ou dossier reseau. Le dossier PhilCut est cree dans le dossier du compte.

Le dossier PhilCut du Drive (session, correspondances, preferences, sauvegarde des tampons et signatures)
est recopie dans un dossier miroir local ; le reste de PhilCut lit et ecrit ce miroir comme un dossier
synchronise ordinaire. synchroniser() rapproche les deux, dans les deux sens :
  - fichier modifie d'un seul cote : il est recopie de l'autre ;
  - fichier modifie des deux cotes : les fichiers JSON sont fusionnes (chaque poste garde sa partie),
    les autres prennent la version la plus recente ;
  - fichier supprime d'un cote depuis la derniere synchro : supprime de l'autre.
"""
import json, os, posixpath, threading, time
from . import distant
from .langue import _

_VERROU = threading.RLock()          # jamais deux synchros en meme temps (demarrage, minute, envoi immediat...)
RECEPTIONS = ("recevoir", "fusionner", "supprimer_ici")
# envois de routine (chaque minute, a la fermeture) : ce poste envoie ses changements ; la session et les reglages
# modifies des deux cotes sont fusionnes (chaque poste garde sa partie), sinon ils resteraient bloques
ENVOIS = {"envoyer", "fusionner:session.json", "fusionner:preferences.json"}

RACINE_DISTANTE = "/PhilCut"


TEMPORAIRES = (".distant", ".tmp", ".part", ".part0", ".part1", ".part2", ".part3")      # 1.4.220 : .part0… partaient sur le Drive
LOURDS = (".pth",)          # 1.4.220 : modèles de voix (400 Mo) : jamais ici, voir synchro_modeles (au choix, au repos, par morceaux)


def journal(texte):
    try:
        from .distant import DISCRET
        if getattr(DISCRET, "actif", False) and " 0 reçu(s), 0 envoyé(s)" in texte:
            return                                      # verification de chaque minute sans changement : rien a noter
    except Exception:
        pass
    try:
        from .journal import ecrire
        ecrire("synchro", texte)
    except Exception:
        pass


def sans_demander(rel):
    """1.4.183 (Philippe, 22/12 : la même fiche « modifiée des deux côtés » proposée sans cesse) : une fiche de la bibliothèque
    de créations changée sur deux postes est réunie d'office (rien ne se perd) ; aucune fenêtre."""
    return rel.startswith("creations_partagees/") and rel.endswith(".json")


def racine_distante(compte):
    if compte.get("_racine"):                          # compte des rushes : le dossier d'échange choisi (0.9.42)
        return "/" + "/".join(p for p in compte["_racine"].split("/") if p)
    return posixpath.join(compte.get("dossier") or "/", "PhilCut")


def libelle_compte(c):
    return distant.libelle(c)


def compte_drive(params):
    """Compte choisi comme emplacement de synchronisation (Drive en direct, NAS, FTP...), ou None."""
    cid = params.get("drive_compte")
    return next((c for c in params.get("comptes", []) if c["id"] == cid and c["type"] in distant.TYPES), None)


def dossier_miroir(compte):
    from .config import dossier_donnees
    d = os.path.join(dossier_donnees(), "miroir", compte["id"])
    os.makedirs(os.path.join(d, "PhilCut"), exist_ok=True)
    return d


def _date(v):
    return (v.get("maj") or v.get("date") or "") if isinstance(v, dict) else ""


def _md5(chemin):
    import hashlib
    h = hashlib.md5()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def _empreinte(chemin):
    import hashlib
    h = hashlib.sha1()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


# listes fusionnees element par element (aucune ne remplace l'autre) : cle de l'element, liste des retraits voulus
UNIONS = {"identites": ("id", "identites_supprimees"), "certificats_approuves": ("empreinte", "certificats_retires"),
          "comptes_mail": ("id", "comptes_mail_retires"), "carnet": ("email", "carnet_retires")}
RETRAITS = tuple(v[1] for v in UNIONS.values())


def unir(cle, local, autre, retires=()):
    """Union de deux listes d'elements (identites, certificats) : ceux des deux postes, sauf ceux retires
    expres ; pour un meme element, celui d'ici gagne, sauf s'il n'est qu'une identite a deverrouiller."""
    champ = UNIONS[cle][0]
    out, ordre = {}, []
    for x in list(autre or []) + list(local or []):
        if not isinstance(x, dict) or not x.get(champ):
            continue
        k = x[champ]
        if k not in out:
            ordre.append(k)
        if k in out and x.get("orpheline") and not out[k].get("orpheline"):
            continue
        if k in out and (out[k].get("maj") or "") > (x.get("maj") or ""):
            continue                                 # modifie plus recemment sur l'autre poste : on le garde
        out[k] = x
    retires = set(retires or ())
    res = [out[k] for k in ordre if k not in retires]
    if cle == "identites":
        res = _sans_doublons(res)
    return res


def _sans_doublons(ids):
    """Meme ID importe sur deux postes (meme certificat, deux numeros) : une seule ligne, qui retient l'autre
    numero (alias) ; une seule identite par defaut."""
    par_emp, out = {}, []
    for e in ids:
        emp = e.get("empreinte")
        if not emp:
            out.append(e)
            continue
        if emp in par_emp:
            garde = par_emp[emp]
            autre = e
            # on prefere celle dont le fichier voyage (.pfx) a une reference au magasin Windows d'un seul poste
            if garde.get("windows") and not autre.get("windows"):
                garde, autre = autre, garde
                out[out.index(par_emp[emp])] = garde
                par_emp[emp] = garde
            garde = dict(garde, alias=sorted(set(garde.get("alias") or []) | set(autre.get("alias") or []) | {autre["id"]}))
            garde["defaut"] = bool(garde.get("defaut") or autre.get("defaut"))
            out[out.index(par_emp[emp])] = garde
            par_emp[emp] = garde
            continue
        par_emp[emp] = e
        out.append(e)
    vu = False
    for i, e in enumerate(out):
        if e.get("defaut"):
            if vu:
                out[i] = dict(e, defaut=False)
            vu = True
    return out


def _fusion(local, dist):
    """Fusion de deux JSON : union des clefs ; conflit -> la valeur la plus recente (champ maj/date),
    dictionnaires sans date fusionnes recursivement, listes « supprimes » et « elements » reunies."""
    if not isinstance(local, dict) or not isinstance(dist, dict):
        return local
    out = dict(dist)
    for k, v in local.items():
        w = dist.get(k)
        if w is None:
            out[k] = v
        elif k == "supprimes" and isinstance(v, list) and isinstance(w, list):
            out[k] = sorted(set(v) | set(w))
        elif k == "elements" and isinstance(v, list) and isinstance(w, list):
            vus = {}
            for x in w + v:
                vus[x.get("hash") or x.get("id")] = x
            out[k] = list(vus.values())
        elif k in UNIONS and isinstance(v, list) and isinstance(w, list):
            out[k] = unir(k, v, w)
        elif k in RETRAITS and isinstance(v, list) and isinstance(w, list):
            out[k] = sorted(set(v) | set(w))
        elif isinstance(v, dict) and isinstance(w, dict):
            if _date(v) or _date(w):
                out[k] = v if _date(v) >= _date(w) else w
            else:
                out[k] = _fusion(v, w)
        else:
            out[k] = v
    for k, (_c, ret) in UNIONS.items():                 # retraits voulus : appliques apres la fusion
        if isinstance(out.get(k), list) and out.get(ret):
            out[k] = unir(k, out[k], [], out[ret])
    return out


def planifier(params, compte=None, emplacement=None):
    """Ce que ferait la synchronisation, sans rien changer : [{rel, action, taille, date}].
    action : « recevoir », « envoyer », « fusionner » (modifie des deux cotes) ou « supprimer_ici »."""
    plan = []
    synchroniser(params, compte, emplacement, plan=plan)
    return plan


def synchroniser(params, compte=None, emplacement=None, choix=None, sens=None, plan=None):
    """Renvoie (recus, envoyes). Leve distant.ErreurDistant si le Drive est injoignable.
    choix : ensemble des fichiers (rel) a traiter, None = tous ; sens : actions permises (ex. {"envoyer"}), None = toutes ;
    ce qui n'est pas traite reste en attente pour la fois suivante. plan : liste a remplir sans rien faire."""
    compte = compte or compte_drive(params)
    if not compte:
        return 0, 0
    with _VERROU:
        return _synchroniser(params, compte, emplacement, choix, sens, plan)


ECHECS = {}                # 1.4.18 : {rel: (nombre d'échecs, prochain essai)} : un envoi qui échoue n'est plus retenté
                           # chaque minute, ni ne bloque les autres fichiers ; 1, 2, 4… minutes, au plus une heure


def _differe(rel):
    n, quand = ECHECS.get(rel, (0, 0))
    import time
    return n and time.time() < quand


def _echec(rel, err):
    import time
    n = ECHECS.get(rel, (0, 0))[0] + 1
    ECHECS[rel] = (n, time.time() + min(3600, 60 * 2 ** (n - 1)))
    journal(f"envoi de {rel} impossible ({err}) ; essai n° {n}, le prochain dans {min(60, 2 ** (n - 1))} min")


_JOURNAL = []              # ce qu'a fait la dernière synchronisation : [(« envoye » | « recu », chemin relatif)]
HISTORIQUE = []            # les dernières synchronisations : [{quand, lieu, fichiers}] (0.9.31)


def _synchroniser(params, compte, emplacement, choix, sens, plan):
    _JOURNAL.clear()
    try:
        return _synchroniser_vrai(params, compte, emplacement, choix, sens, plan)
    finally:
        if plan is None and _JOURNAL:
            import datetime
            HISTORIQUE.insert(0, {"quand": datetime.datetime.now().strftime("%H:%M:%S"), "lieu": libelle_compte(compte),
                                  "fichiers": list(_JOURNAL)})
            del HISTORIQUE[30:]


EXPLICATIONS = {"preferences.json": "Vos réglages communs à tous vos postes (thème, langue, dossiers, préférences de PhilCut).",
                "session.json": "Les projets ouverts et récents de ce poste, pour les retrouver sur vos autres postes.",
                "tampons": "Votre bibliothèque de tampons et d'extraits.", "apprentissage": "Ce que PhilCut retient de vos choix (assistant).",
                "mes_points.json": "Vos points enregistrés sur la carte (aviation).",
                "creations_partagees": "Votre bibliothèque de créations : personnages, lieux, voix, styles, musiques (partagée avec les logiciels PhilFactory).", "effets_perso.json": "Vos effets et phrases IA personnels."}


def expliquer(rel):
    """Ce qu'est un fichier synchronisé, en clair."""
    tete = rel.split("/")[0]
    return _(EXPLICATIONS.get(rel) or EXPLICATIONS.get(tete) or EXPLICATIONS.get(rel.split("/")[-1]) or "Fichier de PhilCut.")


def _change_ici(local_racine, etat):
    """Un fichier local nouveau ou modifié (heure différente de celle notée), ou un envoi en attente dont l'heure est venue."""
    import time
    if any(time.time() >= q for _n, q in ECHECS.values()):
        return True
    for d, _sd, fichiers in os.walk(local_racine):
        for nom in fichiers:
            if nom.endswith(TEMPORAIRES + LOURDS):
                continue
            ch = os.path.join(d, nom)
            rel = os.path.relpath(ch, local_racine).replace(os.sep, "/")
            avant = etat.get(rel)
            if not avant or abs(os.path.getmtime(ch) - float(avant.get("local") or 0)) > 1e-3:
                return True
    return False


def _synchroniser_vrai(params, compte, emplacement, choix, sens, plan):
    e = emplacement or distant.emplacement(compte)
    base = dossier_miroir(compte)
    local_racine = os.path.join(base, "Rushes" if compte.get("_racine") else "PhilCut")   # rushes : copie locale à part
    chemin_etat = os.path.join(base, "etat.json")
    if compte.get("_racine"):                          # un état par dossier d'échange : changer de dossier repart de zéro
        import hashlib
        chemin_etat = os.path.join(base, "etat_" + hashlib.sha1(racine_distante(compte).encode()).hexdigest()[:10] + ".json")
    try:
        with open(chemin_etat, encoding="utf-8") as f:
            etat = json.load(f)
    except (OSError, ValueError):
        etat = {}
    nouvel_etat, recus, envoyes = {}, 0, 0
    RACINE_DISTANTE = racine_distante(compte)
    if plan is None and sens is not None and sens <= ENVOIS and not _change_ici(local_racine, etat):
        return 0, 0                                    # 1.4.18 : rien de neuf ici : le Drive n'est même pas interrogé

    def local_de(rel):
        return os.path.join(local_racine, *rel.split("/"))

    def parcourir(rel_dossier):
        nonlocal recus, envoyes
        distants = e.modifies(posixpath.join(RACINE_DISTANTE, rel_dossier) if rel_dossier else RACINE_DISTANTE)
        ld = local_de(rel_dossier) if rel_dossier else local_racine
        os.makedirs(ld, exist_ok=True)
        locaux = {n for n in os.listdir(ld)}
        for nom in sorted(set(distants) | locaux):
            if nom.endswith(TEMPORAIRES):            # restes d'un transfert interrompu : jamais envoyes ni recus
                if nom in locaux and nom not in distants:
                    try:
                        os.remove(local_de(f"{rel_dossier}/{nom}" if rel_dossier else nom))
                    except OSError:
                        pass
                continue
            rel = f"{rel_dossier}/{nom}" if rel_dossier else nom
            lp = local_de(rel)
            dp = posixpath.join(RACINE_DISTANTE, rel)
            d = distants.get(nom)
            if (d and d[2]) or (not d and os.path.isdir(lp)):
                parcourir(rel)               # les dossiers manquants sur le Drive sont crees au premier envoi
                continue
            avant = etat.get(rel, {})
            if nom.endswith(LOURDS):
                if avant:
                    nouvel_etat[rel] = avant
                continue
            l_mtime = os.path.getmtime(lp) if os.path.exists(lp) else None
            # l'heure seule ne suffit pas (horloge des fichiers grossiere sous Windows) : on compare aussi l'empreinte
            # l'empreinte decide : un fichier reecrit a l'identique (heure changee) n'est pas un changement
            local_modifie = l_mtime is not None and _empreinte(lp) != avant.get("empreinte")
            distant_modifie = d is not None and d[1] != avant.get("distant")
            # 1.1.18 (Philippe, 22/11 23h09 : la même fiche « modifiée des deux côtés » proposée à chaque synchronisation) :
            # quand le Drive donne l'empreinte MD5 et qu'elle est celle du fichier d'ici, les deux sont identiques : rien à faire
            if d is not None and l_mtime is not None and (local_modifie or distant_modifie) and len(d) > 3 and d[3] \
                    and d[3] == _md5(lp):
                nouvel_etat[rel] = {"local": l_mtime, "empreinte": _empreinte(lp), "distant": d[1]}
                continue
            if d is None and l_mtime is None:
                continue
            # decision
            if d is None:
                action = "supprimer_ici" if (avant.get("distant") and not local_modifie) else "envoyer"
            elif l_mtime is None:
                action = None if (avant.get("local") and not distant_modifie) else "recevoir"
            elif local_modifie and distant_modifie:
                action = "fusionner" if nom.endswith(".json") else "recevoir"
            elif distant_modifie:
                action = "recevoir"
            elif local_modifie:
                action = "envoyer"
            else:
                action = None
            if action and (plan is not None or (choix is not None and rel not in choix) or (sens is not None and action not in sens and f"{action}:{rel}" not in sens
                                                                                           and not (action == "fusionner" and sans_demander(rel)))):
                if plan is not None:
                    plan.append({"rel": rel, "action": action, "taille": (d[0] if d else (os.path.getsize(lp) if l_mtime else 0)),
                                 "date": d[1] if d else ""})
                if avant:
                    nouvel_etat[rel] = avant                # en attente : propose a nouveau la prochaine fois
                continue
            envoye = False
            if action == "envoyer" and _differe(rel):       # 1.4.18 : en attente après un échec
                if avant:
                    nouvel_etat[rel] = avant
                continue
            if d is None:                                   # absent du Drive
                if avant.get("distant") and not local_modifie:
                    os.remove(lp)                           # supprime ailleurs
                    continue
                try:
                    e.envoyer(lp, dp)
                except Exception as err:                    # noqa: BLE001 : les autres fichiers passent quand même
                    _echec(rel, err)
                    if avant:
                        nouvel_etat[rel] = avant
                    continue
                ECHECS.pop(rel, None)
                envoyes += 1
                _JOURNAL.append(("envoye", rel))
                envoye = True
            elif l_mtime is None:                           # absent ici
                if avant.get("local") and not distant_modifie:
                    # supprimé ici : on laisse (pas de suppression distante) ; 1.1.1 : l'état est GARDÉ, sinon la
                    # synchronisation suivante ne savait plus qu'il avait été supprimé ici et proposait de le « recevoir »
                    # à chaque ouverture (Philippe, 21/11 : un fichier de la bibliothèque proposé sans fin)
                    nouvel_etat[rel] = avant
                    continue
                e.telecharger(dp, lp)
                recus += 1
                _JOURNAL.append(("recu", rel))
            elif local_modifie and distant_modifie:         # conflit : les deux postes ont change ce fichier
                tmp = lp + ".distant"
                try:
                    e.telecharger(dp, tmp)
                except Exception:
                    if os.path.exists(tmp):
                        os.remove(tmp)                      # telechargement coupe : on ne touche a rien, on reessaiera
                    raise
                try:
                    attendu = int(d[0] or 0)
                except (TypeError, ValueError):
                    attendu = 0
                if attendu and os.path.getsize(tmp) == 0:      # copie du Drive recue vide : on ne decide rien
                    os.remove(tmp)
                    journal(f"conflit sur {rel} : copie du Drive reçue vide ({attendu} octets attendus), on réessaiera")
                    if avant:
                        nouvel_etat[rel] = avant
                    continue
                if nom.endswith(".json"):
                    try:
                        with open(lp, encoding="utf-8") as f:
                            a = json.load(f)
                        with open(tmp, encoding="utf-8") as f:
                            b = json.load(f)
                    except (OSError, ValueError):
                        # fusion impossible : on garde la version du Drive (celle de l'autre poste), jamais l'inverse
                        os.replace(tmp, lp)
                        journal(f"conflit sur {rel} : fusion impossible, version du Drive gardée")
                        recus += 1
                        _JOURNAL.append(("recu", rel))
                    else:
                        # une fiche datée : pour un même champ, la version modifiée en dernier gagne
                        recente_la = sans_demander(rel) and str(b.get("modifie") or "") > str(a.get("modifie") or "") \
                            if isinstance(a, dict) and isinstance(b, dict) else False
                        with open(lp, "w", encoding="utf-8") as f:
                            json.dump(_fusion(b, a) if recente_la else _fusion(a, b), f, ensure_ascii=False, indent=1)
                        os.remove(tmp)
                        try:
                            e.envoyer(lp, dp)
                        except Exception as err:            # noqa: BLE001
                            # 1.4.183 : la réunion est faite ici ; il ne reste qu'à l'envoyer (retenté seul). Avant, l'échec
                            # arrêtait tout et la même fenêtre revenait à chaque démarrage
                            _echec(rel, err)
                            recus += 1
                            _JOURNAL.append(("recu", rel))
                            nouvel_etat[rel] = {"local": 0, "empreinte": "", "distant": d[1]}
                            continue
                        ECHECS.pop(rel, None)
                        journal(f"conflit sur {rel} : les deux versions fusionnées")
                        envoyes += 1
                        _JOURNAL.append(("envoye", rel))
                        envoye = True
                        recus += 1
                        _JOURNAL.append(("recu", rel))
                else:
                    os.replace(tmp, lp)
                    recus += 1
                    _JOURNAL.append(("recu", rel))
            elif distant_modifie:
                e.telecharger(dp, lp)
                recus += 1
                _JOURNAL.append(("recu", rel))
            elif local_modifie:
                try:
                    e.envoyer(lp, dp)
                except Exception as err:                    # noqa: BLE001
                    _echec(rel, err)
                    if avant:
                        nouvel_etat[rel] = avant
                    continue
                ECHECS.pop(rel, None)
                envoyes += 1
                _JOURNAL.append(("envoye", rel))
                envoye = True
            # etat apres synchro
            if envoye:
                d = e.modifies(posixpath.dirname(dp)).get(nom) or d
            if os.path.exists(lp):
                nouvel_etat[rel] = {"local": os.path.getmtime(lp), "empreinte": _empreinte(lp), "distant": (d or (0, None))[1]}

    try:
        parcourir("")
    except BaseException:
        if plan is None and nouvel_etat:                   # 1.4.183 : coupé en route : ce qui est fait n'est pas à refaire
            try:
                with open(chemin_etat, "w", encoding="utf-8") as f:
                    json.dump({**etat, **nouvel_etat}, f, indent=1)
            except OSError:
                pass
        raise
    if plan is not None:
        return 0, 0
    with open(chemin_etat, "w", encoding="utf-8") as f:
        json.dump(nouvel_etat, f, indent=1)
    journal(f"synchro {libelle_compte(compte)} : dossier local {local_racine} ↔ {RACINE_DISTANTE} ; "
            f"{recus} reçu(s), {envoyes} envoyé(s), {len(nouvel_etat)} fichier(s) suivis")
    try:                                               # photo du compte pour son icone (une fois)
        from . import avatars
        if avatars.photo_a_demander(compte):
            avatars.recuperer_photo(compte, e)
    except Exception:
        pass
    return recus, envoyes
