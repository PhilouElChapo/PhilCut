PhilCut pour Windows, tout en un (Python, Qt, OpenCV et FFmpeg embarques).
- PhilCut_portable.zip : a decompresser, aucune trace sur le PC (c'est la version de test).
- PhilCut_Setup.exe : installation sans droits administrateur.
Linux : PhilCut_linux_x86_64.tar.gz (FFmpeg du systeme : paquet ffmpeg). Flatpak a venir.
Guide de test : docs/guideline-tests.md

## Nouveautes de 1.4.252 (comprend tout ce qui est sorti depuis la 0.4.4)

### 1.4.252 (creer une image par une phrase, partout ou l'on ajoute une image)
- « Creer par une phrase (Gemini ou Grok)… » : dans l'Atelier image (« Objets », « Ajouter… »), le motion design (« + Mon image… »), l'eclate par Blender (« D'apres une photo… »), « Partir d'une image » et la video libre. Une seule fenetre, celle des images du film.
- Comme sur le web, on joint jusqu'a cinq photos (bouton, glisser ou Ctrl+V) : a modifier, pour s'en inspirer, a reprendre telles quelles, ou selon la phrase (« remplace la salade de la photo 1 »). Aussi dans « Images du film ».
- « L'objet seul, sans decor » : le fond est retire sur ce poste, gratuitement. Format au choix, ou celui de la photo.
- « Reprendre une image deja creee… » : les images payees sont gardees ; les reprendre est gratuit, les modifier par une phrase aussi possible.

### 1.4.251 (un seul moteur d'eclate, relie partout)
- Le motion design, le motion long, l'Atelier image et la Fabrique utilisent le meme moteur d'eclate. « En plusieurs morceaux qui montent puis revient » suffit : l'IA reconnait l'eclate, quels que soient les mots.
- Chaque piece part dans son sens : vers le haut pour un hamburger, tout autour pour un avion (ailes de cote, helice devant, roues dessous). « Les pieces partent » permet de choisir.
- La photo telle quelle : l'objet est detoure, l'eclate commence et finit sur la photo, et chaque piece porte son morceau de photo.
- Dans le motion, l'objet part de l'image du film et y revient, avec ou sans decor. « Look pro » : « Eclate » (ou « Comme le Piper du 23/12 »), « Details », poussiere et etincelles, noms des pieces.
- 28 pieces de plus dans Blender : quatre formes universelles (profil tourne, contour decoupe, tube, coque), et ressort, roulement, boulon, ecrou, piston, bielle, cylindre de moteur, chaine, courroie, aile, helice, roue, circuit, puce, ecran, objectif, semelle, tissu, flacon, gelule, bacon, oeuf, champignon, gouttes.
- Vue en coupe, noms des pieces avec leurs traits (image ou video, meme habillee par l'IA), poussiere et etincelles.
- Huit images au lieu de six : la coupe et l'eclate avec ses noms en plus.

### 1.4.250 (l'eclate d'un objet par Blender, d'apres une phrase ou une photo)
- Fabrique IA, « Animation (motion design) », « Eclate d'un objet par Blender… » ; ou Atelier image, onglet « Objets », « Eclater cet objet… » (d'apres la photo). Une seule et meme fenetre.
- L'IA ecrit la liste des pieces (formes, matieres, ordre de montage) ; PhilCut les construit dans Blender : pain a graines, steak, salade froissee, fromage qui tombe, oignons, engrenages a vraies dents, ponts, rubis, vis, aiguilles, spiral, lunette cannelee, verre…
- « Details » : d'une dizaine a plus de soixante-dix pieces. « Ameliorer la phrase », « Changer » par une phrase, et retour aux pieces d'avant.
- Ecart, inclinaison, vue, duree, format, couleur du fond, remontage a la fin : tout se refait gratuitement.
- Six images (monte, il s'ouvre, ouvert, serre, d'en haut, d'en bas) et la video, sur ce poste. Le temps est annonce d'apres l'apercu.
- « Habiller par l'IA » : l'image devient une vraie photo ; la video prend cet aspect avec Muse, en gardant les pieces et le mouvement de Blender. Prix demande avant.
- « Mes eclates » : chaque eclate se rouvre avec ses pieces et ses reglages. Les anciennes facons d'eclater restent.

### 1.4.249 (la voix part aussi avec le gris de Blender)
- « Elle dit… » avec un trajet guide par Blender (« Regler le trajet… » et Semi pro) : Muse Video 2 recoit la video grise ET votre voix, fait les levres dessus, puis votre son est remis au montage. Les autres modeles guides ne la recoivent pas : « Faire parler » la pose ensuite.
- Pas a pas : un plan qui a perdu son image de depart la reprend tout seul a la fin du plan d'avant, deja garde. Si c'est impossible, le bouton « Choisir le depart du plan… » s'affiche.
- « Brouillon 3D » : les cases de la consigne grandissent avec le texte quand votre ecran a la place, et « Agrandir… » les ouvre dans une grande fenetre pour lire et corriger.
- « Ce qui ne va pas » : les remarques de la relecture disparaissent quand la video du plan est remplacee. Les votres restent.
- « Depense ce mois » compte aussi les videos guidees par le gris, et se met a jour apres chaque calcul.

### 1.4.248 (« Elle dit… » : la voix entiere, avant de payer)
- « Ecouter la phrase » ne fige plus la fenetre : l'avancement s'affiche, « Arreter » l'interrompt. La phrase ecoutee est exactement celle qui part a la video.
- Les moteurs de voix sont au choix : ZONOS3-Mini ou Chatterbox avec vos voix gardees (gratuit, sur ce poste), et des voix IA Gemini toutes faites (prix affiche).
- PhilCut verifie que toute la phrase est dite : si un moteur s'arrete en route, l'autre est essaye ; sinon rien n'est envoye ni paye.
- « Duree du plan » se regle dans la meme fenetre, et un bouton propose la bonne. Une phrase trop longue n'est plus coupee en silence.
- Muse Video 2 (et Seedance 2.6) : « fait les levres sur cette voix, en fabriquant le plan » est propose d'office, et la consigne dit maintenant la parole au meme instant que le son envoye.
- Image de depart qui ne montre pas le lieu : « La camera recule d'abord ».

### 1.4.247 (un plan corrige garde son image, ses essais et ses prises)
- Assistant video : changer le texte ou la camera d'un plan (a la main ou par une phrase) ne lui fait plus perdre son image de depart, son trajet, ses essais semi pro ni ses prises. Avant, l'image du rush reprenait sa place. Un avertissement dit quand le texte a change depuis l'image.
- Etape « 4. Les images » : « Corriger le depart… » est toujours la ; « Composer un depart neuf… » quand le plan part d'un rush ou d'une photo ; « Autres departs… » remet gratuitement une image deja faite.
- Semi pro : les videos deja payees qui avaient quitte la liste sont retrouvees dans le dossier du plan.
- Sequence IA : l'image composee par Gemini est gardee tout de suite, et le bouton dit « Image en cours… ».
- Regler le trajet, « Personne en : Automatique » : l'oeuf si la personne ne fait que marcher, le pantin des qu'elle fait un geste ou s'assoit.

### 1.4.246 (semi pro : le bureau a sa vraie taille, un seul donneur d'ordres)
- « Lire l'image » : un meuble coupe par le bord de la photo est prolonge hors de l'image (il etait pris pour entier, et la personne traversait le vrai). Le trajet contourne sa vraie longueur.
- « Regler le trajet et la camera… » : le dessus de chaque meuble est trace en jaune sur la photo, pour verifier sa taille. Vue de dessus : tirer un meuble le deplace, ses carres blancs l'etirent. « Annuler » revient en arriere.
- Les deux vues ont leurs barres de defilement quand on agrandit.
- Un trajet trace decide seul des deplacements et de la camera ; la phrase ne garde que l'humeur, le jeu et les gestes. Ce qui se contredit est dit avant de payer.
- La fin est ecrite (« face a la camera »), les meubles restent solides, et une seule prise est demandee : pour eviter les sauts de plan. « Envoyer l'image du lieu » se decoche.
- « Voir trois mises en scene » previent quand les meubles n'ont pas encore ete lus sur l'image.

### 1.4.245 (plans longs, images du film, menage, disque externe, voiture et son)
- Decoupage : chaque plan dure le temps reel de ses gestes, dans la limite du moteur choisi (15 s, 30 s avec Muse, 45 s avec HappyWan) ; ce qui se suit au meme endroit reste dans le meme plan. « Reunir » joint deux plans. Avant, jamais plus de 8 s.
- « Video longue automatique » (etape 1, Decoupage) : toute l'histoire en un calcul, jusqu'a 45 s, avec les fiches et les images ; plusieurs videos si l'histoire le demande. Essai en 480p a moitie prix. HappyWan pas encore essaye avec une vraie clef.
- « Images du film… » (etape 2 et « Images jointes… ») : des images temporaires prises sur ce poste, dans la bibliotheque, dans le film, ou creees par Gemini ou Grok (avec des images jointes) ; corrigees par une phrase ou par zone ; rangees d'apres le texte par l'IA, qui dit ce qui manque.
- Menage : 45 jours au lieu de 90, et les creations de l'assistant (images, essais, videos) sont enfin comprises. La premiere fois, PhilCut montre ce qui part. Rien de ce qu'un projet recent utilise n'est supprime.
- Fichier > « Emporter ou reprendre tout PhilCut (disque externe)… » : creations, bibliotheque, voix, musiques, projets et videos d'origine, puis tout retrouver sur un autre ordinateur. Sans les clefs.
- « Changer un objet dans ce plan… » : aussi d'apres une photo (une voiture par une autre), 45 s au plus.
- Clic droit sur un plan > « Son d'apres l'image (IA)… » : moteur, pas, porte… cales sur les mouvements, sur leur propre piste.

### 1.4.244 (Lyria 3.5 redevient le moteur par defaut)
- Fabrique musique et musique des animations : « Lyria » est de nouveau Lyria 3.5, le moteur habituel (0,08 $ le morceau, trois minutes au plus).
- Lyria 4 devient une ligne a part dans le choix du moteur : « Lyria 4 : plus long, retouches, pistes » (0,10 $). Il n'est utilise que si on le choisit, et lui seul permet « Retoucher un instrument » et « Pistes separees ».
- Musique sur ce poste : rien ne change, ACE-Step reste le modele par defaut ; ACE Music ne sert que si on le choisit.

### 1.4.243 (publication de la 1.4.242)
- La 1.4.242 n'a pas pu etre publiee (la fabrication refuse une version dont le changement touche aussi ses propres scripts) : la 1.4.243 la reprend entierement.
- Fabrique musique : l'aide du choix du modele dit ce que fait « Chansons completes ACE Music ».

### 1.4.242 (ACE Music V1 Flash : chansons completes sur ce poste)
- Nouveau modele gratuit a cocher dans Preferences › IA locale, « Chansons completes (ACE Music V1 Flash) » : chansons entieres (paroles chantees dans une trentaine de langues, ou instrumental), jusqu'a 10 minutes, environ 6 Go, carte graphique de 8 Go conseillee.
- Fabrique musique : il se choisit dans « Modele (sur ce poste) », a cote d'ACE-Step. Il ne part ni d'un morceau ni d'une voix de reference (ces reglages restent ceux d'ACE-Step).
- Licence communautaire ACE Music v1 Flash : usage commercial permis, la musique produite est a vous ; imiter la voix d'un chanteur reel sans son accord est interdit. PhilCut affiche « Fait avec ACE Music (acemusic.ai) », comme le demande la licence.
- Le moteur (acemusic.cpp) est compile et essaye par la fabrication de PhilCut ; pas encore essaye sur la RTX 3070.

### 1.4.241 (Lyria 4 : musique plus longue, retouches et pistes separees)
- Fabrique musique, moteur Lyria (clef Gemini) : Lyria 4 d'abord (Lyria 3.5 si votre clef n'y a pas acces). Morceaux jusqu'a 5 minutes, 0,10 $ le morceau.
- Apres un morceau fait par Lyria 4 : « Retoucher un instrument » (garder seulement, retirer, ajouter, remplacer un instrument, ou une retouche en une phrase). Le reste du morceau est garde, et le resultat peut etre retouche a son tour. 0,10 $ par retouche.
- « Pistes separees » : une piste par instrument coche (voix, batterie, basse, guitares, claviers, cordes, cuivres, synthetiseurs), a ecouter une a une puis a poser. Lyria ne donne pas de pistes toutes faites : chaque piste est une demande a 0,10 $, et le prix total est sur le bouton.
- Pas encore essaye avec une vraie clef.

### 1.4.240 (HappyWan, nouveau moteur video par fal.ai)
- Deux nouveaux moteurs avec la clef fal.ai : « HappyWan » (texte ou image de depart, jusqu'a 45 s, son compris) et « HappyWan Reference » (personnes fideles a leur fiche, jusqu'a 50 images, voix jointes).
- Sequence IA : avec HappyWan Reference, les plans d'un meme moment se font d'un seul calcul jusqu'a 45 s (15 s avec Kling O3). Chaque plan est decrit dans la consigne, puis la video est recoupee en ses plans.
- Prix annonce avant l'envoi : 0,10 $ la seconde en 720p (0,05 $ en 480p pour l'essai rapide). Pas encore essaye avec une vraie clef.

### 1.4.239 (semi pro : la consigne dit enfin la meme chose que le gris)
- La consigne envoyee avec le gris le contredisait : les places etaient comptees depuis la camera de depart (« hors de l'image » pour des points que le gris montre), et la camera etait dite placee comme sur l'image de depart. Elles sont maintenant dites a chaque instant, par rapport aux meubles (devant, au coin, derriere le bureau), avec le sens de la marche.
- Ce trajet part mot pour mot a la fin de la consigne, et l'emporte sur la phrase du plan. Les anciennes consignes ne resservent plus.
- « Comparer au gris » : le gris envoye et la video recue, cote a cote (essais faits a partir de cette version).

### 1.4.238 (semi pro : zoom, retour derriere le bureau, gris recalcule)
- Tracer le trajet : la molette agrandit sous la souris, tirer le fond deplace la vue, trois petits boutons (+, -, tout voir), fenetre agrandissable. La vue de gauche montre aussi les points qui sortent de l'image de depart. Les points sont numerotes, l'heure ne s'ecrit que sur le point choisi.
- Camera d'arrivee placee a la main : elle tourne juste assez pour ne pas perdre la personne en route (sauf si on lui demande de garder sa direction). Vue de dessus : en jaune, ce que la camera voit a l'instant affiche.
- « Lire l'image » : quand on arrive pres d'un fauteuil range sous un bureau, la personne finit derriere le bureau, plus devant ni dedans. Le mur du fond est place d'apres l'image, plus seulement en metres.
- Le gris recalcule va dans un fichier neuf : l'apercu ne garde plus l'ancien, et la lecture ne finit plus sur du noir.
- La fenetre « Semi pro » ne bloque plus PhilCut : on peut suivre le calcul en bas pendant qu'elle est ouverte.
- L'horizon n'apparait plus que dans « Plus de reglages », avec son nom en clair. Une camera reglee a la main decoche les trois mises en scene.

### 1.4.237 (effets tout faits)
- « Animer l'image (Wan, experimental) » n'est plus propose : resultat trop faible. « Mini video » et « Photo 3D » le remplacent. Les clips deja faits restent, et se rouvrent.
- Clic droit sur une vignette : « Retirer mon clip de cette vignette ». L'apercu normal revient, la video n'est pas effacee.

### 1.4.236 (semi pro : la scene part de l'image)
- La personne est placee a sa vraie place sur l'image, gratuitement et sans IA en ligne. Si la phrase dit « assise... se leve », elle part assise, puis se leve avant de marcher.
- Semi pro, « Lire l'image » (environ 0,01 $) : les meubles en gris, le mur du fond, et un trajet qui contourne les meubles.
- Camera « Garder tout le monde dans le cadre » : elle recule, puis tourne s'il le faut. La camera d'arrivee peut reculer jusqu'a 8 m.
- « Tourne » a chaque point du trajet, avec le trois quarts. Alertes : trop loin pour une piece, traverse un meuble, sort du cadre.
- « Semi pro » et « Regler les deplacements » proposent la fiche a jour de votre bibliotheque, aussi quand la carte n'y etait pas reliee.
- Moteur conseille : une seule regle partout, celle de nos essais (visage, trajet, objets, mouvement simple).
- Nouvelle tenue : « Composer… » garde ce qui est deja ecrit. « Sa vraie image » dessine une piece seule et la garde.
- Fabrique IA, Video : « Partir d'une image » : mise en scene, mini video ou transition.
- Corrige : le mot « bureau » n'est plus pris pour le lieu « Bureau Phimax » ; l'alerte dit quels plans sont concernes.

### 1.4.235 (regards, camera d'arrivee, oeuf ou pantin)
- « Regler les deplacements » : « Regarde » a chaque point du trajet : la camera, une personne, un objet, en haut, en bas, droit devant. Sans choix, rien ne change.
- Camera : tirez-la dans la vue de dessus pour choisir ou elle arrive ; « Elle finit sur » dit qui elle regarde.
- « Personne en » : oeuf (l'IA invente la demarche) ou pantin (gestes precis), pour chacun.
- « Plus de reglages », replie : tourner, lever, pencher la tete ; hauteur et zoom de la camera a l'arrivee.
- Corrige : avec une pause sur le trajet, le pantin partait trop vite et finissait en courant sur place.

### 1.4.234 (semi pro)
- Assistant video, etape des plans : bouton « Semi pro… ». Un outil en plus : le reste de l'assistant ne change pas, et le plan ne change que si l'on garde une video.
- Trois mises en scene en gris par Blender, cote a cote et gratuites : reveler le lieu, accompagner (ou tourner autour), finir sur le visage. On corrige le trajet, la camera ou la phrase.
- Avant de payer, PhilCut dit quelles images partent et ce qui manque (gros plan, lieu, etat des objets).
- Un modele est conseille selon le plan. Il fait un essai rapide en 480p (Grok, Seedance) puis le rendu final en 720p, avec la meme consigne. Muse et Kling n'ont pas de petite definition : leur essai est deja en 720p.
- « Elle me va, je la garde » pose la video sur le plan ; l'ancienne prise reste.
- « Regler les deplacements » : deux cameras de plus, « Tourne autour » et « Finit pres du visage ».

### 1.4.233 (laisser faire l'IA)
- « Laisser faire l'IA : une video en une fois… » (premiere page de l'assistant, et Fabrique IA > Video) : une phrase, l'IA choisit la camera, la lumiere et les gestes. Aucun decoupage.
- Un nom de la bibliotheque part avec sa fiche et ses gros plans ; on peut partir d'une image.
- Les modeles sont ranges du moins cher au plus cher, avec leur point fort et leur point faible ; le prix est sur le bouton.
- Chaque prise est gardee ; elle se pose dans le film, ou devient le plan 1 d'une creation dans l'assistant.
- Corrige : l'image de depart automatique etait parfois oubliee pour un personnage invente (depuis la 1.4.231).

### 1.4.232 (completer une tenue toute faite)
- « Composer… » sur une tenue toute faite (chemise et chino…) : ajoutez un bracelet, des bottes ; vos pieces prennent la place des siennes, le reste ne change pas.
- « Accessoires et pieces en plus » : une rubrique qui s'ouvre et se ferme, avec autant de bagues, sacs ou montres que vous voulez, les votres (★) compris, chacun reglable.
- La tenue choisie passe avant les vetements ecrits dans la description, et n'est plus signalee comme une contradiction.

### 1.4.231 (les images ne se melangent plus)
- Le resultat d'un calcul va dans la fiche qui l'a demande, meme si une autre est ouverte entre-temps.
- Fiche redessinee : les gros plans d'avant restent de cote (rien n'est efface, la case « part » les fait repartir), et PhilCut propose les trois nouveaux, tires de cette fiche seulement (0,12 $).
- Personnage invente : aucune photo ne part, ni a Gemini ni a la video ; sa fiche et ses gros plans IA partent toujours. Ajouter une photo ne le passe plus en « Reel » sans le dire.
- « Nouveau visage » ou « Meme visage » : pour changer la tenue d'un personnage invente sans changer sa tete.
- « Inspire de photos » : toutes les photos partent, meme avec une tenue ; l'age et les details ecrits passent avant elles.
- « Harmoniser » et « Trois angles » partent de la fiche actuelle, plus des anciens gros plans.
- Assistant video : une image de depart faite avant la nouvelle fiche est signalee, et peut etre recomposee avant de payer.
- Le lieu est coche d'office pour Muse, Seedance, Grok et Kling Flash.
- « Continuite… » (objets, etat, place) part aussi avec un plan trace dans Blender, et peut changer a partir d'un plan : ordinateur ouvert, puis ferme.
- « Directrice » retrouve la fiche « Directrice Phimax » ; si plusieurs fiches conviennent, une liste les propose sous le texte.
- « Consigne… » dit qu'elle se prepare au lieu de sembler figee. « Comparer Muse / Grok… » n'est plus affiche.

### 1.4.230 (gants, et quatre gestes du pantin)
- Composer une tenue : une ligne « Gants » (matiere, couleur, longs, mitaines) ; Gemini les dessine a cote de la tenue, comme les bijoux.
- Trace : le pantin leve un bras, etire une jambe, s'assoit une jambe etiree, enfile un gant.

### 1.4.229 (s'asseoir, et la tenue ecrite)
- Trace : le pantin s'assoit sur un siege gris pose a l'arrivee. Quand la phrase du plan dit « s'assoit », le geste est propose tout seul.
- Plan filme d'apres un trace : la tenue du personnage est ecrite dans la consigne, matieres comprises (cuir, lin, soie), et son image part si la fiche montre encore l'ancienne.

### 1.4.228 (assistant video, plan par plan)
- Un plan filme d'apres son trace garde le plan d'avant : sa video ne repart plus dans les prises et le plan suivant s'ouvre.
- Une video deja payee, rangee dans « Prise », se reprend gratuitement, meme seule.
- L'apercu suit le plan choisi ; un plan sans video ne montre plus celle d'un autre.
- Brouillon 3D d'un trace : les images envoyees se voient et se decochent ; le debut des plans d'avant dans le meme lieu part aussi, et « + Une vue du lieu… » en ajoute, pour que le decor reste le meme.
- « Images jointes… » : le lieu, tel qu'il se voyait au debut du film, peut etre coche meme sans photo du lieu.
- Camera du trace : « Recule jusqu'au plan large ».
- « Garder ce plan… » propose de nouveau quatre images de fin (une seule avec le FFmpeg recent).
- Les heures du trace se lisent bien (1,9 seconde, et non 1 min 9 s) ; la phrase du plan part en anglais.

### 1.4.227 (composer une tenue en images)
- Une seule fenetre « Composer une tenue », partout. « Vue d'ensemble » : une liste par rubrique, chaque piece avec son image ; « Regler… » ouvre sa matiere, sa couleur, sa coupe, ses details, et l'image suit pour les bijoux, les lunettes et les collants.
- « + Ma piece… » : votre collier, votre sac, avec une photo, une phrase ou les deux ; gardee dans la bibliotheque, ou pour cette tenue seulement.
- Collants, bas, mi-bas et chaussettes.
- La description se corrige a la main et par « ✨ Ameliorer » ; vos choix restent, et la fenetre se rouvre avec eux.
- « Retoucher… » a cote de la tenue d'un personnage : ses pieces changent pour cette fois, la bibliotheque ne bouge pas.
- Bagues, bracelets, boucles d'oreilles et lunettes sont dessines a cote de la tenue, en grand : le mannequin invisible n'a pas de mains.
- Motion long : l'image de la tenue choisie part avec la fiche du personnage. Refaire sa fiche apres un changement de tenue n'est plus obligatoire.
- Les mots que Gemini ecrit sous les vues d'une fiche (FRONT VIEW…) sont effaces tout seuls ; bouton gratuit pour les fiches deja faites.

### 1.4.226 (ameliorer la description d'une tenue)
- « ✨ Ameliorer » est aussi dans « Nouvelle tenue… » et « Tenue libre… », comme dans la fiche de la bibliotheque : les deux textes cote a cote, vous choisissez. L'IA sait qu'il s'agit d'une tenue : elle garde chaque piece et precise coupe, matiere, couleur.

### 1.4.225 (images deja dessinees)
- Harmoniser : « Prendre les images cochees telles quelles (gratuit) », pour un trio face, trois quarts, profil deja dessine.
- Une petite image agrandie pour l'envoi ne laisse plus de copie (« gros_plan2_512.png ») dans la bibliotheque ; celles d'avant ne sont plus envoyees en double.

### 1.4.224 (harmoniser pour la video)
- Fiche d'une personne, d'un objet ou d'une tenue : « Harmoniser pour la video ». La premiere image est la principale (cheveux, allure, couleurs), les autres sont secondaires ; vous choisissez l'ordre et vous pouvez peaufiner par une phrase. Gemini dessine trois vues qui vont ensemble : face, trois quarts, profil (pour une tenue : face, trois quarts, details). Environ 0,12 $.
- Ces trois vues partent aux videos a la place des autres gros plans, qui restent dans la bibliotheque. La fiche dit ou vous en etes et previent quand la tenue a change.
- Motion long : le bouton est aussi la, sous les images envoyees. Les fiches de tout le monde partent d'abord, puis les gros plans a tour de role.
- Tenues : les lunettes, de soleil et de vue.

### 1.4.223 (bijoux, et tenue pour cette fois)
- Composer une tenue : colliers, pendentifs, boucles d'oreilles, bracelets et bagues, chacun avec son choix. Dans « Changer la tenue », une famille Bijoux avec le metal, la pierre et la forme.
- Nouvelle tenue : decochez « La ranger dans ma bibliotheque » pour une tenue qui sert seulement a ce personnage ou a cette scene.

### 1.4.222 (la bibliotheque n'est jamais touchee)
- Apres un refus, un visage invente reste dans le film : la bibliotheque garde ses fiches, ses gros plans et ses photos. Les autres films et les autres modeles video les recoivent comme avant.
- Une case garde le meme visage invente dans tous les plans du film ; « Reprendre ma bibliotheque » revient aux images d'origine pour un plan.

### 1.4.221 (apres un refus du controle de contenu)
- Motion long : quand l'IA video refuse un plan, un bouton « Refuse : voir les images envoyees... » apparait. Cochez les images des personnes qui ont pu gener.
- D'abord, gratuit : sans les gros plans coches, le visage vient de la fiche. Pour ce plan seulement.
- Si ca bloque encore : un visage invente. Fiche et gros plan sont refaits d'apres la description et la tenue, sans aucune photo. Vous les regardez avant de les garder.

### 1.4.220 (voix apprise toujours rangee, gros envois au repos, durees)
- Voix apprise : son fichier arrive maintenant hors du dossier synchronise. La synchronisation pouvait l'ouvrir pour l'envoyer au moment ou PhilCut le rangeait. Un fichier deja arrive mais pas range est retrouve a l'ouverture de la fiche, sans rien repayer.
- Preferences, Comptes et synchro : « Synchroniser aussi les modeles de voix appris » (decochee au depart) et « Seulement quand PhilCut ne fait rien ». Vers Google Drive, la copie part par morceaux et reprend ou elle s'etait arretee, meme apres une fermeture.
- La synchronisation de chaque minute ne relit plus ces gros fichiers.
- Motion long : la duree choisie pour le plan commande toujours. Si la video recue est plus courte, PhilCut le dit et le note au journal.

### 1.4.219 (restaurer une voix chantee)
- Table de mixage de la voix : « Restaurer la voix par l'IA » (Renaissance Small, licence MIT, gratuit, sur ce poste, environ 45 Mo a telecharger une fois). Un curseur dose ensuite entre votre voix et la voix restauree : vous jugez a l'ecoute, rien n'est remplace.

### 1.4.218 (qui est qui dans un plan)
- La tenue choisie n'est plus coupee dans ce qui est dit au modele video.
- Brouillon 3D : chaque personne a sa couleur, ecrite dans la fenetre (« directrice : vert »), et la consigne dit au modele video quelle couleur est quelle personne et quelle image donne son visage et sa tenue. Deux personnes ne sont plus echangees au hasard.

### 1.4.217 (la table de mixage de la voix)
- « Chanter avec ma voix » et la Fabrique musique : bouton « Peaufiner... » une fois le chant fait. Voix, musique, adoucir, corps, mediums, aigu, souffle, vibrato, echo : chaque curseur s'entend tout de suite, pendant l'ecoute.
- « Original » passe de la voix du moteur a la votre sans couper la lecture. L'essai d'origine n'est jamais remplace.
- Des paroles mal comprises : marquez le passage, il est refait seul, gratuitement ; « Reprendre l'ancienne prise » revient en arriere.
- Les reglages d'une variante (Douce, Chaude...) peuvent s'ajouter au chant fini, avec une case pour comparer. Le souffle et le vibrato y agissent enfin sur une vraie voix.
- Le depart est plus chaud et moins aigu, comme choisi a l'ecoute ; « Garder ces reglages » en fait un autre.

### 1.4.216 (qui chante, a quoi sert chaque son, voix embellie)
- Fiche d'une voix : le choix Chanteuse, Chanteur ou « Duo homme / femme » commande la description, les variantes et ce qui est demande au moteur. Une voix aigue n'est plus prise pour une femme.
- Vos fiches ne changent pas toutes seules : si le choix et la description se contredisent, la fiche propose « Corriger la description » ou « C'est un duo ».
- Chaque son dit s'il « sert maintenant » ou « servira apres l'apprentissage » ; la duree de voix reelle, sans la musique, est affichee.
- « Lui faire dire » : PhilCut se reecoute (modele de transcription de ce poste, gratuit) et redit seulement le bout oublie. S'il n'y arrive pas, il montre ce qui manque.
- « Mes voix... » : les curseurs sans effet sur une vraie voix sont gris, et la description ne dit plus que ce qui agit.
- Brouillon 3D : les personnes et le mouvement de camera ne disparaissent plus. Une reponse de l'IA coupee en route passait pour complete ; elle est maintenant redemandee, et une personne oubliee est signalee avant de payer.
- Atelier son > Nettoyer : « Embellir la voix » et « Reparer un mp3 compresse ».
- Timeline : l'onde s'affiche aussi pour un son garde depuis l'Atelier son, y compris dans les anciens projets.

### 1.4.215 (recuperer une voix apprise, garder un essai de chant)
- Voix apprise chez Modal : le fichier revient aussi sur une ligne lente. Avant, PhilCut n'attendait que 90 secondes et repartait de zero.
- Le contenu du fichier est verifie avant que la copie de Modal soit effacee.
- Une voix deja apprise avec les memes sons est reconnue avant la question du prix : rien n'est repaye. La fiche montre « Recuperer la voix » quand un fichier attend chez Modal.
- « Chanter avec ma voix » : un essai de 20 s s'enregistre aussi, et la voix seule, sans la musique, a son bouton.
- Cette fenetre s'agrandit quand un message ou un bouton s'ajoute : plus de lignes l'une sur l'autre.

### 1.4.214 (les paroles, avec une voix inventee aussi)
- Musique reorchestree avec des paroles : le chant d'origine sert toujours de guide, et le moteur chante avec la voix decrite. Essai reel : 14 a 16 mots reconnus sur 23, contre 0 a 6 quand le chanteur etait retire.
- La proximite ne descend plus sous 55 % quand il y a des paroles : plus bas, le moteur les perd.

### 1.4.213 (le chant et les vraies voix)
- Musique reorchestree : les paroles sont de nouveau chantees. PhilCut ecoute ce qu'il a cree ; si le chant manque, il refait un essai guide par la melodie chantee, et le dit si cela ne suffit pas.
- Une vraie voix choisie dans « Mes voix... » refait le chant avec ses enregistrements ; avant, seule sa description servait.
- Variantes d'une vraie voix (chaude, grave, douce...) : c'est son enregistrement, regle sur ce poste, et non plus une voix inventee.
- Apprendre une voix chez Modal : avancement reel, temps restant, et retour du modele qui reprend seul s'il se coupe. Il n'est efface chez Modal qu'une fois arrive entier.
- Fiche d'une voix : phrase visible en entier et dite jusqu'au bout, videos (mp4) acceptees et affichees, « Lui faire chanter un morceau... » demande d'abord le morceau.
- « Chanter avec ma voix » : trois etapes, les curseurs sont ranges dans « Reglages fins », et les variantes se choisissent aussi depuis la bibliotheque.

### 1.4.212 (bisou, calin, lingerie dans WearAct)
- Changer la tenue : la lingerie vue sur vos photos part aussi chez WearAct. Avant l'envoi, vous vous engagez, et votre IA verifie sur une image du plan que la personne est adulte (moins d'un centime). Les tissus transparents passent par Muse.
- Effets tout faits > Personnes : « Bisou » et « Calin », par Grok (environ 0,71 $ pour 5 s, prix demande avant).
- Garde-fou : vous vous engagez (deux adultes d'accord), puis votre IA verifie sur l'image qu'on y voit deux adultes (moins d'un centime). Sinon, rien ne part chez Grok.

### 1.4.211 (vos photos de vetements dans WearAct)
- Changer la tenue > « Photos des vetements... » : une ou plusieurs photos (la veste, le pantalon...), reunies sur ce poste. Votre IA verifie que ce sont des vetements (moins d'un centime), puis la photo elle-meme part chez WearAct, sans dessin.
- Acceptes : vetements de tous les jours, pyjama, peignoir, sport, maillot et bikini, chaussures, accessoires. Lingerie et tissus transparents passent par Muse.
- « Composer une tenue » et « Tenue libre » prennent aussi plusieurs photos a la fois.

### 1.4.210 (composer sa tenue, la voir, la valider)
- Changer la tenue > « Composer une tenue... » : femme ou homme, jusqu'a six pieces (vetements, chaussures, accessoires), coupe, longueur, matiere, couleur, motif, details. Gemini la dessine en grand (0,04 $), vous changez un choix, vous redessinez ou vous validez, puis WearAct la met (480p, a agrandir ensuite). Les dessins precedents restent a portee.
- Une phrase ou une photo, meme d'une personne habillee, remplit les choix : votre IA lit seulement les vetements.
- « Tenue libre... » : une phrase ou une photo telle quelle, corrigee par des phrases avant de valider, pour Muse et Grok. Gemini peut sortir la tenue de la photo, sans la personne.
- « Garder dans ma bibliotheque » reste un choix ; une tenue composee et gardee resservira aussi avec WearAct.
- Votre engagement (personnage invente ou adulte d'accord, usage legal) se coche avant l'envoi.

### 1.4.209 (essayer une tenue sans la garder)
- Changer la tenue : ecrivez une tenue ou une seule piece (« pantalon en tweed brun »), ou donnez une image. L'essai disparait avec la fenetre ; « Garder dans ma bibliotheque » seulement si vous le voulez.
- Trois moteurs : WearAct (tenues livrees), Grok (d'apres une phrase, 0,05 $ la seconde), Muse (d'apres une phrase ou une image). Gemini peut dessiner la piece avant.
- Les effets tout faits s'ouvrent aussi au clic droit sur un plan ; le menu s'appelle « Effets tout faits sur le film ».

### 1.4.208 (55 effets tout faits, montres en mouvement)
- Fabrique IA > Video > « Effet IA sur le film... » : chaque effet est une vignette qui bouge sur l'image de la ligne rouge ; choix par theme (ambiance, camera, objets, personnes, retouches, styles, transitions).
- 30 nouveaux effets : gateau surprise, gonfler, presse, exploser, poussiere, or, cristal, briques, leviter, hologramme, figurine en boite, ailes, dezoom jusqu'a la Terre, pluie de billets, confettis, orage, sous l'eau, aurore boreale...
- La vignette montre l'idee du mouvement, dessinee par PhilCut, gratuitement. Un clip vraiment cree avec un effet devient sa vignette.
- Le prix est ecrit sur chaque effet. Les effets qui font fondre, exploser ou couper sont reserves aux objets.

### 1.4.207 (tenue et fonte, dans les effets tout faits)
- Fabrique IA > Video > « Effet IA sur le film... », quatre nouveautes :
- « Changer la tenue d'une personne... » : la partie en jaune, une tenue choisie en images. WearAct chez Modal (480p, usage non commercial, tenues livrees avec PhilCut) ou Muse par fal.ai (720p, toutes les tenues). Prix affiche avant ; puis agrandissement en 720p, 1080p ou plus si le resultat plait.
- « Grok : fondre comme une glace, du chocolat, une bougie » : l'objet de l'image fond en quelques secondes. Prix affiche avant.
- « Transition fonte » : un plan coule et decouvre le suivant. Sur ce poste, gratuit.
- « Agrandir en haute definition » propose aussi 720p pour les plans plus petits.

### 1.4.206 (instruments : poste sans carte NVIDIA)
- Separer ou reconnaitre les instruments sur un poste sans carte NVIDIA : PhilCut previent que le calcul dure des heures, et le clip ne le coche plus de lui-meme.

### 1.4.205 (le clip suit la chanson)
- « Separer les instruments (12 pistes)... » : clic droit sur une musique, Fabrique IA > Musique, menu Montage. Batterie, basse, guitares, piano, claviers, cordes, vents... chacun sur sa piste, le reste ensemble. Sur ce poste, gratuit ; modele DeFormer (Meta), usage non commercial.
- Clip de groupe : « Reconnaitre les instruments » : les musiciens proposes sont ceux que l'on entend, et chaque plan montre celui qui joue a ce moment.
- Seedance 2.6 (Flash et complet, par fal.ai) : dans tous les choix de moteur video ; dans le clip, il recoit le passage exact de la chanson (la voix seule quand on chante) et PhilCut recale l'image sur la chanson. « Seedance suit la chanson (comparer)... » : un plan a cote de la version actuelle, prix demande avant.

### 1.4.204 (plusieurs morceaux trouves en ligne pour une voix)
- Une voix, « Chercher en ligne... » : chaque morceau s'ajoute aux sons de la personne, sans ecraser le precedent, et la fenetre reste ouverte pour en ajouter d'autres.
- Les voix des morceaux ajoutes a la suite sont isolees l'une apres l'autre.
- Musique : chaque morceau trouve en ligne s'ajoute (musique entiere, voix comprise), sans ecraser le precedent.
- Style musical : plusieurs morceaux d'un coup, ou trouves en ligne a la suite ; tous comptent dans le style. Les fichiers ajoutes avant sans etre ecoutes se comptent d'un clic.
- Toutes les fiches (personnes, objets, lieux, tenues, logos...) : retirer un fichier puis en ajouter un autre n'ecrase plus le dernier ; plusieurs fichiers a la fois ; le nom d'origine des fichiers est garde.
- Style visuel : PhilCut demande avant de remplacer la description.

### 1.4.203 (la fiche d'une voix en trois etapes)
- Ma bibliotheque, une voix : 1. ses sons (chacun s'ecoute tel quel ou voix seule, se recoupe, se retire), 2. apprendre sa voix, 3. ecouter le resultat (une phrase ecrite, ou un morceau chante).
- La fiche dit quels sons ont servi et lesquels sont nouveaux. « Garder son timbre » n'est plus a faire : PhilCut tire le timbre des sons tout seul.
- La voix est isolee des l'ajout des fichiers, comme pour un morceau venu d'Internet.
- Une voix inventee par l'IA : sa description suffit, ecrite ou tiree d'un ou plusieurs morceaux (la voix y est isolee) ; rien a entrainer.
- Chanter avec une voix : le timbre est pris la ou l'on entend vraiment la voix, plus dans l'introduction du morceau.

### 1.4.202 (moteurs de nouveau telechargeables)
- La voix ZONOS3, les levres, le labo, les animations et les bouches des personnages sont de nouveau dans le catalogue des moteurs : une mise a jour les en avait effaces.
- Un moteur absent de la copie locale du catalogue est recherche en ligne avant d'afficher une erreur.
- Entrainer une voix : plusieurs morceaux s'ajoutent d'un coup, PhilCut previent avant de payer s'il y a moins de 2 minutes de voix, et les pre-ecoutes chantees par le moteur ne se melangent plus aux vrais sons.

### 1.4.201 (le chant refait, la fenetre a sa taille)
- « Chanter avec ma voix » et « Rechanter avec... » : l'erreur « No module named 'pkg_resources' », qui laissait la voix d'origine, est corrigee. Si le chant n'a pas pu etre refait, c'est ecrit en rouge.
- Fabrique musique : les boutons du bas vont a la ligne, l'ascenseur reste visible ; « Garder un passage » se deplie.
- Partout : dans une page qui defile, la molette fait defiler la page et ne change plus une liste, un nombre ou un curseur par erreur.

### 1.4.200 (la voix choisie est la bonne)
- Fabrique musique : une voix de femme gardee dans la bibliotheque reste une voix de femme dans toutes ses variantes (« Chaude », « Grave »...) ; avant, le moteur ne le savait plus et chantait souvent en homme. Les fiches d'avant sont reparees. « C'est une voix de femme / d'homme » se lit et se corrige sous la voix.
- Apres la creation, PhilCut ecoute le chant (sur ce poste) et previent si la voix semble ne pas etre la bonne.
- « Rechanter avec... » : le chant est refait avec la voix creee par PhilCut (la votre, Archangel...), la musique ne change pas. Gratuit, sur ce poste.
- « Chanter avec ma voix » : la voix choisie est deja prise ; le morceau et la voix s'ecoutent avant de lancer.

### 1.4.199 (tracer les deplacements d'un plan)
- Assistant video, etape 5 : bouton « Regler les deplacements (Blender) ». On trace sur l'image qui va ou, on corrige vu de dessus, on joue le resultat tout de suite, puis Blender le montre en gris (gratuit, sur ce poste). L'IA video le suit ensuite avec vos fiches ; la prise actuelle est gardee.
- Propose seulement quand un plan est complexe (plusieurs deplacements, ou quelqu'un qui bouge parmi d'autres). Le parcours habituel ne change pas.
- Pour chaque point : heure, pause, hauteur (escalier), geste, expression. Camera : fixe, avance, recule, glisse, monte, ou suit quelqu'un.
- PhilCut previent si quelqu'un court, touche quelqu'un, traverse un objet ou sort de l'image.
- Pantin : il court, monte les marches, tend la main, prend, telephone, tourne la tete.

### 1.4.198 (la surbrillance connait les cadres)
- Assistant video, continuer un plan : les personnes et objets encadres dans l'image (ou venus d'une photo) sont surlignes comme ceux de la bibliotheque, avec la couleur de leur cadre.
- La surbrillance est aussi dans les plans (etape 3) et dans « Texte du plan ». Avant l'etape 2, un nom sans image n'est plus annonce comme invente : l'assistant dit de l'encadrer.
- Une personne ou un objet de la bibliotheque nomme dans un plan sans etre joint a la video est signale ; « + Nom » l'ajoute avec ses images.

### 1.4.197 (25/12/2026)
- Musique, partir d'un morceau : le curseur « Proche du morceau » etait a l'envers, il est remis a l'endroit (a gauche = au plus pres).
- Musique : quand une voix est demandee, le chanteur du morceau d'origine est retire avant la creation (sur ce poste) et sa description n'est plus envoyee. Choix « Chant d'origine » : le retirer, ou garder sa melodie.
- Nouveau bouton « Changer seulement la voix de ce morceau » : meme musique, meme melodie, autre timbre.
- « Chantee avec » devient « Puis rechantee avec » : toutes les voix y sont, en gris avec la raison quand elles ne peuvent pas servir. L'octave s'adapte a la voix choisie.
- Styles : « Le meme que le morceau d'origine », une famille « Country, folk, Amerique », et vos propres styles dans la meme liste (famille « Mes styles »).
- Assistant video et Sequence IA : les noms qui ont une image sont surlignes, ceux qui n'en ont pas sont signales ; les alias sont reconnus.

### 1.4.196 (premier vrai film : durees, tenues, refus, retour au brouillon ; alias et surbrillance)
- Muse avec un brouillon Blender : le plan garde sa duree (il etait coupe a 5 s). Pareil pour une video retouchee par Muse ou « Magnifier ».
- Seedance et Kling : une consigne trop longue est resserree sans perdre la fin du plan ; un refus du controle de contenu est dit en clair.
- Film : apres un refus, le brouillon est garde ; « Revoir le brouillon » y revient sans rien repayer, et prend vos fiches corrigees entre-temps. « Mon texte et mes images » revient a la premiere fenetre.
- Film : les images envoyees se voient avant de payer (en grand au survol). La fiche en pied part avec sa tenue ; avant, la vignette choisie passait devant. « Pilote Maxime » n'appelle plus aussi « Pilote ».
- Film : IA video au choix sans brouillon (Muse, Kling, Grok selon vos clefs), plans jusqu'a 30 s avec Muse, et « Finir sur la photo du plan suivant ».
- Brouillon 3D : le plan se lit et se corrige dans votre langue.
- Motion design : chaque nom du texte prend la couleur de son image ; un nom sans image est souligne ; « Autre nom (alias)… » relie un mot a une image.
- Timeline, clic droit sur un plan : « Reunir avec les sons poses dessous ».
- Credits et recharges : chaque IA utilisee par le Motion design et le film a sa ligne ; la fenetre complete est aussi dans le menu Aide.

### 1.4.195 (les tenues en images ; les photos en grand au survol)
- Fiche d'un personnage et assistant de creation : la tenue mise se voit (image et description), la liste montre chaque tenue. « Voir les tenues… » les montre toutes en images ; une tenue sans image montre sa description, ou se fait dessiner (Gemini, prix sur le bouton).
- « Nouvelle tenue… » sans quitter le personnage : decrite, composee piece par piece ou d'apres une photo ; elle est mise tout de suite.
- Photos : au survol, la bulle dit quoi faire, puis, le temps de la lire, la photo s'affiche en grand a cote de la souris. Bibliotheque, gros plans, medias, images du motion design, plans du film, assistant, clip de groupe.

### 1.4.194 (nom libre a l'export ; musique : styles respectes, moteur Lyria pour l'orchestre)
- Export : le nom du fichier s'ecrit librement ; la liste a cote propose des noms tout faits. « .mp4 » est ajoute tout seul, un nom ecrit ne change plus avec la destination, et un fichier existant n'est jamais remplace sans le demander.
- Musique « a la maniere de » : descriptions bien plus precises (AC/DC, Beethoven, Mozart, Bach, Vivaldi, Tchaikovski, musiques de film) avec leur tempo ; Symphonie, Classique et Baroque detaillent les instruments.
- La reference citee n'est plus melangee avec « Pop aerienne » ni avec l'ambiance de l'animation, et un morceau instrumental ne recoit plus la voix du chanteur.
- Moteur de musique au choix : ce poste (gratuit) ou Lyria de Google (votre clef Gemini, prix sur le bouton), un modele bien plus gros, conseille pour un orchestre. Dans la Fabrique musique et le Motion design.

### 1.4.193 (sons de l'animation poses separement ; « Mon style » : l'IA repond et PhilCut ne se fige plus)
- Animation posee dans le film : l'image, chaque bruitage et la musique arrivent separement, sur des pistes de son ; chaque volume se regle apres coup. Case a decocher pour tout garder dans un seul clip. Pareil pour les plans motion d'un film.
- « Proposer avec l'IA » travaille en arriere-plan, avec les secondes affichees : PhilCut ne se fige plus pendant que le modele se charge.
- Les reponses presque justes de l'IA locale etaient jetees sans rien dire : elles sont lues, puis une question plus simple est posee si besoin.
- Nouveau bouton « Demander a l'IA cloud », si vous avez une clef.
- Des mots des descriptions etaient abimes par les noms en « The » : corrige.
- Sept groupes de plus dans la liste : The Offspring, Blink-182, Sum 41, NOFX, Ramones, Nirvana, Rage Against the Machine.

### 1.4.192 (« Motion long, comme un film » ; votre photo de decor part a l'IA video)
- Motion design : case « Motion long, comme un film ». Un seul texte ; l'IA le decoupe en plans, vous les relisez, puis PhilCut les fabrique un par un. Chaque plan peut repartir de la derniere image du precedent ; un plan rate se refait seul. Prix sur chaque bouton, film garde a chaque etape.
- Dans le film : les personnes et la camera par l'IA video avec vos fiches (la methode du tarmac), les titres, portraits et eclates par le motion design, un brouillon Blender au choix pour les mouvements difficiles.
- Portraits : le visage est decoupe dans la fiche de la personne et garde tel quel.
- Plan 3D guide : votre photo de decor est envoyee a l'IA qui filme et montree a celle qui place la camera (elle ne partait plus depuis la 1.4.184).
- Visages : la detection ne marchait plus dans les versions installees (cadrage, analyse des rushs) ; nouveau detecteur livre avec PhilCut.

### 1.4.191 (Grok ne suit plus les brouillons 3D)
- « Plan 3D par » : Grok est retire (il ne recevait pas vos images et recopiait les volumes gris). Restent Seedance, Muse, Kling et Gemini Omni. Grok reste disponible pour les autres videos et pour « Magnifier ».

### 1.4.190 (motion design : l'eclate part de l'image du film et y revient)
- « Raccord invisible » (Look pro, coche) : votre objet detoure est place dans le decor peint ; l'animation finit sur cette image, l'eclate en part et y revient, meme decor, camera fixe. Toutes les pieces restent dans l'image. Pendant les relectures, le passage est mesure et corrige.
- Eclate moins lent : 2,2 s pour s'ouvrir et autant pour se refermer, 7 s en tout.
- Fenetre du brouillon : le modele qui refilme se choisit sur place, prix a jour ; les outils de controle sont replies, chacun explique en une phrase ; un decoupage en pieces 3D rate est dit avant de payer.
- Musique de l'animation : « Choisir » ouvre bien les fichiers, « Ecouter avec l'animation » la joue, et elle suit l'animation posee dans le film. « Inserer a la ligne rouge » insere bien a la ligne rouge.
- 25 boutons du logiciel recevaient une valeur parasite au clic : corriges, avec un controle automatique.
- Images : une image de la bibliotheque choisie n'est plus remplacee par la premiere de la liste.
- Pendant une construction, le plan de l'ancienne animation ne s'affiche plus.
- « Journal… » : tout ce qui s'est passe pendant les constructions, avec un bouton Copier (aussi dans le menu Outils).
- Timeline : clic droit sur la barre verte (passage pret pour la lecture) pour la refaire ou l'enlever ; barre d'outils du plan : des boutons lisibles en entier, les autres dans « Plus ».

### 1.4.189 (l'eclate du motion design : Blender, lent, avec les pieces de votre image)
- Un eclate dure 9 s : 3 s pour s'ouvrir, 3 s pour se refermer (il partait et revenait en 1 a 2 s).
- Fenetre du brouillon : « Garder ce rendu Blender (gratuit) » pose les pieces faites de votre image sur le decor peint, avec les couleurs de l'image ; « Blender embelli par l'IA » ajoute matiere et lumiere ; « Refilmer par… » reste au choix. Prix sur les boutons.
- « Duree du plan » puis « Refaire a cette vitesse », et « Tourner l'objet d'un quart de tour » : gratuits, sans IA.

### 1.4.187 (l'IA video ne recopie plus les formes de Blender ; decor peint ; « Magnifier »)
- Plan 3D guide : PhilCut demandait a Grok de garder « tout comme dans la video d'origine », donc les formes du brouillon. Corrige. Le brouillon est rendu en gris, l'IA qui le construit voit votre image, et la consigne dit d'abord : la camera et les places viennent du brouillon, l'aspect vient de vos images.
- Nouveau modele pour suivre un brouillon : Seedance 2.5 Flash (fal), celui de la methode Blender ; il recoit la video et vos images.
- Un dessin anime reste un dessin anime avec Muse (il devenait une prise de vue reelle).
- Motion design : le decor est peint par l'IA d'images dans le style de vos dessins, au lieu d'etre fait de formes de code ; ombres au sol, mouvements avec du poids, etalonnage leger.
- Clic droit sur une video › « Magnifier par l'IA video » (aussi Fabrique IA › Video) : memes elements, plus de matiere et de lumiere ; prix affiche, original garde, comparaison avant de poser.

### 1.4.186 (detourer en deux clics ; un objet qui s'eclate entre deux images, sans brouillon 3D)
- Atelier image, sous le pinceau : « Garder le rouge, enlever tout le reste » et « Inverser la zone » (Ctrl+I). Le vrai damier s'affiche : le fond retire se voit.
- Plan de liaison entre deux images : « L'objet s'eclate » et « L'objet arrive et s'arrete », camera fixe. Le mouvement de camera n'est plus impose a Grok. « Poser aussi le retour a l'envers (gratuit) » : l'objet se remonte.
- Atelier image, retouches toutes pretes : « Vue eclatee d'un avion ou d'un vehicule » (meme decor, meme angle) et « Decor seul ».

### 1.4.184 (Motion design : votre avion, votre decor, fenetre plus lisible ; Atelier image : annuler et gomme du fond)
- Plan 3D guide : le sujet est votre image (votre Piper), plus un autre avion invente par l'IA. Le plan reprend le decor de l'animation et n'est plus pose dans un cadre. Un ancien plan filme d'apres une autre image n'est plus propose en reprise.
- Plan 3D guide : « Grok » ne recoit aucune image et repeint les formes du brouillon. PhilCut le dit avant de payer et propose autre chose ; les raccords payants ne sont plus proposes avec lui.
- Fond retire ou image retouchee apres la construction : l'image est remplacee dans l'animation et l'apercu refait, gratuitement. Avant de construire, PhilCut signale les images qui ont encore leur fond.
- « Nouvelle animation » vide tout : etapes, images, apercu, duree. Les questions ont des boutons clairs (« Reprendre ceux-la (gratuit) », « Tout refaire (payant) »).
- Fenetre Motion design : boutons, progression et messages toujours visibles en bas ; apercu en haut, etapes et explication en onglets dessous.
- Fausse erreur « adresse internet » (nom du format SVG) supprimee : plus de correction payante pour rien.
- Atelier image : « Annuler », « Retablir » et « Historique » au-dessus de l'image, traits de pinceau et lasso compris ; « Enlever la zone peinte » et « Remettre la zone peinte ». « Corriger a la main » s'ouvre sur l'image deja sans fond.
- Export : « .mp4 » ajoute si le nom n'a pas d'extension. Une coupure du reseau n'est plus annoncee comme un certificat refuse, et une lecture coupee est retentee.

### 1.4.183 (synchronisation : la meme fiche ne revient plus)
- Une fiche de la bibliotheque de creations changee sur deux postes est reunie d'office, sans fenetre : rien n'est perdu, la version la plus recente gagne pour un meme champ.
- Un envoi vers le Drive qui echoue n'arrete plus toute la synchronisation : il est retente seul. Un fichier en double dans le Drive ne cree plus de conflit sans fin.

### 1.4.182 (Blender : Opus ecrit, Sonnet corrige)
- La premiere scene Blender est ecrite par Claude Opus 5.6 ; les corrections et les relectures par Claude Sonnet 5.6, deux fois moins cher.
- Le prix affiche suit le modele utilise : environ 0,25 $ par scene avec Opus, 0,06 $ avec « Rapide » ou Gemini.

### 1.4.181 (objets en 3D : vraies textures, finition par l'IA ; Blender ecrit par Opus 5.6)
- Atelier image, « Tourner en 3D… » : l'objet est dessine avec son maillage et ses vraies textures, au lieu de points colores (fini l'aspect flou et troue). Apercu leger pendant le geste, net des que la souris s'arrete.
- Nouveau : « Appliquer et finir par l'IA » (environ 0,04 $, prix demande) : la 3D donne la pose, l'image d'origine donne l'aspect. Photos en plus possibles (4 au plus, accord demande). L'objet reste tournable ensuite sans refaire la 3D.
- Nouveau modele 3D au choix : TRELLIS 2 (textures 4K, environ 0,35 $). TRELLIS passe a des textures 2048, au meme prix.
- Brouillon Blender : la scene est ecrite, corrigee et relue par Claude Opus 5.6 (sauf si « Rapide » ou Gemini est choisi). Les animations les plus complexes passent aussi a Opus 5.6. Couts affiches releves en consequence.

### 1.4.180 (module image : retouches rapides, fond ameliore et par l'IA, lien avec Motion design)
- Atelier image, onglet Retouche, « Retouches rapides » (gratuit, sur ce poste) : Yeux rouges, Boutons et taches, Blanchir les dents (peignez-les), Trouver les fils et cables (montres en rouge, a verifier, puis onglet Effacer).
- Les memes en cloud, quand le poste ne suffit pas : onglet Effacer, retouches toutes pretes « Yeux rouges », « Peau : boutons », « Dents », « Fils et cables ». Avec une zone peinte, rien d'autre ne change.
- Retirer le fond : nouvelle methode « Ameliore » (contour affine : cheveux, fourrure) et bouton « Par l'IA cloud » (prix demande avant). De la reponse de l'IA, seule la forme est gardee : les pixels restent ceux de votre image.
- Motion design IA : sous la liste des images, « Retoucher l'image choisie… » (ouvre l'Atelier image, decor compris) et « Retirer son fond… ».

### 1.4.179 (decor ou objet, fenetre du fond, conseils dans l'aide)
- Mes images : deux choix a l'ajout, « Objet, logo, personnage a animer » (le fond peut etre retire) ou « Decor ou image entiere » (fond garde, jamais retire). L'IA est prevenue qu'un decor reste entier, derriere tout, sans rotation ni eclatement.
- Le retrait du fond ouvre la fenetre du module image (avant / apres, methode, tolerance) au lieu d'un coup muet ; avec le reglage « Image avec un fond » sur « Toujours », il reste automatique. Les modes ameliore et IA, et la retouche d'un decor (fils electriques), viendront avec PhilPic ; en attendant : clic droit sur un plan › « Retoucher l'image… ».
- L'aide (pas a pas piloté et question libre) connait maintenant : HyperFrames pour titre lumineux, confettis et 3D ; « Plaquer » decoche ; « Inserer » pour une animation pleine image ; le choix objet / decor.

### 1.4.178 (reprise de la 1.4.177)
- Le reglage « Image avec un fond » est aussi dans les Preferences (animations libres). Les installateurs de la 1.4.177 n'ont pas ete fabriques (un controle interne exigeait ce reglage dans les Preferences) : tout son contenu est ici.

### 1.4.177 (retrait du fond des images : reglage)
- Nouveau : dans « Motion design IA (look pro) », sous la liste des images, « Image avec un fond » : Me demander (la question reste la regle), Toujours retirer le fond, ou Ne jamais retirer. Gratuit, local, l'original n'est pas touche.

### 1.4.176 (reprise de la 1.4.175)
- Les installateurs de la 1.4.175 n'ont pas ete fabriques (deux essais automatiques attendaient la nouvelle question « retirer le fond ») : tout son contenu est ici, installateurs compris.

### 1.4.175 (animation posee sur la timeline : export complet, son garde, fond retire)
- Corrige : une animation posee au-dessus d'une piste Video 1 vide donnait un export d'une seconde noire et une lecture « avec effets » bloquee. L'export dure maintenant autant que l'animation, avec le son.
- Corrige : « Poser au-dessus du film » coupait le son de l'animation ; il est maintenant garde. Une animation pleine image sans film dessous est posee directement sur Video 1 (lecture directe, plus fluide).
- Nouveau : quand vous ajoutez une image « telle quelle » avec un fond (Piper, tetes de pilotes), PhilCut propose de retirer le fond (gratuit, local, original intact).
- Avant de payer, la fenetre de cout signale : Remotion n'utilise pas les blocs, effets pixel ni 3D (HyperFrames donne mieux pour titre lumineux et confettis) ; « Plaquer les dessins sur le brouillon 3D » coche fait recopier la forme du brouillon.

### 1.4.174 (les etapes du plan plus visibles)
- Animation libre (look pro) : la liste « Les etapes » n'etait plus que de 170 pixels de haut avec de la place vide dessous ; elle prend maintenant la place libre de la fenetre.

### 1.4.173 (fenetres trop larges, style envoye deux fois, texte coupe)
- Une fenetre qui devient plus large que l'ecran apres son affichage (Atelier IA, par exemple) est ramenee dans l'ecran : avant, seule la hauteur etait surveillee.
- Le style « cartoon annees 60 » n'est plus envoye deux fois au moteur local d'images (deux phrases presque identiques s'ajoutaient) ; « maniere de » tapé sans « a la » est compris comme « a la maniere de » (plus de « similar to » parasite).
- « Proposition de l'IA » : la longueur permise a l'IA suit celle du texte ; une longue description d'animation n'est plus coupee en plein mot.

### 1.4.172 (nouveau look « Cinema realiste (film) »)
- Look « Cinema realiste (film) », d'apres le guide du film realiste : un peu plus sombre, image adoucie, grain, vignette, bandes noires, chaque reglage a part. La case « Avant / apres (moitie-moitie) » montre l'image d'origine a gauche et le look a droite, pour juger avant d'exporter. Le look « Cinema » d'avant reste tel quel.


### 1.4.171 (brouillon 3D : planche d'avis, decor reel, consigne ; eclate : textures et controle de l'IA)
- Brouillon 3D, « Planche d'avis (6 images) » : six images datees ; vous cochez celles qui ne vont pas et ecrivez un mot ; l'IA corrige d'apres vos remarques et Blender refait le brouillon gratuitement.
- Brouillon 3D, « Decor reel » : Blender rend le brouillon sans personnes, Nano Banana 3 en fait un vrai decor (environ 0,04 $) qui garde formes et cadrage, l'IA le controle, vous le validez ; il part en premiere reference du plan. Rien ne part sans votre clic.
- Brouillon 3D, « Consigne video, seconde par seconde » : l'IA decrit le plan d'apres le brouillon, vous la relisez et la corrigez ; c'est celle-ci qui part au modele video.
- Apres une relecture de l'IA : « Utile / Pas utile », garde dans le journal pour savoir si elle merite d'etre proposee d'office.
- Eclate 3D : choix « Textures rapides (1K) » ou « fines (2K) », et controle de l'image repeinte et de la video realiste par l'IA (environ 0,01 $) : pieces deformees, matiere illisible, objet en trop sont listes sous l'image.


### 1.4.170 (lecture avec effets)
- Lecture : correction d'un defaut ou la lecture affichait « lecture avec effets » mais montrait un passage prepare avant l'ajout de l'effet (donc sans l'effet). PhilCut reconnait maintenant l'etat du montage par son contenu, meme apres plus de 50 retouches ou un annuler / refaire.


### 1.4.169 (brouillon 3D : l'IA regarde et corrige, oeuf ou pantin)
- Brouillon 3D, bouton « Faire relire par l'IA » : l'IA regarde quatre images du brouillon rendu, dit ce qui ne va pas (sujet hors cadre, personne qui flotte, mauvaise place, tailles fausses), corrige la scene, et Blender le refait gratuitement. 3 tours au plus, arret des qu'il n'y a plus de defaut ; le prix est affiche et demande avant. Les defauts trouves sont ecrits sous la description.
- Personnes du brouillon : « modelisation simple type oeuf (deplacement) » ou « modelisation precise de mouvement (pantin) ». L'IA propose (oeuf pour qui se tient la ou se deplace, pantin quand un geste precis doit se lire), une ligne par personne permet de changer : le brouillon est refait sans IA, gratuitement, et les gestes du pantin sont gardes.
- L'oeuf porte un petit nez clair du cote ou la personne regarde ; la consigne video dit a l'IA video d'en faire une vraie personne aux gestes naturels.


### 1.4.168 (montage : lecture fluide, export de la selection, transition Flou)
- Lecture : le raccord entre deux plans est prepare en arriere-plan comme un effet (barre rouge puis verte au-dessus de la timeline) ; une fois vert, le passage d'un plan a l'autre se lit d'un seul tenant, sans a-coup, comme a l'export.
- Lecture avec les effets : pendant la lecture, PhilCut regarde 12 s devant le curseur et prepare d'avance les effets et transitions qui arrivent ; il les prend au passage sans s'arreter.
- Exporter : si des plans sont selectionnes dans la timeline, PhilCut demande « La selection » ou « Tout le projet ». La selection est exportee seule, ramenee a zero, avec les textes selectionnes et les sous-titres du passage.
- Nouvelle transition « Flou » : l'image se trouble, passe au plan suivant, puis redevient nette (comme le raccord que Muse a fait seul dans le tarmac). Elle est dans la liste des transitions, jamais posee d'office.
- Assistant, decoupage : chaque plan dit ou est chacun au debut (« deja debout a cote de… », « qui se tenait hors champ pres de…, entre dans le cadre »), puis les gestes dans l'ordre : la methode du tarmac reussi.


### 1.4.167 (on garde ce qui a marche le 20/12 au soir)
- Muse avec fiches (« Muse Video 2 Reference ») : la consigne et les images envoyees redeviennent exactement celles de la 1.4.163, avec lesquelles les plans 1 et 2 du tarmac ont reussi (verifie : texte identique). La consigne courte en francais de la 1.4.164 est retiree.
- « Poser dans le film » : le son fabrique par le moteur video (ambiance) n'est plus enleve d'office : PhilCut demande « Garder le son » ou « Poser muet » et retient votre choix pour la creation.
- « Regler moi-meme » : les boutons « Repartir de zero » et « Reduire » ne bougent plus et ne clignotent plus (deux minuteries se battaient).
- Restent en plus, sans rien changer au reste : le moteur « Muse Suite » (au choix), le bouton « Detailler par l'IA », la grande case du texte du plan, la question de redecoupage posee une seule fois, les fiches visage et corps pour les nouvelles fiches.


### 1.4.166
- « Modifier le texte du plan… » : une grande case ou le texte revient a la ligne, au lieu d'une seule ligne a faire defiler.


### 1.4.165 (la suite du plan avec Muse, sans question en trop)
- Nouveau moteur « Muse Video 2 Suite » : la suite exacte du plan. Il demarre sur la derniere image du plan d'avant (ou sur l'image de depart, tenue 4 s puis prolongee) et garde les personnes de leurs fiches. 4 s d'amorce facturees en plus (environ 0,32 $ par plan). Un plan ou quelqu'un parle avec notre voix passe par « Muse Reference » (les levres calees sur notre son ne marchent pas en prolongation).
- « Muse Video 2 Reference » : l'image de depart est imposee dans la consigne (« la video commence exactement par @Image1 »). La question « plan d'ouverture » de la 1.4.164 est retiree.
- La question « decoupee avec une ancienne methode » ne se pose plus avec Muse, et une seule fois par creation avec les autres moteurs ; elle dit que « Non » garde votre decoupe.
- Clip musical : consigne Muse allegee ; le calage des levres sur la voix de la chanson est inchange.
- Consigne d'un plan : nouveau bouton « Detailler par l'IA, seconde par seconde » (environ 0,01 $). L'IA qui vous assiste reecrit la consigne en detail d'apres le plan, les fiches et l'image de depart, pour que le moteur video n'invente rien ; vous la relisez avant de la garder (d'apres le guide RFIA « film realiste »).
- Grok et les autres moteurs : rien ne change (consigne de Grok verifiee identique a celle d'avant Muse).


### 1.4.164 (Muse simplement, d'apres les essais du 20/12)
- Consigne de Muse : courte et dans votre langue, comme votre essai sur le site de Muse : ce qui se passe tel que vous l'avez ecrit, avec les noms des fiches ; plus de minutage, de regles de camera ni de « Character A ». Muse monte lui-meme la scene (plusieurs plans si l'action le demande).
- Images nommees : « @Image2 est Pilote Maxime », « @Image1 est Hotesse », avec les memes noms que dans le texte.
- Fiches : retour au format visage et corps pour tous les moteurs ; le format 3 cases sans tete est retire. Un lien remet les fiches 3 cases a l'ancien format (l'ancienne fiche gardee est remise gratuitement).
- Photo de depart et Muse : Muse ne peut pas a la fois partir exactement d'une image et suivre les fiches. PhilCut propose un plan d'ouverture de 5 s qui part exactement de la photo (Muse « image »), puis la scene se fait avec les fiches ; la photo y sert de reference (memes personnes, meme lieu). Autre choix : la photo en simple reference.
- Muse avec fiches : plus d'image de depart composee ni d'image du plan suivant imposee ; la derniere image de la scene d'avant sert de reference de continuite.


### 1.4.163 (corrections de l'essai du tarmac)
- Voix entrainee : l'essai qui echouait sur « No module named 'pkg_resources' » est relance tout seul avec un remplacant de ce module. Un extrait qui commence par un long silence n'est plus refuse : PhilCut prend le passage ou l'on entend la voix.
- Mise a jour : un telechargement coupe par le reseau reprend la ou il s'est arrete, plusieurs fois s'il le faut, au lieu de finir sur « paquet incomplet ».
- Synchronisation : sans reseau, les essais s'espacent (jusqu'a 15 minutes) et le journal ne note plus une erreur par minute.
- Clic droit sur une piste vide de la ligne de temps : l'erreur « NoneType » est corrigee.
- Fiches au format Muse : faites en meme temps (environ 2 a 3 minutes au lieu de 11), la barre dit fiche par fiche ce qui est fait et en cours ; le temps de chacune est note au journal.
- « Retirer » un plan : le message « A corriger » de l'ancienne liste se recalcule.
- Verification des fiches : l'expression (sourire, regard) et les petits bijoux ne sont plus des contradictions ; la description garde son « grand sourire ».
- Les questions ne sont plus coupees a droite avec des barres de defilement : le texte revient a la ligne.
- « Ce qui ne va pas » : les sauts d'image proches sont regroupes en une seule ligne, les images doublees (24 i/s remis a une autre cadence) ne comptent plus comme des sauts, et les remarques graves passent avant.
- Comparer Muse / Grok : plus de fenetre qui cache l'apercu ; on regarde la video cote a cote, puis « Garder la gauche (Muse) » ou « Garder la droite (Grok) » sous l'apercu (les boutons restent tant que rien n'est choisi). Une prise deja faite par l'un des deux moteurs peut etre reprise : seul l'autre est paye.
- Figurants sans fiche (agents de piste, passants) : acceptes en arriere-plan, sans bloquer ; ils ne remplacent jamais un personnage.
- Personnes absentes de l'image de depart (l'hotesse et le pilote) : elles entrent dans le champ pendant le plan, en marchant ou par un mouvement de camera, comme dans la vraie vie ; la verification ne bloque plus et ne propose plus de les remplacer par des figurants. Si le plan rate, PhilCut propose de les mettre au loin sur l'image de depart.
- « Corriger le depart… » sur une vraie photo : la photo est retouchee (Nano Banana 3), plus recomposee ; tout reste sauf ce que vous demandez, et les fiches des personnes nommees sont jointes.
- Journal : chaque plan paye note le moteur, l'image de depart, les images de reference de chacun et la consigne envoyee.
- Changer de moteur video : PhilCut propose de mettre les fiches au format du nouveau moteur (l'ancienne fiche gardee est remise gratuitement) et, si vous le voulez, de refaire avec lui les plans deja faits (paye au moment de fabriquer).
- Bibliotheque de creations : une arborescence a gauche, Personnes, Musique et voix, Objets et lieux, Images et animations, Styles, avec leurs sous-classes et le nombre de fiches ; le classement est automatique.


### 1.4.162 (Blender et Muse)
- Plan 3D guide (motion design) : nouveau modele « Muse Video 2 : suit le brouillon, 19 images ». Le brouillon Blender garde la camera, les places et le minutage ; les fiches donnent les visages et l'aspect. Avant, la premiere image du brouillon est rendue reelle par Gemini avec les fiches (conseil du guide de Meta). Prix : 0,16 $ la seconde (envoyee et fabriquee) plus 0,04 $ pour l'image. Choix du modele dans les reglages du motion design.
- Eclate 3D (Atelier image) : « Video realiste (Muse)… » refait la video de l'explosion avec la vraie matiere de la photo, chaque piece a sa place et dans son mouvement. Prix demande avant.

### 1.4.161 (consignes sans negation, pour toutes les IA)
- Toutes les consignes envoyees aux IA d'images et de videos (Grok, Kling, Muse, Gemini, fiches, images de depart et d'arrivee, clips, narration, retouches, logos, pantins, motion design) sont ecrites par l'affirmative : on dit ce qu'on veut voir. Une negation ne fait rien perdre : « ne change pas le visage » devient « garder les memes traits (forme du visage, yeux, nez, bouche), cheveux, tenue, accessoires » ; « personne d'autre » devient « les personnes du plan sont exactement A et B ; C est ailleurs ».
- L'expression du visage suit le jeu : on garde les traits, pas l'expression (les sourires restent possibles).
- Un filet de securite reprend tout ce qui part vers une IA d'images ou de videos (y compris une consigne ecrite a la main) : « no text, no logo » devient « clean picture, plain unbranded surfaces »… Les repliques entre guillemets ne sont jamais touchees. Seules formules gardees : « no speech », « no music », « no singing ». Une tournure sans equivalent connu est gardee telle quelle et notee au journal.
- IA d'images de ce poste : les « no X » passent dans le champ negatif du modele, fait pour cela.
- Muse, d'apres le guide officiel de Meta : « the whole scene takes place in @Image… » pour le lieu ; « X speaks with the voice of @Audio1 » pour la voix ; une retouche dit seulement ce qui change.
- Brouillon 3D : la consigne du modele video decrit des personnes reelles (les mots mannequin, rendu, Blender en sont ecartes : ils donnent des personnages en mannequins).

### 1.4.160 (Muse : visages expressifs)
- Plan sans paroles avec Muse : la consigne dit « no speech » (formule eprouvee) au lieu de « bouche fermee », pour garder les sourires et les expressions. Meme chose pour les plans de musiciens d'un clip (« no singing, no speech »).
- La replique n'impose plus un ton « calme » : le jeu suit la scene.

### 1.4.159 (Muse : ce qu'ont appris les premiers createurs)
- Consigne Muse courte, une ligne par partie : format et rendu ; qui et ou ; ce qui se passe, minute seconde par seconde, avec la replique exacte ; camera ; lumiere ; son. « Film scene » pour garder dialogue et ambiance sans musique ; une scene sans paroles est decrite comme silencieuse.
- Tout est dit par l'affirmative (une IA comprend mal la negation) : « garder le meme visage, la meme tenue, les memes accessoires » ; seules les regles indispensables restent.
- Images envoyees a Muse reduites a 2560 px au plus (les tres grandes images sont refusees).
- Images intermediaires : les moments epingles du plan, son image d'arrivee ou, a defaut, l'image du plan suivant partent avec la demande ; le lieu sert pour les matieres, les couleurs, la lumiere et la disposition.
- Fiches au format Muse quand le moteur est Muse : 3 cases (visage de face, corps de face, dos), fond gris uni, lumiere sans ombre ; objets en 3 vues. Lien « Les refaire au format Muse » pour les fiches faites avant (les anciennes restent a cote).
- Clip avec Muse : les plans larges de groupe (3 musiciens ou plus, sans chant) partent chez Grok Reference si la clef xAI est la ; les gros plans et le chant restent chez Muse.

### 1.4.158 (Muse fait bouger les levres sur notre son)
- Assistant de creation avec Muse Video 2 : la replique d'un plan est d'abord dite par PhilCut avec la voix de la fiche, puis Muse fait bouger les levres dessus, et notre son est remis sur la video. La voix est la meme a chaque nouvelle prise (elle n'est refaite que si le texte ou la voix changent).
- Clip d'apres une chanson, moteur Muse Video 2 : un plan « Chant » ou l'on chante (30 s au plus) est fabrique sur la voix separee de la chanson ; les levres sont creees avec l'image, plus recollees apres. Seules les images sont gardees : le son du clip reste la chanson.
- Clip : « Muse chante ce plan (comparer)… » : le plan refait par Muse a cote de la version actuelle, avec la chanson ; « Garder la version Muse » si c'est mieux. Prix demande avant.
- Prolonger avec Muse garde l'ancienne facon (la voix de la fiche en modele) : Muse ne sait pas recopier un son en prolongeant.

### 1.4.157 (Muse Video 2, moteurs ranges par difficulte, comparaison cote a cote)
- Nouveau moteur Muse Video 2 (Meta, par fal.ai, 0,08 $ la seconde) : jusqu'a 20 images de reference (fiches des personnes, du lieu, des objets), la voix de la fiche, un plan jusqu'a 30 s avec le son, en 720p.
- Assistant de creation : la liste des moteurs est rangee en trois familles (scene complexe : Muse Video 2 ; scene simple ou moyenne : Grok ; autres moteurs). PhilCut regarde la scene (nombre de personnes et d'objets, longueur des plans, repliques avec une voix gardee) et conseille un moteur, avec un lien « Le prendre ».
- Avec Muse, la replique du plan est dite avec la voix de la fiche ; « Prolonger » continue la video du plan d'avant avec les fiches et la voix ; « Retoucher » change le plan sans le refaire.
- « Comparer Muse / Grok… » (page des plans) : le plan choisi est fabrique par les deux moteurs, montre cote a cote, et vous gardez le meilleur ; l'autre reste dans « Prise ». Le prix des deux est demande avant.
- Pas encore essaye avec une vraie clef fal.ai : a tester sur le plan 3 du tarmac.

### 1.4.156 (finesse du montage, serie d'animations explicatives)
- Montage automatique › « Relire le montage (bafouillages restes, eclairs d'image)… » : PhilCut reecoute le film monte (2e transcription, sur ce poste) et liste les redites, les « euh », les longs blancs restes et les plans poses au-dessus de la video qui laissent voir moins d'une demi-seconde d'image ; double-clic pour y aller, « Corriger les lignes cochees », Ctrl+Z annule.
- Les deux reels : chaque bord de coupe est glisse dans le creux de volume voisin (volume mesure toutes les 10 ms).
- Reel face camera : un plan de coupe plein cadre ne laisse plus voir un eclair du presentateur a cote d'une coupe.
- Reel d'apres ma voix : la musique est reglee 15 dB sous la voix d'apres son volume mesure.
- Fabrique IA › « Animations explicatives d'apres ce qui est dit (serie)… » : PhilCut lit ce qui est dit et propose une serie d'animations plein ecran dans le meme style (carte de chapitre a chaque point annonce, chiffres dits, comparaisons, listes, citation) ; tableau modifiable, cases a decocher ; « 2. Fabriquer la premiere et la poser » pour la regarder dans le film, changer le style ou ecrire une remarque, puis « 3. Style accepte : fabriquer les autres ». Fabrication sur ce poste, gratuite ; les animations ne laissent pas d'eclair d'image a cote d'une coupe ; bruitage discret a l'entree ; « Retirer la serie du film ».
- Les deux reels : bouton « 4. Ajouter les animations explicatives… » sur le reel monte (les grands mots du reel s'effacent sous une animation).


### 1.4.155
- Enregistrer une voix off (et Me filmer) : apres « Arreter », PhilCut attend que le fichier soit vraiment ecrit (en le disant, avec sa taille), la ou Qt l'a mis, puis lance l'ecoute amelioree ; s'il n'y a rien, il dit quel fichier manque.
- Fiche voix : la voix est decrite toute seule (sur ce poste, gratuit) des qu'un son est ajoute a une voix sans description ; « Garder son timbre » remplit aussi la Description.


### 1.4.154 (essais du 16/12 au soir)
- Reels (les deux) : bouton « ■ Arreter » pendant chaque calcul, qui rend la main tout de suite ; l'amelioration de la voix montre son avancement et s'arrete.
- Enregistrer une voix off : l'ecoute amelioree montre son avancement (blancs, amelioration, %) ; « Apres » ne reste plus grise.
- Ma bibliotheque : pastilles de couleur pour les entrees sans image (VOIX, STYLE, MODELE, MUSIQUE…) ; sous l'en-tete de chaque fiche, ce qu'est ce genre d'entree (un style musical, un modele de musique…).
- Fiche voix : « Fidelite a l'original » pour chaque usage : en gras ce qui reste presque identique (voix entrainee), signale en orange (✦) ce que l'IA invente ou refait ; la description reprend la voix decrite si elle est vide.
- Fiche voix, « Ecouter » : « Dire une phrase de mon choix avec cette voix… » ; l'essai dit la phrase, le temps ecoule, l'etape en cours, si la voix entrainee a servi ; « Arreter » rend la main tout de suite. Une voix faite de fichiers ajoutes (sans « Garder son timbre ») s'essaie aussi.
- « Continuer avec ma voix » : les voix de la bibliotheque faites de fichiers ajoutes (avec accord), dont les voix entrainees, sont dans « Voix gardee ».


### 1.4.153 (se filmer avec la camera de l'ordinateur)
- Reel d'apres ma voix et Reel face camera : bouton « ● Me filmer… » : camera et micro au choix, image en direct, « ● Enregistrer » / « ■ Arreter », « ▶ Revoir la prise », amelioration de la voix appliquee au son de la video (l'image n'est pas reencodee, la prise brute est gardee).
- Dans le Reel d'apres ma voix, la prise sert de voix et de presentateur (« Ma video », dans la vieille television).


### 1.4.152 (voix du reel au micro)
- Reel d'apres ma voix : bouton « ● Enregistrer… » a cote de la voix : la voix off se dit au micro (vumetre, amelioration : debruitage, « s » adoucis, niveau ; ecoute avant / apres ; blancs du debut et de la fin retires) ; « Utiliser pour le reel » choisit la prise, amelioration appliquee au fichier.
- Bouton « Nettoyer le son… » : la voix s'ouvre dans l'Atelier son (debruiter, souffle, spectre, niveau…) ; le son garde remplace la voix du reel, le fichier d'origine ne change pas.


### 1.4.151 (Reel d'apres ma voix)
- Fabrique IA › Video › « Reel d'apres ma voix (voix off, cadres de verre)… » : une voix off (son, memo vocal, ou video ou l'on parle) est transcrite sur ce poste ; blancs, respirations, « euh » et faux departs retires ; la voix coupee est l'horloge du montage.
- Les plans sont proposes (par l'IA en ligne, prix demande, sinon par des regles simples) et se corrigent dans un tableau : plan dans un cadre de verre flottant (bord lumineux, poussee lente, meme plan flou derriere), page machine a ecrire, page grand mot (etiquette rouge, sous-titre serif), page de cartes photo qui tombent, presentateur dans une vieille television.
- Pendant une enumeration, une grille en perspective defile derriere les plans et les mots-clefs changent de couleur quand ils sont dits ; mots-clefs grossis ; eclair a l'entree des plans ; coups negatif, stroboscope, brule.
- Presentateur : aucun, la video d'origine (gratuit) ou une photo qui parle (levres par l'IA OmniHuman, prix demande, accord coche).
- Images des plans : vos rushes, Pexels (gratuit), puis la video IA (prix demande) ; un plan sans image devient une page machine a ecrire.
- Bruitages fabriques par PhilCut (souffle, impact, machine, declic, pop, glitch), musique facultative a -17 dB ; format 9:16 ou 16:9 ; chaque retouche par une phrase donne une nouvelle version.
- Correction : dans l'apercu a l'arret, les sous-titres mot a mot apparaissent au bon moment (les mots suivent le decalage de l'extrait).
- Police Courier Prime ajoutee (licence OFL).


### 1.4.150 (Reel face camera)
- Fabrique IA › Video › « Reel face camera (une video ou vous parlez)… » : la video est transcrite sur ce poste, les blancs resserres (0,22 s entre deux phrases, 0,14 s dans une phrase), les « euh » et les faux departs coupes, le son porte vers -14 LUFS.
- Le plan est propose par temps forts (par l'IA en ligne, prix demande, sinon par des regles simples) et se corrige dans un tableau : ce qu'on voit (presentateur large ou serre, plan de coupe plein cadre, ecran partage), grand mot (Anton), accent (serif), amorce, sous-titres mot a mot.
- Plans de coupe : un melange choisi par PhilCut : vos rushes (projet et bibliotheque de plans) s'ils montrent ce qui est dit, sinon Pexels (gratuit), et la video IA seulement pour ce que rien d'autre ne montre (moteur xAI d'abord, prix total demande avant). Noir et blanc par defaut.
- Le reel arrive dans un nouvel onglet 9:16, sur la ligne de temps (modifiable a la main). « Retoucher (nouvelle version) » : une phrase (« 15 % plus serre », « grands mots 25 % plus grands ») fait une nouvelle version, l'ancienne reste.
- Textes : nouvelles animations « construit » (lettres dans le desordre qui se mettent en place), « doux », « pop », « mots » (chaque mot quand il est dit), ombre douce et lueur rouge ; police serif DM Serif Display (licence OFL) ajoutee.
- Apercu a l'arret : les textes n'y paraissent plus a moitie transparents.

### 1.4.149 (voix entrainee, sous-titres lus)
- Bibliotheque, fiche Voix : « Entrainer cette voix… ». PhilCut prend tous les sons de la fiche, retire la musique (sur ce poste), coupe aux silences et trie chant et parole, montre ce qu'il a trouve et le prix, puis entraine la voix chez Modal (une fois, environ 0,10 a 0,30 $ pris sur les 30 $ offerts chaque mois ; essai reel : 100 pas en 3 minutes). Le modele revient dans la fiche (« voix entrainee »).
- Une voix entrainee sert ensuite partout, sur ce poste et gratuitement : « Chantee avec » (Fabrique musique et « Chanter avec ma voix »), voix off, doublage, sous-titres lus.
- Voix › « Lire les sous-titres avec une voix (narration)… » : chaque sous-titre dit a son moment par une voix gardee (la personne qui fait la narration) ou de synthese, traduit si on veut (les sous-titres peuvent etre remplaces par leur traduction).
- Doublage : une voix gardee de la bibliotheque peut doubler (elle parle aussi les autres langues).
- Fabrique musique, « Chantee avec » : les voix sont listees par leur nom, avec « (voix entrainee) » quand elles le sont.

### 1.4.145 (Grok toujours au plus recent ; comprend la 1.4.143, non publiee)
- Grok comme Gemini : PhilCut lit la liste des modeles ouverts a votre clef xAI et prend le plus recent pour les images (Grok Imagine Image) et la video (Grok Imagine Video et Lite), versions stables avant les apercus. Votre choix dans « Modeles des IA » passe toujours avant. Le nom du modele vraiment utilise s'affiche pendant l'envoi et dans la liste des moteurs (« Grok Imagine 1.5 (xAI) → grok-imagine-video-2.0 ») ; le prix affiche reste celui de la version precedente, a verifier.

### 1.4.143 (listes image et son du 14/12, une voix ou deux, comparer les levres)
- Atelier image, nouvel onglet « Retouche » : peau lissee par separation de frequences (grain garde), maquillage (teinte sur levres, paupieres, joues en gardant la lumiere), deplacer un objet (sa place est remplie), filigrane (texte ou logo, coin, centre ou mosaique), export en plusieurs tailles d'un coup (web, mail, Instagram, story, Facebook, YouTube, icones .ico), suites d'actions enregistrees et rejouees sur une image ou un dossier.
- Atelier image : selection par couche de couleur (rouge, vert, bleu, luminosite, saturation) ; plume avec poignees de courbe (cliquer-glisser, Maj + glisser) ; zone protegee pendant la fluidite.
- Atelier son : son de test (ton pur, carre, dent de scie, balayage, bruits blanc / rose / brun, bip de censure) ; contraste voix / fond (20 dB conseilles) ; reperes nommes (touche M), exportes et importes au format d'Audacity ; suites d'actions sur un son ou des fichiers.
- Fabrique musique : si la consigne parle d'une voix d'homme et d'une voix de femme (par ex. voix decrite d'un fichier + « chanteuse »), PhilCut demande : homme seul, femme seule ou duo.
- Clip : « Comparer ce poste / cloud (20 s) » : un essai de 20 s au plus dans le cloud, cote a cote avec les levres faites sur ce poste et la chanson ; « Garder la version du cloud » si c'est mieux.

### 1.4.142 (levres plus fines, extrait de voix de 30 s)
- Clip : « Levres par le cloud… » propose maintenant quatre moteurs, du moins cher au plus fin : LatentSync (0,20 $ jusqu'a 40 s), Sync lipsync-2 (3 $ la minute), Sync lipsync-2-pro (5 $ la minute, dents et details du visage) et Sync sync-3 (8 $ la minute, visage de profil ou cache par un micro). Le prix du plan est affiche avant ; le choix est garde pour tout le clip et repris par « Fabriquer ».
- Voix : l'extrait de reference pour « Continuer avec ma voix » et les voix gardees va maintenant jusqu'a 30 secondes (15 avant). Pour « Chanter avec ma voix », le moteur (Seed-VC) n'utilise que 25 secondes au plus : c'est sa limite.

### 1.4.141 (clip : on ne chante face camera que la ou l'on chante)

- Les plans ou le chanteur chante face camera ne sont plus choisis d'apres la partie (couplet, refrain) mais la ou la voix isolee chante vraiment, au moins 60 % du plan.
- Colonne « Chant » : la part chantee du plan est affichee (« chante 85 % ») ; en orange sous 60 %.
- Les levres ne sont jamais refaites sur un passage ou l'on chante moins de 30 % du plan.
- A refaire : « Refaire le decoupage » pour un clip deja decoupe.

### 1.4.140 (clip d'une chanson en duo)

- Clip d'apres une chanson : role « Chant (2e voix, duo) » pour le deuxieme chanteur (une fiche de la bibliotheque chacun).
- PhilCut devine qui chante dans chaque plan d'apres la voix isolee (grave, aigue, ou les deux) ; colonne « Chant » : on corrige d'un clic. Un seul chanteur : il est a l'image et ses levres sont refaites ; les deux ensemble : plan large, sans levres refaites.

### 1.4.139 (clip : chaque plan regarde avec sa chanson)

- Clip d'apres une chanson : un clic sur un plan le montre avec son passage de la chanson (et ses levres refaites s'il y en a), pour juger la bouche en meme temps que le chant.

### 1.4.138 (credit : les IA vraiment utilisees)

- Clip d'apres une chanson et narration : les lignes de credit suivent le moteur video choisi (Grok, Kling, Omni…) et les cases cochees ; Grok (xAI) apparait quand il fabrique les plans.

### 1.4.137 (essai d'une voix : on voit ou il en est)

- Ma bibliotheque › Ecouter › « La voix de la fiche » : l'avancement s'affiche (chargement du modele, phrase 1 sur 2…), « ■ Arreter » coupe le calcul, et une erreur est toujours dite (avant, rien ne s'affichait pendant le calcul).

### 1.4.136 (bibliotheque : arreter, ecouter un style ou un modele)

- Ma bibliotheque : bouton « ■ Arreter » pendant une ecoute.
- Style musical : « Ecouter » propose aussi les morceaux du style (s'ils sont sur ce poste) ; « Ecouter un essai (30 s) » fait jouer un court morceau dans ce style par l'IA musique de ce poste, garde ensuite dans la fiche.
- Modele de musique : le meme essai, et une phrase qui dit ce qu'il contient. Un modele garde toute la fiche de la Fabrique musique (style, paroles, voix, duree) ; un style musical ne garde que le son.

### 1.4.135 (garder un resultat ; detourer puis corriger a la main)

- Atelier image, en bas : « Enregistrer ▾ » : l'objet choisi (une tete en cartoon, un logo…) ou toute l'image, dans Ma bibliotheque (Logo, Objet, Personnage ou Image) ou sur le disque (PNG transparent, JPEG, WebP, PDF). L'atelier reste ouvert.
- Onglet « Selection », « Detourer » : « Choisir le sujet automatiquement » (en rouge), corriger au pinceau, a la gomme ou au lasso, « Affiner le contour » pour coller au bord, puis « Garder seulement la zone (fond transparent) », recadree au sujet.
- « Retirer le fond de la photo » : nouveau bouton « Corriger a la main (pinceau, lasso)… » qui ouvre l'Atelier image avec le sujet trouve deja choisi.

### 1.4.134 (eclate 3D : le fond de la photo)

- Eclate en vraie 3D : Blender rend l'objet sur un fond transparent, puis PhilCut pose derriere la couleur exacte du decor de la photo (image et video). Essaye avec un vrai objet OmniPart : en pile et en explosion, textures gardees.

### 1.4.133 (deformer, selections fines, variantes ; son : wah-wah, dosage, voix par l'IA)

- Atelier image, onglet « Deformer » : fluidite (pousser, gonfler, pincer, tourner ; chaque trait est une etape), marionnette (epingles : ce qui est epingle tient, le reste suit sans se tordre), perspective (quatre coins d'un plan : redresser une facade ou un tableau pris de biais, ou poser un objet dans ce plan comme une affiche sur un mur).
- Onglet « Selection » : plume (points relies en courbes douces), affiner le contour (cheveux, fourrure, feuillage : bord progressif garde par « Detacher »), choix par couleur avec tolerance, hautes lumieres, tons moyens, ombres.
- « Variantes proches de la derniere retouche » : la meme demande refaite trois fois, on choisit la meilleure ou l'on garde l'actuelle. « Force du style » pour « Redessiner dans un style ».
- « Poussieres et rayures » : petites taches et rayures fines bouchees, sur ce poste et gratuitement.
- Atelier son : effet wah-wah ; « Dosage (direct / traite) » pour tous les effets ; « Voix par l'IA cloud » (fal.ai, prix annonce) : voix studio, bruit de fond retire, voix sourde ou de telephone rendue claire ; le resultat est garde et rejoue sans nouvel envoi.
- Eclate en vraie 3D : le fond et les textures sont rendus avec leurs vraies couleurs.

### 1.4.132 (eclate en vraie 3D : Blender, puis l'IA d'apres la photo)

- Atelier image, onglet « Objets » : « Eclater en 3D ». L'IA refait l'objet de la photo en pieces 3D (OmniPart, environ 0,20 $, gardees ensuite), on choisit la face qui ressemble a la photo, Blender ecarte les pieces en pile (comme un hamburger) ou en explosion et rend l'image, sur ce poste et gratuitement.
- « Refaire (ecart, vue) » : un autre ecart, un autre mouvement ou une autre hauteur de vue, sans nouvel envoi.
- « Rendre realiste d'apres la photo » (environ 0,04 $) : l'IA garde la place de chaque piece et lui donne la matiere de la photo ; « Avant / apres » compare avec le rendu 3D.
- « Video de l'explosion 3D » : l'objet monte, les pieces qui partent, l'eclate qui tient (3 s), ajoutee aux medias du projet.

### 1.4.131 (son : de-esseur, volume de diffusion, silences ; images : par lots)

- Atelier son, « Nettoyer » : adoucir les « s » qui sifflent (de-esseur), porte de bruit.
- « Normaliser au volume de diffusion » : YouTube et Spotify (-14 LUFS), podcast (-16), television (-23) ; la crete reste sous -1 dB.
- « Couper les silences longs » : chaque coupe apparait dans la liste et se retire une a une. « Trouver les saturations » choisit le premier passage ecrete.
- Atelier image, onglet « Reglages » : les memes reglages, la meme largeur et le meme format sur une serie d'images (par lots) ; les originaux ne changent pas.
- Retouches toutes pretes : flou d'arriere-plan, visage flou rendu net, nouveau fond de studio.

### 1.4.130 (opacite des objets, tampon de duplication, instruments separes)

- Atelier image, onglet « Objets » : « Opacite de l'objet choisi » (superposer sans ecraser) ; l'opacite fait partie des etapes.
- « Dupliquer la zone (tampon) » : la zone choisie est copiee en objet, a glisser sur un defaut ou ailleurs ; l'image ne change pas tant qu'on n'a pas fusionne.
- Separer voix, musique et bruits : case « Separer aussi les instruments : batterie, basse, autres » ; chaque piste s'ecoute et se pose a part.

### 1.4.129 (reglages de base d'une image, spectre et nettoyage du son, eclate en couches)

- Atelier image, nouvel onglet « Reglages » : luminosite, contraste, ombres, hautes lumieres, saturation, vibrance, temperature, teinte, nettete ou flou doux. Les curseurs montrent le resultat tout de suite ; avec une zone peinte, seule la zone change ; « Auto » propose, « Appliquer les reglages » en fait une etape.
- Format et taille : recadrer (zone peinte ou format 16:9, 9:16, 1:1, 4:3, 3:2, 4:5, A4), changer la taille en pixels, quarts de tour, haut-bas, redresser un horizon penche.
- Texte pose sur l'image (police, couleur, contour), deplacable comme un objet.
- « Enregistrer sous (JPEG, PNG, WebP, PDF)… » : une copie a part, l'atelier reste ouvert.
- Retouches toutes pretes par l'IA cloud : remplacer le ciel, coloriser, restaurer une vieille photo, portrait (peau, regard, sourire), esquisse vers image, vue eclatee de l'objet.
- Eclate en couches (pile d'images), gratuit et sur ce poste : onglet « Objets » › « Decouper en couches », curseur « Ecart », « Video de l'eclate… ». Les tranches sont droites : pour des elements entiers, la retouche toute prete « Vue eclatee » (cloud).
- Atelier son, « Nettoyer » : bruit par IA (voix), voix plus claire (studio), reverberation reduite, bourdonnement 50 / 60 Hz, frequence precise attenuee, bruit d'apres un passage de bruit seul, limiteur, decalage continu. « Effets » : compresseur multi-bande.
- « Voir le spectre… » : spectrogramme, repartition des frequences, frequences qui depassent ; un clic puis « Attenuer cette frequence ».
- Compresseur : attaque et relachement reglables.
- Guides et assistante : « Regler une image », « L'eclate d'une image », « Nettoyer un son ».

### 1.4.128 (cas PhiMax : tetes en logo, miroir, vignette avec mes images ; la 1.4.127 n'est pas sortie)
- Atelier image : « Tete en logo : profil, fond transparent » : le visage entoure, redessine seul dans le style choisi, tourne a droite, a gauche ou de face, en un seul passage (environ 0,04 $) ; « Garder dans ma bibliotheque (Logo) ». Styles « Cartoon americain annees 60 » et « Ligne claire ».
- Atelier image : « Retourner l'image (miroir) » (toute l'image, objets compris, annulable).
- Vignette : « Avec mes propres images... » ouvre l'atelier de logo en 1280 x 720 avec le titre ; « + De ma bibliotheque... » pose une tete, un avion... ; chaque image peut etre « Retournee (miroir) » ; « Utiliser comme vignette de la video ». Formats « Vignette video 1280 x 720 » et « Vertical 1080 x 1920 ».
- « A la maniere de » : cartoon americain annees 60, rubber hose annees 30, ligne claire (une maniere de dessiner, jamais un studio).
- Guides pour l'aide et l'assistante : « La tete d'une personne en logo cartoon », « La vignette de ma chaine avec mes propres images ».

### 1.4.126 (bibliotheque : ecouter une voix)
- Fiche voix > « Ecouter » : d'abord « La voix de la fiche, telle que PhilCut l'utilise » (quelques mots dits avec son timbre garde, sur ce poste) ; ensuite les fichiers de la fiche, chacun nomme « Fichier de la fiche : ... ».

### 1.4.125 (bibliotheque : retirer)
- « Retirer » marche de nouveau apres avoir ecoute un son de la fiche (le son ecoute tenait son fichier ouvert sous Windows) ; une erreur s'affiche au lieu de rien.
- Fiche : « Retirer un fichier ▾ » : un fichier part dans la corbeille de la bibliotheque, la fiche reste.

### 1.4.124 (clip plan par plan, vignette animee sur le film, assistante etendue)
- Clip d'apres une chanson : « Plan par plan » (coche par defaut) : on prepare l'image de depart du plan (la derniere image du plan d'avant s'il continue l'action, gratuit ; sinon composee avec les visages du groupe, environ 0,04 $), on la regarde, on paie la video, puis « Garder ce plan » ou « Une autre prise » ; ensuite le suivant. Les plans repris d'un refrain ne se fabriquent pas.
- Vignette / image fixe : « Animer sur le film (partie jaune) » : le film continue, les elements arrivent par-dessus ; la fleche suit la zone jaune, un cerne lumineux suit la zone rouge (suivi gratuit) ; titre, liste et logo fixes ; transparence exacte (aucun reste de l'image de depart) ; pose au-dessus du film.
- Assistante qui pilote PhilCut : connait maintenant le motion design, la bibliotheque, le pantin, la Fabrique musique et le clip (noms exacts de leurs elements), sans jamais cliquer ce qui paie. Guides : « Une chanson chantee avec ma vraie voix », « Un vrai logo », eclate en vraies pieces.

### 1.4.123 (mise a jour du moteur motion, vrai logo)
- Mises a jour des IA : le moteur « motion » (et « levres ») ne se dit plus « archive incomplete » ; son programme est dans un sous-dossier, la verification le cherchait a la racine.
- Vrai logo : Atelier IA > un effet logo > « Finir dans l'atelier de logo (nom en vraie police) » : le dessin en haut, le nom ecrit par PhilCut dessous, dans la couleur du dessin. Dans l'atelier de logo : « Dessin par l'IA de ce poste (gratuit) » (dessin sans lettres ; le nom ne bouge pas).

### 1.4.122 (chantee avec ma voix, integre)
- Fabrique IA > Musique : ligne « Chantee avec » sous « Voix » : « Ma voix : ... » (une voix gardee dans la bibliotheque, avec son enregistrement et l'accord). Le morceau cree est aussitot rechante avec votre vrai timbre, sur ce poste, gratuit ; « Ecouter avec la voix du moteur » garde l'original. Le choix reste. « Ranger ma voix... » ouvre la bibliotheque pour la ranger une fois.

### 1.4.121 (eclate en vraies pieces)
- Motion design > plan 3D : « Pieces 3D par l'IA d'apres le dessin » (OmniPart, 0,20 $ par sujet, compris dans le prix annonce, repris gratuitement pour le meme dessin) : le sujet dessine (le Piper) devient un objet 3D deja decoupe en ses vraies pieces ; le brouillon Blender l'eclate piece par piece puis le remonte, au lieu de formes simples. Gris par defaut ; avec « Plaquer les dessins », ses vraies couleurs.

### 1.4.120 (styles graphiques pour les logos ; 1.4.116 a 1.4.119 reunies)
- Fabrique IA > Musique : plus de doublons « Separer voix, musique et bruits du plan » et « Continuer avec cette voix » (les entrees du menu prennent deja le plan choisi).
- Atelier IA > Logo, intro, miniature : « a la maniere de » propose des styles graphiques (Saul Bass, Bauhaus, Art deco, style suisse, Art nouveau, Memphis, pop art, constructivisme, ecusson americain, minimalisme japonais, Paul Rand, Vignelli, flat design, line art) et vos styles visuels de la bibliotheque, rien d'autre ; exemple dans le champ et l'aide du bouton.

### 1.4.117 (bruitages dans le film fabrique)
- Motion design : le film fabrique en qualite a ses bruitages dans son son, comme l'apercu (on les entend dans la fenetre du resultat, ils partent avec le fichier) ; ils ne sont plus poses en double.

### 1.4.116 (brouillon 3D cadre, plan jamais coupe, phrases dans votre langue)
- Motion design : la reponse de l'IA n'est plus coupee (plus de place, une seconde demande si besoin) ; un plan 3D coupe (« Full-fr ») est refuse au lieu d'etre garde.
- Brouillon 3D : la camera recule ou vise le sujet quand il deborde de l'image ou en sort (plus de roue en gros plan a la place de l'avion).
- Un 2e personnage (« pilote_maxime_2 », « copilote ») n'est plus lie a la fiche de la bibliotheque ; la liste montre chaque dessin avec sa fiche.
- Atelier IA : la phrase des effets livres est ecrite dans votre langue ; son anglais d'origine part tel quel tant que vous ne la changez pas.

### 1.4.115 (styles de plusieurs morceaux, musique sur mesure de l'animation)
- Un seul rangement des styles : « Mes styles » sont ceux de la bibliotheque (Style musical, Style visuel) ; ils apparaissent dans « a la maniere de ».
- Un style musical se fait avec plusieurs de vos morceaux : « Ajouter un morceau », points communs (instruments, tempo de ... a ..., tonalite), description redigee par l'IA du poste et relue par vous (« Pour le moteur ») ; un ecart trop grand est signale ; « Retirer ce morceau du style ».
- Animation : « Creer la musique sur mesure d'apres l'animation » : ambiance d'apres ce qu'elle montre, a sa duree, tempo cale sur les changements de plan, style au choix (« a la maniere d'AC/DC ») ; gratuit, sur ce poste.

### 1.4.114 (sonoriser d'apres les images, mes styles, modele de musique)
- Montage > Son > Sonoriser le film d'apres les images : musique de fond, ambiance par scene et bruitages d'un coup ; vous ecoutez et decochez avant de poser.
- Mes styles « a la maniere de » : bouton « + Mon style... » dans la liste des styles (nom, description, proposition gratuite par l'IA du poste), « Modifier » et « Retirer ».
- Fabrique IA > Musique : choix visible du modele du poste (« Musique de qualite » ou « Musique rapide ») ; le choix reste, la qualite passe en premier.
- Animation gardee : la musique de fond peut etre melangee dans le fichier, avec les bruitages.

### 1.4.113 (ecoute en continu de YouTube et YouTube Music)
- Le relais d'ecoute passe la plage demandee dans l'adresse (« &range= »), comme yt-dlp, au lieu de l'en-tete que les serveurs de YouTube refusent : l'ecoute demarre sans copier le morceau.
- Si YouTube refuse encore, second recours : yt-dlp envoie lui-meme le son au lecteur, au fil de l'eau (pas d'avance rapide avant la fin du morceau). La copie du son pour l'ecoute ne vient qu'en dernier.


### 1.4.112
- Style « a la maniere de » : 26 compositeurs ajoutes, rubrique Classique (Debussy, Ravel, Tchaikovski, Chopin, Satie, Bach, Beethoven, Rachmaninov, Grieg, Saint-Saens, Bizet, Stravinski, Dvorak, Mahler, Wagner, Puccini, Verdi, Schubert, Liszt, Brahms, Faure, Prokofiev, Holst, Moussorgski, Einaudi, Philip Glass). Le moteur ne recoit jamais le nom, seulement la description du style.


### 1.4.111 (Chanter avec ma voix)
- « Votre voix » se prend aussi dans la bibliotheque (« Ma bibliotheque… ») : timbre garde ou voix parlee, avec l'accord deja donne.
- La voix de l'enregistrement est isolee sur ce poste avant d'en prendre le timbre (musique, bruits et echo retires), comme « Separer voix, musique et bruits » ; case cochee par defaut, decochee pour une voix de la bibliotheque, deja seule.
- Un fichier sans son (video muette) n'est plus pris comme morceau : PhilCut le dit et propose « Creer le morceau : Fabrique IA › Musique… ».


### 1.4.110 (shorts animes, bibliotheque d'animations, bruitages gardes)
- Motion design : nouveau reglage « Style » › « Shorts animes ». Des personnages 2D de dessin anime dans un monde 3D a traits d'encre (couleurs vives, lumiere chaude, ombres bleutees, etalonnage, flou d'objectif sur les gros plans, camera qui glisse et pousse doucement). Deux versions : gratuite (tout en code, personnages dessines par le code) ou enrichie (vos personnages et objets dessines par Nano Banana, un ou deux effets video). Inspire du skill libre claude-animated-shorts (licence MIT).
- Bibliotheque : nouvelle rubrique « Animation / plan fini ». A la fin d'une animation, « Garder dans ma bibliotheque » ; ou clic droit sur une video des medias. Dans n'importe quel autre projet : Medias › clic droit › « Depuis ma bibliotheque (animation, plan fini)… ».
- Les bruitages de l'animation sont meles dans le fichier garde dans les medias ou dans la bibliotheque (ils disparaissaient en dehors de « Poser au-dessus du film »).
- Deux personnages ne partagent plus un meme dessin (les deux pilotes etaient identiques) ; les morceaux d'un personnage de la bibliotheque (corps, bras) gardent sa fiche.


### 1.4.109 (brouillon 3D gris, registre unique des modeles)
- Plan 3D guide : le brouillon redevient gris par defaut, comme le 11/12 (la montre, le pantin) : il donne seulement les mouvements, et le modele video plaque l'aspect de vos dessins. Plaquer le dessin sur le brouillon devient une case, decochee (le dessin colle faisait de l'avion une boite decoree, recopiee par Kling).
- L'IA doit construire le sujet en vraies pieces (fuselage, ailes, empennage, helice, roues), jamais une seule boite, et les ecarter nettement.
- Un seul registre des modeles d'IA : chaque usage (dessins, retouche d'objet, plans video, plan 3D guide, objet 3D, levres, ecriture…) demande le modele de son role. Changer un role (dans PhilCut ou dans le catalogue en ligne, sans nouvelle version) change toutes les fonctions qui s'en servent. Un garde-fou refuse tout nom de modele ecrit en dur ailleurs.
- Brouillon 3D : de nouvelles formes profilees pour l'IA (fuseau pour un fuselage, aile, helice a deux pales, roue avec pneu, capot ou verriere) : un avion ressemble a un avion, et chaque piece s'eclate proprement.
- Gemini ecrit avec le plus recent modele Flash ou Pro ouvert a votre clef (il restait sur la 2.5). Les dessins indiquent « Nano Banana ».


### 1.4.108 (retours de Philippe sur l'animation Phimax)
- Motion design IA : « Retirer cette etape » a cote de « Changer cette etape ». Une etape changee ou retiree l'emporte sur la description d'origine ; un echec se dit en clair.
- Un personnage de la bibliotheque n'est plus colle en fin de description comme un mot de plus : il va la ou est le curseur, ou sur une ligne « Personnage de ma bibliotheque : Pilote Maxime (a utiliser, pas un texte a afficher) ». L'IA sait qu'un nom de la bibliotheque dit qui joue, jamais un titre a montrer ni une scene a ajouter.
- « Reprendre une creation » : la fenetre de choix est assez large pour lire les titres en entier (jusqu'a 80 % de la fenetre de PhilCut).


### 1.4.107 (etape par etape, tete 3D de repere)
- Motion design IA : sous l'apercu, les etapes du plan avec une image de chacune. Un clic montre l'etape dans l'apercu ; « Changer cette etape » ne fait reprendre qu'elle, les autres gardent leur moment, leur aspect et leurs elements.
- Atelier image › « Le montrer d'un autre angle » › « Choisir l'angle avec une tete 3D… » : une tete (visage, nez, yeux, cheveux derriere) qu'on tourne a la souris. Son image est envoyee a l'IA avec la personne, comme repere d'angle seulement : la personne garde son visage et ses vetements. L'angle est aussi dit en mots (« le nez vers la gauche de l'image »), sans ambiguite gauche / droite.
- Brouillon 3D : les dessins projetes sont plus lumineux (l'eclairage studio les assombrissait).


### 1.4.106 (le dessin colle sur le pantin 3D)
- Plan 3D guide : le dessin du sujet (le Piper jaune-orange) est projete par Blender sur les pieces du brouillon, depuis la camera, au debut du plan. Quand l'avion eclate, chaque piece emporte son morceau de dessin : le brouillon n'est plus gris et le modele video voit deja le bon aspect.
- L'IA marque elle-meme les pieces du sujet ; sinon, toutes les pieces qui ne sont ni une personne ni le decor recoivent le dessin. Les personnes gardent leur fiche.
- « Corriger » garde le dessin projete.


### 1.4.105
- Comprend la 1.4.103 et la 1.4.104, qui ne sont pas sorties : un effet de l'Atelier son (vibrato, flanger…) pouvait rendre quelques millisecondes de moins avec certaines versions de FFmpeg ; le passage garde maintenant sa longueur exacte.


### 1.4.104 (retours de Philippe sur l'animation Phimax)
- Motion design IA : la fabrication du plan 3D montre ou elle en est : « fal.ai : en file d'attente, position 3 (4 min 10 s) », puis « calcul en cours » ; la barre ne reste plus a 2 %. Pareil pour les effets video.
- Journal des echanges : chaque appel a une IA (fal.ai, Google, xAI, Higgsfield, HeyGen, Claude, Modal…) y est note, adresse sans clef, reponse et duree.
- « ✨ Ameliorer par l'IA » sous la description : la description reformulee (ordre des moments, gestes, durees), noms des images et des personnages gardes ; votre texte et la proposition cote a cote.
- Les images et les personnages de la bibliotheque deja mis s'affichent avec leur vignette ; au survol, l'image en grand. « Retirer » sur un personnage retire son nom de la description.
- Rien de paye n'est perdu : chaque dessin, effet video et plan 3D est note des qu'il est fabrique. Fenetre fermee ou PhilCut arrete, la construction suivante propose de les reprendre gratuitement (3 jours au plus, meme nom), y compris les fichiers laisses par les versions d'avant ; ils sortent du prix annonce.
- « Plan 3D par » : Gemini Omni 1.2 Flash, d'apres les dessins et le deroule (environ 0,07 $/s, compte sur 10 s). La retouche d'une video envoyee n'est pas ouverte en Europe chez Google : Omni ne suit pas le brouillon gris, Kling O3 reste le plus fidele.


### 1.4.103 (Atelier son facon Audacity, socle de PhilMusic)
- Choisir un passage a tout zoom : glisser jusqu'au bord fait defiler l'onde, Maj + clic etend le passage, debut et fin se tapent ou se posent a la tete de lecture ([ et ]), « Tout » (Ctrl+A), « Voir le passage ».
- Fonctions de base : garder seulement le passage, inverser, copier (Ctrl+C), couper (Ctrl+X, Suppr), coller a la tete de lecture (Ctrl+V), inserer un silence.
- Effets, sur le passage ou tout le son, avec un curseur de force : echo, reverberation (salle, eglise, cathedrale), chorus, flanger, phaser, tremolo, vibrato, telephone, vieille radio, voix de robot, distorsion, graves, aigus. L'echo et la reverberation debordent apres le passage, comme dans Audacity.
- Nettoyer : enlever les clics et craquements, le souffle, reparer la saturation.
- Toujours non destructif : chaque retouche est dans la liste, se retire, et se retrouve en rouvrant le son.
- L'onde se dessine en ligne (comme Audacity), et zoomee on voit la vraie forme du son. Dans la ligne de temps aussi : l'onde en ligne occupe toute la hauteur du plan, plus fine.


### 1.4.102 (retours de Philippe sur l'Atelier image et les menus)
- Atelier image : « Revenir d'une etape » (Ctrl+Z) defait aussi les objets poses : un objet tourne en 3D, redessine sous un autre angle, ajoute, detache, harmonise ou retire revient comme avant ; « Retablir » (Ctrl+Y) aussi.
- Atelier image › Objets : « Reconstituer le fond derriere l'objet (IA cloud, environ 0,04 $) ». Apres « Detacher en objet », le trou etait rempli sur ce poste, en flou ; l'IA cloud redessine maintenant ce qu'il y avait derriere (decor, personnes), le reste de l'image intact, les objets poses sans bouger.
- Menus : tout ce que propose le clic droit d'un plan se retrouve dans les menus, range par genre. Fabrique IA › Image, Video et Musique ont une partie « Sur le plan choisi (ou sous la ligne rouge) » : Atelier image, retirer le fond, personnages, changer ou effacer un objet, agrandir en 4K, faire parler, prolonger, Atelier son, separer les sons, clip de groupe, chanter avec ma voix… Montage › Image du plan : muet, supprimer en laissant un trou, copie du fichier, vignette du fichier.
- Ce qu'une fenetre est en train de faire (sa ligne d'etat) s'ecrit en violet, en gras et plus grand, dans toutes les fenetres.
- Montage › Son : « Atelier son : modifier le son du plan… » et « Separer voix, musique et bruits du plan… ».
- « Reprendre une creation en cours » (et les autres petites fenetres de choix) : la fenetre reste entiere dans l'ecran, centree sur PhilCut ; un nom tres long est coupe au lieu de l'elargir.

### 1.4.101 (l'aide pilote mieux la Fabrique IA, le motion design, la bibliotheque, le pantin, la musique et le clip)
- L'aide qui pilote (« Piloter avec moi, etape par etape ») sait maintenant ouvrir un onglet (Sequence IA, pantin…) et choisir une ligne dans une liste (un personnage de la bibliotheque, un plan du clip), ou l'ouvrir comme d'un double-clic.
- Deux boutons au meme texte dans une fenetre (« Recents » du style et de la voix, dans la Fabrique musique) portent le nom de leur cadre : l'aide ne se trompe plus de bouton.
- Les champs importants ont un nom que l'aide reconnait : idee et « Dites-le en clair » de l'assistant de creation, histoire et musique de la Sequence IA, famille de style, style, tonalite, voix, langue, phrase et lieu du clip de la Fabrique musique, format du clip, filtre de la bibliotheque, « Ou fabriquer » du motion design. Un champ sans etiquette prend le texte qui le precede ou le titre de son cadre.
- Boutons qui lancent une depense sans afficher le prix (« Fabriquer les plans », « Preparer les images », « Tout me convient… », « Faire sa fiche », « Une autre prise »…) : l'aide ne les clique jamais, elle vous les montre.

### 1.4.100 (voix ZONOS3 plus sure)
- Voix ZONOS3 : un texte long est dit par morceaux d'une ou deux phrases ; si la voix s'arrete avant la fin d'un morceau (vu a l'essai reel sous Linux), PhilCut le refait seul, jusqu'a trois fois.
- Son un peu moins fort a la sortie du moteur, pour ne jamais saturer.

### 1.4.99 (agrandir en 4K chez Modal ; voix ZONOS3 sur ce poste)
- Clic droit sur un plan video › « Agrandir en haute definition (Modal, jusqu'a la 4K)… » : SeedVR2 (ByteDance, Apache 2.0) agrandit le plan, ou sa partie en jaune (20 s au plus), en 1080p, 1440p ou 4K, et retrouve les details sans scintillement. Le son d'origine est garde ; le plan agrandi se pose au-dessus du film ; exportez en « YouTube 4K » pour en profiter. Prix montre avant (essai reel : environ 0,30 $ pour 2 s en 4K), pris sur les 30 $ offerts chaque mois par Modal. La premiere fois, Modal installe le modele (une dizaine de minutes).
- Voix ZONOS3-Mini (Zyphra, Apache 2.0), sur ce poste et gratuite : dans « Continuer avec ma voix », nouveau choix « Moteur » : ZONOS3-Mini (plus naturel, 43 langues, son a 44,1 kHz) ou Chatterbox. Un texte entier, meme long, est dit avec votre voix (ou celle d'une personne d'accord) d'apres un extrait ; l'empreinte de la voix est gardee pour les fois suivantes. A installer une fois : Preferences › IA locale › « Voix ZONOS3 » (environ 0,9 Go). Essai reel : 6,5 s de voix en une quinzaine de secondes sur un processeur.
- Nouveaux guides : « Agrandir un plan en 4K » et « Faire dire un texte avec ma voix (ZONOS3) ».

### 1.4.98 (l'aide pilote PhilCut avec vous, etape par etape)
- Aide › « Demander a l'aide » : case « Piloter avec moi, etape par etape ». On ecrit ce qu'on veut (« fais le plan 3 du tarmac ») ; l'assistante annonce une etape, « Suivant » la fait (ouvrir, remplir la description, cocher, choisir l'IA), PhilCut relit l'ecran, puis elle propose la suivante. Elle tient compte de ce qui a reussi ou rate.
- Elle connait les noms de votre bibliotheque de creations (pilote Maxime, Falcon 10…) et les IA dont vous avez la clef.
- Quand c'est ambigu, elle pose une question avec des choix a cliquer.
- Elle ne clique jamais un bouton payant : elle le montre, vous cliquez, la fenetre affiche le prix.
- Nouveau guide : « Faire piloter PhilCut par l'aide, etape par etape ».

### 1.4.97 (changer un objet dans une video, le reste intact ; Modal)
- Clic droit sur un plan video › « Changer un objet dans ce plan (le reste intact)… » : un clic sur l'objet (ou un rectangle), une phrase (« une canette de Pepsi bleue »). fal (LTX-2.3) refait seulement l'objet sur la partie en jaune, ou tout le plan (20 s au plus) ; PhilCut recolle l'image d'origine autour, image par image, et garde le son. Le plan refait se pose au-dessus du film ; l'original reste dessous. Prix montre avant (environ 0,27 $ pour 5 s en 720p).
- Detourage de l'objet sur tout le plan : « Sur ce PC » (gratuit, plus lent) ou « Modal » (SAM 2.1, precis, quelques centimes), avec le jeton Modal des Preferences.
- Le module Modal est maintenant dans PhilCut (Windows et Linux) : le bouton « Verifier » du jeton Modal fonctionne.
- Nouveau guide : « Changer un objet dans une video (le reste intact) ».

### 1.4.96 (jeton Modal)
- Preferences › IA : « Jeton Modal (calcul GPU haut de gamme) », sous la forme identifiant:secret (ak-…:as-…), range dans le coffre du systeme comme les autres clefs, avec un bouton « Verifier ». Modal servira, sur votre clic, aux rendus « haut de gamme » trop lourds pour le PC (30 $ de calcul offerts chaque mois). Le calcul lui-meme arrive dans une prochaine version, apres un essai reel.

### 1.4.95 (une zone changee, le reste intact ; une partie de photo dans un style)
- Atelier image : nouveau moteur « Nano Banana 3 » (Google, decembre 2026), avec la clef Gemini ou la clef fal (la, avec le vrai masque). Il change un seul objet sans toucher au reste.
- Garantie quel que soit le moteur : case « Hors de la zone, garder l'image d'origine » (cochee) ; PhilCut recolle l'image d'origine autour de la zone, bords adoucis. Exemple : seule la canette de Coca devient du Pepsi.
- « Redessiner la zone dans un style » : Cartoon, Dessin anime 3D, Manga, Aquarelle, Realiste, Ma charte, ou « Autre » ecrit a cote ; des precisions libres (« vu de profil ») ; fond transparent. Le resultat arrive comme un objet a placer ou a enregistrer, sans passer par la bibliotheque.
- Motion design IA : « + Mon image… » propose aussi « Une partie de l'image, redessinee dans un style » : glisser un rectangle ou cliquer le sujet pour le detourer, choisir le style, « Redessiner », « Utiliser ».
- Nouveau guide : « Changer un seul objet d'une photo (le reste intact), ou redessiner une partie en cartoon ».

### 1.4.94 (l'aide qui agit, pas a pas)
- Aide › « Demander a l'aide » : la reponse devient un pas a pas. Pour chaque etape : « Montrez-moi » (le menu s'ouvre, ou l'element de la fenetre clignote), « Faites-le pour moi » (l'aide ouvre, clique, coche, remplit la description, choisit dans une liste), « Tout faire » (elle enchaine et s'arrete quand c'est a vous : un fichier a choisir, un resultat a regarder). Si vous faites l'etape vous-meme, elle passe seule a la suivante.
- L'aide voit maintenant les boutons, cases, champs et listes des fenetres ouvertes (leurs textes exacts) : elle peut guider a l'interieur d'une fenetre, pas seulement dans les menus.
- Toute depense reste demandee par la fenetre elle-meme, prix affiche : l'aide clique comme vous.
- Nouveau guide : « Mettre mes propres personnages (pilotes, directrice…) et mes images (logo) dans une animation ».

### 1.4.93 (motion design IA : mes images, choix des IA video)
- « + Mon image… » : un logo, une livree, la photo d'un objet. Pour chacune, son role : « telle quelle » (posee sans retouche, gratuit) ou « modele a redessiner » (redessinee au style de l'animation, memes formes, couleurs et marquages ; environ 0,04 $). Double-clic : change le role. Ecrire son nom dans la description dit ou elle sert. Gardees avec les modeles d'animation.
- Look pro : « Effets video par » et « Plan 3D par » (Kling, Grok…) choisis dans la fenetre, avec le prix pour 5 s ; « Plan 3D guide fait par » aussi dans les Preferences.
- Le recapitulatif avant paiement dit quelles images sont posees telles quelles et lesquelles sont redessinees.

### 1.4.92 (correction du brouillon 3D)
- Corrige : dans la version tout-en-un (Windows et Linux), le brouillon 3D s'arretait avec « blender_scene.py could not be opened » : le script que Blender execute n'etait pas livre dans le paquet. Il l'est maintenant, et l'auto-controle de la fabrication verifie sa presence.

### 1.4.91 (pantin depuis ma bibliotheque)
- Personnage anime (pantin) › « + Nouveau personnage… » › « Depuis ma bibliotheque (sa fiche devient le pantin)… » : on choisit un personnage de la bibliotheque de creations (la directrice, le pilote…) ; sa fiche sert d'image de reference, le pantin a le meme visage et la meme tenue (environ 0,09 $, prix affiche avant).
- L'ancien « Un de mes personnages… » s'appelle « Un de mes pantins deja faits… » : ce sont les pantins deja fabriques, pas la bibliotheque.

### 1.4.90 (Blender dans les Preferences)
- Preferences › IA locale : nouveau groupe « Logiciels libres utilises par PhilCut » avec Blender (brouillon 3D, environ 400 Mo). On coche : il se telecharge depuis blender.org dans la file des telechargements, comme les IA (progression, pause, reprise). On decoche : il est retire. Un Blender deja installe a part sur le poste est reconnu et laisse tel quel.

### 1.4.89 (goodies au style des vignettes, personnages de la bibliotheque en 3D, raccord du plan 3D)
- Goodies : nouvelle famille « Au style de mes vignettes » : titre a deux couleurs qui arrive avec un rebond (mots en couleur entre asterisques), liste dont les cases se cochent une a une, fleche courbe qui se trace, medaillon qui s'ouvre, coup de pinceau avec texte. Meme style que les vignettes (Elegant, Minimal, Cinema, Ma charte, Chaine YouTube…), choisi dans l'Inspecteur, avec la couleur d'accent ; apercu anime dans la galerie ; sortie en fondu.
- Motion design IA : « + Personnage de ma bibliotheque… » ajoute un nom a la description ; un personnage ou un objet de la bibliotheque nomme dans la description est dessine d'apres sa fiche (meme visage, meme tenue).
- Brouillon 3D : les personnes sont jouees par un mannequin articule (saluer, presenter, montrer, salut militaire, bras leves, bras croises, mains sur les hanches, applaudir, parler, s'incliner, marcher, s'asseoir) ; la fiche du personnage part avec le brouillon et l'habille dans le plan final (Kling).
- Raccord dessin → plan 3D : a la fabrication, PhilCut compare les images autour de l'entree et de la sortie du plan (gratuit). Si l'image saute, il pose seul un fondu de 0,3 s, puis propose, prix affiche : refaire le plan avec l'image de depart imposee, ou tout ce passage en 3D (le plan commence 4 s plus tot, brouillon montre avant).
- Aide › Comment faire… : guide « Poser dans le film un titre, une liste qui se coche, une fleche, au style de mes vignettes » ; le guide du brouillon 3D explique les personnages et le raccord.

### 1.4.88 (plan 3D guide dans le motion design IA)
- Motion design IA (look pro) : nouvelle case « Plan 3D guide (Blender, puis Kling ou Grok) ». Pour un moment difficile a dessiner (un objet qui s'eclate puis se remonte, qui tourne, une camera qui traverse), l'IA prevoit un plan 3D guide :
  - Blender (logiciel libre, environ 400 Mo, telecharge une fois par PhilCut, avec votre accord) fait un brouillon gris gratuit qui fixe la camera et les gestes, seconde par seconde ;
  - la fenetre « Brouillon 3D » le montre ; on le corrige en clair (« les ailes s'ecartent plus ») ; ou on s'en passe (le moment est alors dessine) ;
  - Kling O3 (fal.ai) le suit avec l'aspect de vos dessins ; sinon Grok le rend reel d'apres la consigne ; prix annonce au debut ;
  - le plan se pose en plein cadre sous l'animation (HyperFrames ou Remotion) ; le sujet dessine arrive a la place exacte ou le plan commence, pour un raccord propre ; titres et etiquettes peuvent passer par-dessus.
- Un geste anime par le code (un salut) : l'IA fait dessiner le bras a part, pour le faire tourner a l'epaule.
- Aide › Comment faire… : guide « Un objet qui s'eclate, tourne ou une camera qui traverse, dans une animation ».

### 1.4.87 (vignettes : styles, medaillon, image par l'IA, vignette animee)
- Outils › Vignette de la video : cinq nouveaux styles. Sobres : « Elegant », « Minimal », « Cinema », « Ma charte » (l'accent et la police de la charte de vos animations). Charge : « Chaine YouTube » (titre penche, coup de pinceau, cases cochees sur une etiquette).
- « Voir tous les styles… » : votre vignette dans chaque style, cote a cote ; un clic choisit.
- Zone violette : un medaillon rond, avec l'image d'un autre instant du film.
- « Embellir par l'IA » (Gemini, sinon Grok ; environ 0,04 $, prix demande avant) : meme scene, memes visages ; un second clic revient a l'image du film.
- « Animer en intro… » : la vignette devient une intro de 2 a 6 s (le titre arrive avec un rebond, la liste ligne apres ligne, le medaillon s'ouvre, les fleches se tracent) ; on la regarde, puis on la pose au debut du film ou a la ligne rouge. Gratuit, sur ce poste.
- Aide › Comment faire… : guide « Faire la vignette de la video, choisir son style et l'animer en intro ».
- Corrige : une liste de pastilles dans une tres petite vignette faisait une erreur.

### 1.4.86 (cadre agrandi, images clefs adoucies, anti-scintillement, video 360, aide)
- Atelier image › Effacer › « Agrandir le cadre (l'IA invente les bords) » : au format 16:9, 9:16, 1:1, 4:3, 4:5 ou plus large de partout ; la photo d'origine reste intacte, au milieu ou d'un cote ; Gemini ou Grok peint les bords (environ 0,04 $, prix demande avant) ; la phrase dit quoi y mettre.
- Images clefs : « Allure de ce trajet » dans l'Inspecteur (reguliere, douce, accelere, freine, avec rebond), « Meme allure pour tous les trajets » ; l'export suit la meme allure que l'apercu.
- Fleche : « Regarde la ou il va » : elle tourne toute seule le long de son trajet.
- Effet « Anti-scintillement » (Correction) : LED, neon, ecran filme, timelapse ; toute l'image qui clignote ou bandes qui defilent.
- Effet « Video 360° : choisir la vue » (Correction) : un rush de camera 360° (panorama 2:1 ou double fisheye) devient une vue normale ; direction et largeur du champ reglables ; vue fixe sur le plan.
- Aide › Comment faire… : sept nouveaux guides (faire bouger un element, scintillement, video 360, ecran dans l'image, retoucher une photo, objet ou personne qui bouge, effets IA par style).

### 1.4.84 (deflouter par les IA de PhilCut)
- Atelier image › Effacer › « Deflouter en cloud » : Gemini ou Grok (l'IA choisie en haut) rendent la photo nette, plus fort que sur ce poste, surtout pour un gros bouge ou du texte ; avec une zone peinte, seulement cette zone ; environ 0,04 $, prix demande avant l'envoi.

### 1.4.83 (objet 3D sur ce poste, deflouter)
- Objet 3D fait sur ce poste (TripoSR) : il arrive de face (il arrivait de dos) ; essai reel reussi, environ 10 s sur le processeur.
- Deflouter (NAFNet) : marche sur toutes les tailles d'image (les petites images faisaient une erreur) ; gain reel mais modeste sur une photo bougee, rien sur du texte net.

### 1.4.82 (personnages, ecran dans l'image, reflets, fenetres revues)
- Clic droit sur un plan › Personnages :
  - « Mettre en valeur un personnage » : un clic sur la personne, elle est suivie ; elle est eclairee, le fond attenue (aussi dans « Effet sur un objet qui bouge »).
  - « Visages plus nets » : chaque visage est repere, refait net (GFPGAN) puis recolle, sur tout le plan ; « Force » garde la ressemblance.
  - « Retouche beaute » : yeux plus lumineux, dents plus blanches, visage un peu affine, maquillage leger ; sur une photo (image de depart, de fin de rush) ou un passage de 6 s au plus.
  - « Silhouette » : la personne un peu affinee, les jambes un peu allongees ; sur une photo ou un passage court.
  - « Garder cette image dans les medias » : l'image retouchee sert ensuite d'image de depart ou d'arrivee d'un plan IA.
- Une photo dans la timeline : la retouche remplace l'image du plan (Annuler pour revenir).
- Preferences › IA locale : modele « Visages » (YuNet, 2DFAN4, GFPGAN 1.4 ; environ 440 Mo), essaye avant d'etre propose.
- Barre d'outils de la timeline : « Visages nets » pour une video ; « Beaute » et « Silhouette » pour une photo.
- Effet « Ecran dans l'image » (Effets › Wahou) : un mur, une fenetre, une television, un panneau du plan devient un ecran ou passe une video ou une image du projet, en perspective ; Inspecteur › « Placer l'ecran… » (quatre coins a glisser, apercu de la video) et « Suivre l'ecran… » (la zone suivie quand la camera bouge) ; les personnes qui passent devant restent devant.
- « Changer le fond (detourage) » et « Fond vert » : la personne (ou le sujet) se place ou l'on veut sur le nouveau decor, a la taille voulue.
- Atelier image › Effacer : « Reflets » (sur une vitre, des lunettes, un verre ou un objet brillant, reflet d'objectif), par l'IA cloud, toute l'image ou la zone peinte.
- Effacer un objet lumineux (spot, lampe, ecran) : sa lumiere part avec lui (halo, tache de lumiere, rayons) ; « Chercher son ombre, son reflet et sa lumiere » sur ce poste, et la case « Et la lumiere qu'il emet » en cloud.
- Atelier image › Objets › « Tourner en vraie 3D » : l'objet choisi devient un objet 3D (IA cloud fal.ai : TRELLIS, le moins cher, ou Hunyuan 3D, plus fin ; prix demande la premiere fois), puis se tourne a la souris (face, trois quarts, profil, de dos, vu de dessus, pencher) et revient dans l'image sous cet angle ; « Harmoniser » accorde ensuite sa lumiere ; le retourner ensuite ne coute plus rien. « Ouvrir un objet 3D (.glb) » pour un objet 3D deja fait. Sur ce poste, gratuitement : « Ce poste (TripoSR) », moins fin, le dos devine (modele « Objet 3D » de Preferences › IA locale, environ 440 Mo, propose une fois son essai reussi).
- Atelier image › Effacer › « Deflouter » : flou de bouge ou de mise au point defait par NAFNet sur ce poste (modele « Deflouter une photo », environ 90 Mo, propose une fois son essai reussi) ; sans lui, les details sont accentues par OpenCV.
- Effets IA facon CapCut : Atelier IA › Image, « Fait par » ce poste (gratuit), Gemini ou Grok (cloud, environ 0,04 $, accord demande) ; l'image est refaite dans le style choisi, personnes et cadrage gardes. Atelier IA › Video : « Grok : anime japonais, film d'animation 3D, pate a modeler, crayon, aquarelle, neon cyberpunk, sous la neige, mon effet » sur la partie en jaune (cout affiche avant l'envoi).
- Fenetres revues pour que rien ne sorte de l'ecran ni ne soit coupe : Atelier image (onglets qui vont a la ligne, reglages qui passent a la ligne), Labo Grok (plus de defilement horizontal, <IMAGE_0> lisible), Export ; un test le verifie a chaque version, police agrandie.

### 1.4.81 (effets qui suivent un objet, mise au point, recherche dans les rushes, camera, vitesse)
- Clic droit sur un plan video › « Effet sur un objet qui bouge » : un clic sur l'objet, il est suivi (SAM 2, sur ce poste) ; flou, pixels, noir et blanc, eclaircir, assombrir, couleurs vives, tons chauds ou froids, cacher : sur l'objet ou autour. « Voir sur cette image » avant d'appliquer, puis « Remplacer le plan » (Annuler pour revenir).
- « Mise au point apres coup » : un clic sur ce qui doit etre net, le reste se floute selon la distance (modele Profondeur). Deux clics a deux moments : bascule de point.
- Outil « Chercher dans les rushes » (Assistant) : un mot dit (paroles lues par Whisper, gratuit) ou une chose vue (images decrites par l'IA cloud, cout affiche) ; les instants trouves avec leur image, un clic y va ou pose le passage dans le montage.
- Effet « Mouvement de camera » : zoom cinema, recul, travelling, panoramique, diagonale, avec une courbe douce, reguliere, qui accelere ou qui freine.
- Effets IA › Video : relief 2,5D (travelling lateral, la camera monte, recule, petite orbite, effet vertigo) grace a la carte de profondeur.
- Vitesse : courbes de vitesse (heros, bullet, montage, saut, entree et sortie flash, personnalisee en 5 points) ; la duree obtenue est affichee, la suite du montage suit.
- Barre d'outils de la timeline selon le plan choisi (sur la ligne des outils, a droite) : couper, vitesse, camera, effets, sur un objet, mise au point, effacer, cadrage, stabiliser, supprimer (relief et atelier image pour une photo, atelier son pour un son).
- Effet « Masque par couleur » : garder une seule couleur (le reste en noir et blanc), l'enlever, changer sa teinte ou la renforcer ; la pipette du selecteur prend une couleur a l'ecran.
- Effet « Retouche de peau » : seules les zones couleur peau sont lissees, le grain est garde.
- Nettete : methode adaptative sans halo (par defaut), details fins ou classique.
- Import : une video HDR ou filmee en mode Log est signalee, avec ce qu'il faut faire.
- Texte : couleur par lettre (selection + couleur, arc-en-ciel) ; l'arabe et l'hebreu s'ecrivent de droite a gauche avec une police qui a leurs lettres.
- Export : nom du fichier fait tout seul (projet, date, format, version v1 v2…), jamais un fichier existant ecrase.
- Plan de liaison : Grok Imagine part de la derniere image du plan A et arrive sur la premiere du plan B (prix affiche et demande avant).

### 1.4.77 (distractions, ombre et reflet)
- Atelier image, onglet Effacer : « Reperer les distractions » (cloud, environ 0,01 $) : l'IA liste ce qui encombre la photo (passants, voitures, poubelles, panneaux, fils, cones, taches…), jamais le sujet principal. Chaque trouvaille est entouree, avec une case. « Effacer les distractions cochees » : sur ce poste et gratuit (SAM 2 + LaMa) ; les fils et cables coches partent en cloud.
- « Chercher son ombre et son reflet (gratuit) » : une fois l'objet choisi, son ombre portee nette et son reflet (eau calme, vitre, sol brillant) sont trouves et ajoutes a la zone, chacun avec sa case. Une ombre tres douce peut passer inapercue : un clic dessus l'ajoute.
- Video, « Effacer un objet de ce plan » : case « Avec son ombre et son reflet » (reperes image par image).


### 1.4.76 (correctif)
- Debruiter : SCUNet marche reellement (essai reel : 22,5 dB avant, 41,8 dB apres) ; en 1.4.75 il passait a OpenCV sans le dire clairement.


### 1.4.75 (images : avant / apres, harmoniser, debruiter ; interface)
- Atelier image : « Avant / apres » en bas : l'image d'origine (ou l'etape d'avant) d'un cote d'une barre a glisser, gauche | droite ou haut | bas, ou en bascule d'un clic.
- Objets : « Harmoniser (IC-Light, sur ce poste) » : l'objet pose reprend la lumiere du decor qui l'entoure, avec une ombre de contact (complement d'environ 1,7 Go du modele « Refaire la lumiere », demande au premier usage). L'ancien devient « Harmoniser vite (couleurs et ombre) ». Nouveau : « Fusionner les objets dans l'image ».
- Effacer : « Avec son ombre et son reflet » pour l'effacement en cloud (ombre portee, reflet dans l'eau ou une vitre, traces). « Debruiter » (force reglable, zone choisie ou toute l'image) : SCUNet sur ce poste (Preferences › IA locale, environ 70 Mo), sinon OpenCV.
- Interface : barres de defilement bien plus visibles, onglets aux coins arrondis, boutons-menus (« Ajouter… » et autres) qui s'ouvrent au survol de la souris.


### 1.4.74 (effacer un objet dans une video, projecteur)
- Menu d'un plan video : « Effacer un objet de ce plan… ». Un clic sur l'objet (clic droit : ce qui n'en fait pas partie), « Suivre l'objet » (SAM 2.1 le repere sur tout le passage, en rouge, a verifier au curseur), puis « Effacer » : Rapide (LaMa image par image, lisse dans le temps, pour un plan fixe) ou Soigne (MiniMax-Remover, meme quand la camera bouge ; poids sous licence non commerciale). On regarde, puis « Remplacer le plan » (Annuler pour revenir). 20 s au plus a la fois.
- Effet « Projecteur » (Look et couleur) : faisceau d'une source vers une cible, tache lumineuse, cone visible comme dans la fumee, reste de l'image assombri. Fixe, en balayage (cible 1 vers cible 2) ou qui suit une personne ou un objet. Dans l'Inspecteur : « Placer sur l'image… » (glisser source et cibles, apercu du faisceau) et « Suivre… ».
- A installer une fois : Preferences › IA locale, « Suivre un objet sur tout un plan » (environ 160 Mo) et, pour la methode soignee, « Effacer un objet dans une video » (environ 3 Go). Le petit moteur Labo se met a jour tout seul au premier calcul (quelques Mo).


### 1.4.73 (chanter avec sa voix, refaire la lumiere d'un objet : sur ce poste, gratuit)
- « Chanter avec ma voix… » (Fabrique musique, une fois le morceau cree ; menu d'un morceau sur la timeline) : la voix du morceau est separee de la musique, prend le timbre de votre enregistrement (Seed-VC, fait pour le chant : melodie et paroles gardees), puis est remise sur la musique. Reglages : Ressemblance (plus libre / plus proche), un peu de la voix d'origine, octave plus bas ou plus haut, qualite. Essai sur 20 s avant tout le morceau. Case d'accord obligatoire (votre voix ou celle d'une personne d'accord).
- Atelier image, onglet Objets : « Refaire la lumiere de l'objet » (IC-Light) : direction (gauche, droite, haut, bas) et ambiance (soleil couchant, studio, neon…) ou une phrase ; le contour de l'objet ne change pas.
- A installer une fois : Preferences › IA locale (« Chanter avec ma voix », environ 2,5 Go ; « Refaire la lumiere d'un objet », environ 4 Go ; plus le moteur « Levres » s'il manque). Windows ; carte NVIDIA conseillee (sans elle, calcul bien plus lent).
- « Couleur de voix » de la Fabrique : l'aide renvoie vers « Chanter avec ma voix… » pour une vraie voix a soi.


### 1.4.72 (voix : dire ce qui se passe vraiment)
- Fabrique musique : « Voix de reference » devient « Couleur de voix » ; l'aide dit d'emblee que le moteur n'en prend qu'une couleur de timbre (voix proche, ni cette voix ni sa facon de chanter, differente a chaque creation).
- « Continuer avec cette voix… » : l'aide precise que la voix parle, elle ne chante pas.

### 1.4.71 (lecture en continu, plans IA plus surs)
- Musique et videos en ligne : lecture en continu, sans telechargement (comme SmartTube). yt-dlp donne l'adresse du flux et ses en-tetes ; un petit relais sur ce poste (127.0.0.1) les presente au serveur et ne demande que ce qui est ecoute. On peut glisser le curseur. Si le flux est refuse, PhilCut copie le son pour l'ecoute, efface a la fermeture.
- Assistant de creation : avant de payer, l'IA verifie que l'image de depart de chaque plan va avec son action (environ 0,01 $ par plan). Sinon, elle le dit et propose une action qui part de cette image (« Prendre l'action proposee », « Corriger d'abord » ou « Fabriquer quand meme »).
- Plans fabriques : les sauts brusques (coupe, personne qui change de place dans le meme decor) sont reperes, au debut comme plus loin, et notes dans les defauts du plan avec leur instant.
- Plans fabriques : la video est reecrite sans reencodage pour que ses temps partent de 0 ; le lecteur de Windows sautait ses premieres images.

### 1.4.70 (voix de reference, menage des ecoutes)
- Fabrique musique : avec une voix de reference, la ligne « Voix » affiche « Voix de reference (choisie plus bas) » et « Sans paroles » se decoche : il n'y a rien d'autre a choisir.
- Les copies d'ecoute (musique et videos en ligne) sont effacees a la fermeture de la fenetre et au demarrage de PhilCut ; pendant les recherches, seules les 4 dernieres restent.

### 1.4.69 (ecouter ce qui est trouve en ligne)
- Musique en ligne et videos en ligne : YouTube refuse desormais la lecture directe de ses adresses (la lecture restait a 0:00). Le son (ou une version legere de la video) est d'abord copie dans un dossier d'ecoute temporaire de ce poste, puis lu ; quelques secondes d'attente, une seule fois par titre.

### 1.4.68 (musique remise au propre, atelier image avec objets, projecteurs et bibliotheque)
- Fabrique musique : « 1. S'inspirer d'un morceau » passe en tete, avec trois boutons visibles (« Un fichier de ce poste… », « Musiques libres et en ligne… », « Ma bibliotheque… ») et « Recents ». La case « Ce morceau est a moi, ou libre de droits » est visible tout de suite : cochee, on peut partir de son morceau et le reorchestrer.
- Voix de reference : trois boutons visibles et la case « C'est ma voix, ou la personne qui chante est d'accord ».
- Morceaux recents : les 20 derniers morceaux choisis ou trouves (fichier, musiques libres, en ligne), dans la Fabrique et sur les cartes Style et Voix de l'assistant.
- Assistant, « Une musique ou une chanson » : la premiere page ne montre plus rien de la video (etapes, exemples, style visuel) et dit ou se trouvent le morceau dont s'inspirer et la voix de reference (etape « 2. Ce qu'il faut »).
- Style musical : « Reprendre un modele… » de la Fabrique propose aussi les styles musicaux. Un style cree d'apres un morceau garde ce morceau : repris dans la Fabrique, on peut en rester proche (« Proche du morceau »). Instruments en plus et en moins, gardes avec le style ; nouveau champ « Sans » dans la fiche musicale. La fiche du style dit ou elle sert.
- Atelier image : zoom (−, +, Ajuster, 1:1, Ctrl + molette, clic du milieu pour se deplacer) ; « Revenir d'une etape » et « Retablir » toujours visibles en bas (Ctrl+Z, Ctrl+Y).
- Atelier image › Objets : un objet ajoute a des poignees (coins : taille, rond vert : angle, ✕ ou Suppr : le retirer) ; « Detacher en objet » transforme la zone choisie (une personne, un objet) en objet deplacable, le trou derriere etant rempli ; inclinaison 3D (gauche / droite, avant / arriere) et miroir, sans perte ; « Le montrer d'un autre angle » redessine l'objet par l'IA cloud (environ 0,04 $) ; ajout depuis un fichier ou depuis la bibliotheque.
- Atelier image › Lumiere : un ou plusieurs projecteurs, chacun avec sa source (☀) et son point vise a glisser, sa couleur (palette ou pipette dans l'image), sa force et la largeur de son faisceau.
- Atelier image › Bibliotheque : placer ou remplacer un element de la bibliotheque (ancienne fenetre « Remplacer un element… »). Le cadre trace donne la taille (tete en haut, pieds en bas, a l'echelle des personnes voisines) ; « Ce qu'il fait, comment il se tient » ; « Ce qui disparait » est facultatif. Sans cadre, Gemini trouve seul ce qui disparait.
- Clic droit sur un plan › « Transition avec le plan suivant (avec son bruitage) » : toutes les transitions, dont « Page qui se tourne », sans devoir cliquer pile sur la coupe.

### 1.4.67 (un film dans la decoupe du fond vert)
- « Fond vert : poser un decor dessous… » cherche la zone verte (ou bleue) dans toute l'image : tout le fond, ou seulement un ecran de telephone, de tele, un panneau. Dans ce cas, le film se cale tout seul dans le cadre droit de la zone (au debut du plan ; ajustable dans l'inspecteur › Transformer).
- Film plus long que le plan : on choisit le moment ou il commence. Film plus court : il s'arrete sur sa derniere image jusqu'a la fin du plan.
- Fond rendu transparent par couleur : tolerance de depart plus juste (0,18) ; les gris et les verts fonces du sujet ne deviennent plus a moitie transparents.

### 1.4.66 (atelier image complet, lumiere, decor sous un fond vert, Shorts plus soignes)
- Fond vert : clic droit sur le plan › « Fond vert : poser un decor dessous… » (ou le bouton de l'inspecteur › Transformer). L'image ou la video choisie se pose sous le plan, sur toute sa duree ; le plan monte d'une piste s'il etait sur la piste 1 ; la couleur du fond est reperee sur les bords et devient transparente (sans fond uni : la personne est gardee par le detourage IA du poste).
- Atelier image : choisir la zone au pinceau, au lasso ou d'un clic sur l'objet (clic droit : retirer). Effacer sur ce poste (LaMa s'il est installe, sinon OpenCV) ou en cloud. « Par une phrase » : « enleve les fils electriques et les oiseaux », « ajoute un nuage dans la zone » (Gemini ou Grok, environ 0,04 $, toute l'image ou seulement la zone choisie).
- Atelier image › Lumiere : d'ou elle vient (8 directions ou de face), sa couleur, sa force ; sur l'objet ajoute, la zone choisie ou toute l'image ; le relief vient du modele « Profondeur » s'il est installe. Les objets ajoutes peuvent etre des dessins SVG : toujours nets, a toutes les tailles ; une image est recalculee depuis son original au moment de la poser.
- Nouvel effet video « Lumiere » (Effets › Look et couleur) : memes reglages, sur tout un plan.
- Preferences › IA locale : deux modeles a telecharger, dans le dossier commun a tous les logiciels : « Choisir un objet d'un clic (SAM 2) » et « Effacer et remplir (LaMa) ».
- Shorts : les plans nets sont preferes ; sous-titres animes mot a mot ; titre d'accroche pendant les 2 premieres secondes ; « Publier sur YouTube… » propose apres la creation.
- Lecture avec les effets (▶✦) : elle demarre apres 3 s preparees au lieu de 15 ; la suite se prepare pendant la lecture.

### 1.4.65 (ambiance sonore, Shorts et resume, atelier image)
- Montage › Son › « Ambiance sonore d'apres l'image… » : PhilCut decoupe le film en scenes et propose pour chacune un fond (mer, foret, vent, pluie, ville, cabine, foule, interieur, campagne) et des bruitages ponctuels ; l'IA cloud peut les choisir en regardant une image par scene (cout montre avant). On ecoute avant / apres, puis tout se pose sur une piste « Ambiance » (une seule annulation).
- Montage › Montage automatique › « Shorts ou resume… » : soit n Shorts verticaux (9:16, sous-titres, titre d'accroche, personne recadree au centre), soit un resume de 1, 2, 3 ou 5 minutes avec fondus et chapitres YouTube copies dans le presse-papiers. Les passages sont choisis par les paroles, l'action et / ou l'IA ; chacun se revoit (▶) et se decoche avant de creer. Le resultat s'ouvre dans un nouvel onglet.
- Clic droit sur un plan › « Retoucher l'image (effacer, ajouter, lumiere)… » : sur la photo ou sur l'image de la ligne rouge, peindre ce qu'il faut effacer (sur ce poste, ou en cloud par Gemini ou Grok, cout montre avant) ; ajouter une image detouree qu'on glisse, agrandit et tourne ; harmoniser sa lumiere avec la scene (sur ce poste, ou 3 variantes en cloud). Le fichier d'origine n'est jamais modifie ; une photo est remplacee dans le plan, une image de video se pose 3 s sur la piste du dessus.
- Labo local (SAM 2, LaMa, IC-Light, MiniMax-Remover) : affiche, pas encore disponible, a essayer ensemble sur la carte graphique.

### 1.4.64 (PhilCut pilote par l'IA, Mes enchainements)
- « Dites-le en clair » avec l'IA cloud : l'IA preferee (Edition › Preferences › IA › « IA qui pilote PhilCut » : Claude par defaut, Gemini ou Grok) recoit l'etat du montage et une vignette par plan ; si elle ne repond pas, une autre qui a sa clef prend le relais, et PhilCut le dit. Le cout est montre avant l'envoi.
- L'IA sait maintenant poser un titre d'apres un modele, transformer un plan, regler la fusion et le fond transparent, poser un plan Reglage, regler la table de mixage, aplatir un plan et lancer vos enchainements.
- Montage › Montage automatique › « Mes enchainements… » : une suite d'actions sous un nom, relancee d'un clic. Trois facons de la creer : composer en clair (une phrase par etape), demander a l'IA, ou « Enregistrer mes gestes » (titres d'apres modele, effets et transitions poses, table de mixage, « Dites-le en clair »). Ce qui change a chaque fois (le texte d'un titre…) est demande au depart ; les etapes s'affichent et se decochent avant de lancer ; une seule annulation defait tout.
- Vos enchainements suivent vos postes (dossier de synchronisation) ; ceux du catalogue en ligne (✦) s'ajoutent : « Rush pret pour YouTube », « Look cinema », « Musique calme sous la voix ». Un enchainement peut etre propose a la fin d'un import de rushes.

### 1.4.63 (dossiers des medias, table de mixage, aplatir un plan)
- Le volet des medias se range tout seul en dossiers : Creations IA, Effets et reglages, Images, Sons et musiques, Tampons, Videos, Voix. Un clic sur un dossier le replie ou le deplie.
- Table de mixage (bouton « Mixage » sous l'apercu, ou F6) : une tranche par piste avec son vu-metre pendant la lecture, son volume, gauche / droite, muet, solo et ses effets (egaliseur, compresseur, bruit) ; une tranche generale : volume, limiteur, norme YouTube (-14 LUFS). « Detacher en fenetre » pour un deuxieme ecran ; fermer la fenetre la remet sous l'apercu.
- Clic droit sur un plan video › « Aplatir ce plan » : secours quand la lecture ne montre pas les memes images que l'export ; le plan, avec ses effets, est refait en un fichier image pour image, puis remplace l'original (Ctrl+Z revient).

### 1.4.62 (transformer tout plan, fond vert, fusion, plan Reglage, fondu automatique)
- Tout plan video (piste 1 comprise) se transforme : taille, position, rotation, recadrage des quatre bords, miroir. Inspecteur › « Transformer » ; ou dans l'apercu a l'arret, le plan choisi a son cadre : glisser pour deplacer, un coin pour la taille, le rond du haut pour tourner (Maj : pas de 15°).
- Pistes du dessus : « Fond rendu transparent » (une couleur, fond vert ou bleu, avec sa tolerance ; ou garder la personne par le detourage IA de ce poste), puis le sujet se deplace, se recadre et se tourne au-dessus d'une autre video.
- Fusion avec le dessous : normal, produit (assombrit), ecran (eclaircit : feu, fumee, reflets), incrustation, eclaircir, assombrir, difference.
- Plan « Reglage » : clic droit sur une piste video › « Poser un plan Reglage ici » ; ses effets s'appliquent a tout ce qui est dessous pendant sa duree.
- Fondu automatique : un plan pose sur la fin du precedent (0,1 a 3 s) fait un fondu enchaine, comme dans Vegas.
- Transition avant ou centree sur la coupe : l'apercu la montre aussi avant la coupe.

### 1.4.61 (modeles de titres, publies avec la 1.4.62)
- « Texte » ouvre d'abord les modeles prets : bandeau d'information, chapitre, citation, compte a rebours, generique de fin, grand titre, lieu et date, machine a ecrire, nom et fonction, pseudo des reseaux, titre cinema. Les vignettes bougent ; le modele choisi se voit en grand avec votre texte, sur l'image du film a la tete de lecture.
- Place du texte : toute la largeur, la moitie ou le quart ; a gauche, au centre ou a droite. Texte trop long : passer a la ligne, ou reduire la taille (au choix).
- Le style du modele (police, couleurs, bandeau, animation) reste quand on change le texte. Double-clic sur un titre pose : la meme fenetre, pour le modifier.
- « Texte classique… » ouvre l'ancienne fenetre (texte libre, etiquette qui suit une personne, style moderne anime).

### 1.4.60 (l'Atelier son, premier lot ; la 1.4.59 n'a pas ete publiee)
- Clic droit sur un son › « Modifier le son (Atelier son)… » ; sur un plan video › « Detacher le son et le modifier » (le son va sur une piste de sons, la video devient muette).
- La forme d'onde : on glisse pour choisir un passage, la molette zoome. Sur le passage : couper, rendre muet, fondu d'entree ou de sortie, volume du passage ; courbe de volume a points.
- Sur tout le son : fondus du debut et de la fin, reduire le bruit, egaliseur 5 bandes, compresseur, gauche / droite, vitesse, hauteur, normaliser (crete a -1 dB).
- « Ecouter l'original » et « Ecouter le resultat » (avec vu-metre) avant de garder. Le fichier d'origine n'est jamais modifie : chaque retouche se retire dans la liste, et un son garde se rouvre avec ses retouches.
- Brique commune avec PhilMusic : la liste des retouches est gardee a cote du son (« … .retouches.json »), lisible par les deux logiciels.

### 1.4.58 (raccords, transitions et pistes, d'apres Vegas Pro et DaVinci Resolve)
- Nouvelle transition « Page qui se tourne » : le plan precedent se souleve depuis le coin, se replie et decouvre le suivant, avec son bruitage de page.
- Clic droit sur la coupe entre deux plans colles : « Transition ici », « Placement » (avant la coupe, centree ou apres), « Goodie sur le raccord » (avant, centre ou apres), « Tampon entre les deux », bruitage whoosh.
- Chaque transition peut se placer avant la coupe, centree sur elle ou apres (clic droit sur la transition › Placement). La duree du film ne change pas ; s'il manque des images avant le debut du plan, la premiere image est tenue.
- Les transitions arrivent avec le bruitage qui va avec (page, whoosh, choc, glitch, coup de vent…) ; « Avec son bruitage » se decoche au clic droit ; Preferences › Son : le bruitage d'office et le placement des nouvelles transitions. Le bruitage suit la transition (changee, deplacee, supprimee).
- Jusqu'a 8 pistes video ; un bouton « + » sur la piste video du haut en ajoute une au-dessus.

### 1.4.57 (les corrections du tarmac, 06/12)
- Le conseiller du pas a pas : a chaque etape, le bouton conseille est mis en avant, avec sa raison en une ligne (garder, cadrage du depart quand quelqu'un entre, prolonger quand la scene continue, fabriquer). Quand PhilCut ne peut pas savoir seul, une seule question : « La scene continue » ou « Il faut montrer autre chose ».
- En gardant un plan : les images de fin ou ca bouge encore sont signalees (« ca bouge encore »), l'image conseillee est une image calme ; si toute la fin bouge, PhilCut dit de couper plus tot ou de commencer le plan suivant par la fin du geste. La fenetre montre le vrai texte du plan suivant.
- Avec Grok, plus de blocage « plus de deux visages de face » quand vous les avez demandes.
- « Corriger… » une personne : la description entiere, modifiable ; « Reprendre de la bibliotheque », « Changer le texte seulement (gratuit) » ou « Refaire la fiche avec ce texte » (la description n'est plus ajoutee au bout, d'ou le texte en double).
- La creation suit la bibliotheque : a la reprise, PhilCut propose de reprendre ce qui a change (description, fiche, gros plans) ; sur la carte, « Reprendre de la bibliotheque ».
- La fenetre « Reprendre une creation en cours » est centree sur la fenetre de PhilCut (coordonnees d'ecran).
- Bibliotheque : les boutons du volet sur deux colonnes de largeur egale, plus rognes.

### 1.4.56 (Philippe, 06/12 22h17, tarmac plan 3)
- Pas a pas : « Une autre prise… » ne relance plus la video aussitot. Le plan revient « a fabriquer » : « Cadrage du depart… », « Instant cle », « Images jointes… » et « Consigne… » sont accessibles, puis « Fabriquer le plan » (prix demande). L'ancienne prise reste dans « Prise ».

### 1.4.55 (Philippe, 06/12 12h54)
- Consigne Grok : la description de chaque personne revient dans le texte, a cote de ses images (les deux disent la meme chose ; la verification des fiches y veille avant de payer).
- Plans jusqu'a 12 s sans question ; au-dela, une ligne dans la barre du bas.
- Quand des personnes entrent dans le plan a fabriquer, PhilCut propose de les placer d'abord sur l'image de depart (cadrage deja ecrit, environ 0,04 $) : on regarde l'image, puis « Fabriquer » ; « Non » fabrique tout de suite. Une seule proposition par plan.

### 1.4.54 (Philippe, 06/12 : « nos decouvertes sur Grok doivent etre integrees a notre fabrication IA »)
- Assistant pas a pas avec Grok : la consigne tient en quelques phrases. La scene est celle de la premiere image ; une personne qui a ses images jointes n'est plus decrite par le texte (son visage et sa tenue viennent des images ; le texte qui les contredisait les abimait) ; seule une personne sans image garde sa description ; tout est dit par l'affirmative. Les images d'une meme personne sont dites ensemble (« <IMAGE_1> and <IMAGE_2> show Character C »).
- Les personnes qui entrent dans le plan passent d'abord dans les images jointes, avec toutes leurs images ; celles deja sur l'image de depart n'envoient que leur gros plan (sauf si vous avez choisi vous-meme les images).
- Page « 5. La video », nouveau bouton « Instant cle (Grok)… » : un moment precis du plan (la rencontre, la poignee de main), compose d'apres l'image de depart et les fiches (environ 0,04 $), que vous regardez et que Grok traverse exactement a l'instant choisi ; 4 au plus par plan.
- Avec Grok, un plan de plus de 8 s ou l'on voit des personnes est signale une fois (les visages tiennent mieux sur 6 a 8 s) ; vous decidez.
- Les autres moteurs (Kling, Seedance, Omni…) gardent leur consigne detaillee, inchangee.

### 1.4.53 (Philippe, 06/12 : « une interface rapide pour tester et envoyer a Grok, de la on ameliore PhilCut »)
- Fabrique IA › Video › « Labo Grok : essayer une video a la main… » : image de depart (epinglee, <IMAGE_0>), jusqu'a 4 instants cles (une image a un moment precis : la rencontre), derniere image, references nommees par role (personne, tenue, lieu, objet, style), numerotees par PhilCut dans la consigne ; consigne courte ecrite en francais et traduite, modifiable ; prix annonce, case d'accord ; « Composer une image cle… » (Gemini ou Grok Imagine Image, environ 0,04 $) ; essais gardes et repris pour comparer ; « Mettre dans le projet ». Avec son guide.

### 1.4.52 (choix de Philippe, 05/12 23h10)
- Images de depart plus fideles : avec un modele d'image Gemini recent, 8 images de reference partent au lieu de 4 (l'image d'avant, la fiche et le gros plan de chaque personne qui entre, le gros plan des autres, le lieu).
- Nouveau choix « Images de depart composees par » (etape « 3. Les plans » et Preferences) : Gemini, ou Grok Imagine Image (API officielle de xAI, meme famille que la video Grok, 5 images de reference, environ 0,04 $ l'image, consigne dite par l'affirmative). Pour comparer : changer le choix et refaire « Cadrage du depart… ».
- Avant de payer une video, PhilCut propose (une fois par creation, environ 0,01 $ par personne) de faire verifier par l'IA que la description de chaque personne dit la meme chose que sa fiche ; en cas de contradiction (l'hotesse brune decrite blonde), il montre ce que dit le texte et ce que montre l'image, et propose la description corrigee.
- Gemini Omni passe en 1.2 Flash (la 1.1 est redirigee par Google depuis le 3/12) : 30 % moins cher, 0,023 $/s en 360p, 0,07 $/s en 720p, 0,104 $/s en 1080p. Les reglages et creations d'avant sont repris.

### 1.4.51 (ce que Philippe a note pendant le tarmac des 04 et 05/12)
- Edition › Preferences › « Moteur video de l'assistant » : le moteur choisi d'office pour une nouvelle creation. Par defaut, le dernier utilise. Le moteur conseille est Grok Imagine 1.5 Reference quand sa clef est la (il recoit jusqu'a 13 images ; Kling O3, 3 personnes avec une image de depart).
- Avant de payer, PhilCut previent quand le moteur ne peut pas recevoir toutes les personnes du plan (Kling O3 avait remplace l'hotesse par une des amies), et propose d'en changer.
- Tableau des plans : « Ajouter un plan » le place sous le plan choisi ; ▲ et ▼ montent et descendent le plan choisi.
- En gardant un plan : si le plan suivant fait entrer des personnes absentes de l'image, PhilCut le dit et propose le cadrage, deja ecrit, qui les place des la premiere image d'apres leur fiche et leur gros plan.
- « Images jointes… » : quand plus d'images sont cochees que le moteur n'en recoit, PhilCut dit lesquelles ne partiront pas (chacun garde d'abord son gros plan) au lieu de refuser.
- Les etapes d'une creation reprise sont toutes cliquables en haut de la fenetre ; en pas a pas, la page « 5. La video » s'ouvre sans lancer la fabrication, pour regler images jointes, consigne et continuite avant de payer.
- « Reprendre une creation en cours » : une liste a la mesure de la fenetre, centree, chaque creation sur plusieurs lignes.
- Bibliotheque : « Decrire d'apres la fiche… » ecrit la description d'apres la fiche du personnage, pour que le texte et l'image disent la meme chose (l'hotesse brune decrite blonde).
- « Reduire » est la des l'ouverture de l'assistant.

### 1.4.50
- Consignes en vrai anglais (Philippe, 05/12, le tarmac : « regarde le franglais que ca donne ») : passe la limite du service gratuit de traduction, le dictionnaire traduisait mot a mot (« grande aire of beton gris sous a sky couvert ») et c'est cela que recevait le moteur video. Avec une clef Claude ou Gemini, l'IA traduit la phrase entiere (quelques dixiemes de centime), une seule fois : la traduction est gardee sur ce poste.
- « De face » : les noms que vous ecrivez dans le tableau des plans sont tous gardes. Avant, seuls les deux premiers l'etaient, et la consigne demandait aux autres de tourner le dos (le pilote arrivait de dos). La regle des deux visages reste pour ce que propose l'IA.

### 1.4.49
- Pas a pas (Philippe, 05/12, le tarmac) : quand le cadrage du plan suivant fait entrer des personnes absentes de l'image d'avant (le pilote et l'hotesse arrivent pres des deux amies), Gemini recoit d'abord leur fiche et leur gros plan. Avant, les fiches des personnes deja presentes prenaient les quatre places : les nouveaux etaient inventes d'apres le texte (pilote meconnaissable, hotesse blonde).

### 1.4.48
- La 1.4.47 n'a pas ete publiee (un test en echec) : une creation neuve garde le moteur conseille ; seul un moteur choisi ou deja utilise par la creation s'affiche a sa reprise.

### 1.4.47
- Assistant (Philippe, 04/12, tarmac) : le moteur choisi dans la liste « Moteur video » devient aussitot celui de la creation. Avant, une creation reprise gardait le moteur de la veille (Kling) meme quand on choisissait Grok dans la liste. A la reprise, la liste montre le moteur de la creation, et la barre du bas dit quel moteur fabrique le plan.
- Une coupure reseau pendant l'attente d'une video (fal.ai, Kling, Seedance…) ne plante plus : PhilCut redemande l'etat et recupere la video deja payee, comme pour Grok depuis la 1.4.44.

### 1.4.46
- Experimental (Philippe, 04/12 : « laisser faire Grok pour les levres, le mettre en muet, et nous on met notre voix ») : « Elle dit… » › « Grok fait les levres, votre voix par-dessus ». Grok fabrique le plan en disant la phrase ; puis « Faire parler » reperer quand il parle, dit la meme phrase avec la voix choisie, l'etire ou la resserre (de x0,75 a x1,35) pour qu'elle tienne au meme endroit, et la pose dans le film a la place du son de Grok, coupe. Gratuit, sur ce poste. Les syllabes peuvent ne pas tomber exactement : c'est un essai, a juger a l'oreille.
- « Prolonger (Grok)… » reste un choix : « Fabriquer le plan » (depart de la derniere image, avec les images jointes) est toujours la, avec Grok aussi.

### 1.4.45
- Ce que la console xAI fait de mieux, dans PhilCut (Philippe, 03/12 23h58 : « il faut generer, et on essaiera le tarmac avec nos dernieres inventions »).
- Retoucher un plan (Grok) : avec un moteur Grok, « Proposer une correction » devient « Retoucher le plan (Grok)… ». Vous ecrivez ce qui doit se voir, par l'affirmative (« le fauteuil de bureau est en cuir brun ») ; Grok retouche la video et garde le reste (visages, gestes, rythme, cadrage, decor). Au-dela de 8,5 s, le plan est retouche en morceaux recolles. L'original reste dans « Prise » : avant / apres. Environ 0,05 $ la seconde. Avec les autres moteurs, « Proposer une correction » reste comme avant.
- Prolonger (Grok), en pas a pas : au lieu de repartir de la derniere image, Grok continue la video du plan d'avant ; le geste se poursuit sans saut au raccord. Ce modele ne recoit pas d'images jointes : a essayer quand les visages sont deja bien tenus.
- « Elle dit… » › « Grok fait la voix et les levres » : la phrase part avec le plan et Grok fabrique la voix et les levres en meme temps (sa voix a lui). « Elle dit… » avec une voix de votre bibliotheque reste, pour tous les moteurs.
- La consigne envoyee a Grok est rangee en rubriques, une par ligne (Scene, personnages, Action, Camera, Continuity, Style, Script), comme dans les exemples de xAI.

### 1.4.44
- Correction Grok (Philippe, 03/12 22h58, plan 1 du tarmac : « TypeError … takes 1 positional argument but 2 were given ») : pendant une coupure du reseau, l'attente de la video Grok plantait au lieu de redemander, et la video deja payee etait perdue. Desormais l'attente redemande (coupure, surcharge de xAI) ; et la demande envoyee est notee : relancer le meme plan reprend l'attente de cette demande au lieu d'en payer une seconde.

### 1.4.43
- Gros plan d'une personne qui n'est pas dans la bibliotheque (Philippe, 03/12 : « les deux femmes sont juste deux amies qui acceptent mon IA pour un test, elles n'iront pas dans la bibliotheque ; on aura les visages entoures sur les images ») : « Images jointes… » › « Encadrer un gros plan… ». Vous choisissez la personne et l'image (l'image de depart du plan, la photo d'origine), vous tracez son visage : le gros plan est garde pour toute la creation, coche et envoye en premier au moteur, sans passer par la bibliotheque. Gratuit.

### 1.4.42
- Les defauts releves servent enfin (Philippe, 02/12 23h56 : « le systeme a mis plein de trucs qui n'allaient pas et ce n'est pas faux, on n'en a pas tenu compte ») : « Continuite… » › « Ajouter les defauts releves… ». Vous cochez ceux qui viennent d'une chose qui a change (couleur, matiere, etat d'un objet, tenue, decor) ; l'IA ecrit pour chacun l'etat juste, par l'affirmative (« fauteuil de bureau : cuir brun, dossier haut »), et la ligne s'ajoute a la feuille de continuite, que vous relisez. Les gestes rates (une main mal posee) n'y vont pas : ils se corrigent par une autre prise.
- Grok sans negations (« la negation ne marche pas : je disais ne change pas le paysage, il le changeait ») : les phrases toutes faites de PhilCut lui sont dites par l'affirmative (plus de « no text, no watermark », « nobody else appears », « none of this changes »). Les autres moteurs recoivent la consigne comme avant.
- Apercu (« la lecture du premier plan ne lit pas les premieres images ; le son a une latence a la premiere lecture, si je relance c'est OK ») : a chaque depart de la lecture, pas seulement au changement de plan, l'horloge attend que l'image defile et que la voix et la musique soient chargees, puis tout part ensemble (3 s au plus).

### 1.4.41
- Sequence IA (Philippe, 02/12 23h20) : « une fois de plus le lieu a disparu ». Un plan sans lieu ecrit recevait deja, pour la video, le seul lieu de la creation ; la case « Lieu » restait pourtant vide et faisait croire le contraire. Elle montre maintenant ce lieu.
- Sequence IA : « les boutons du bas ne rentrant pas dans la fenetre, elle bouge ». Le haut de la fenetre defile si besoin, et les boutons du bas, sur deux rangees, restent toujours visibles ; la fenetre tient en 1024 x 768 meme avec un texte plus grand.
- Sequence IA : l'explication de Grok Imagine parle de la clef xAI (elle parlait de fal.ai).

### 1.4.40
- Correction (Philippe, 02/12 22h12 : « si je lis la séquence en mp4 tout va bien ; dans PhilCut il semble manquer le debut ») : le fichier du plan 1 et sa copie legere sont identiques image par image ; c'est l'apercu qui partait sans attendre que la video du plan demarre. Pendant ce court chargement, l'horloge, la voix et la musique avancaient : le plan arrivait en retard, son debut semblait mange et sa fin etait coupee. Desormais l'horloge et les sons attendent que l'image defile (3 s au plus), puis repartent ensemble. L'export n'etait pas concerne.

### 1.4.39
- Correction (Philippe, 02/12 21h58 : « Préparation » arrêtée par « Le fichier spécifié est introuvable … .mp4.part.mp4 ») : quand le même rush était préparé deux fois en même temps (deux onglets, ou un projet rouvert pendant sa préparation), les deux copies légères s'écrivaient dans le même fichier temporaire. Désormais une seule copie est fabriquée, chacune avec son propre fichier temporaire, et la seconde reprend celle déjà faite. Un rush qui échoue n'arrête plus la préparation des autres (l'erreur est notée dans le journal).

### 1.4.38
- Grok Imagine 1.5 en direct chez xAI (Philippe, 02/12 : « et si on passe en direct API Grok »), même prix que par fal mais avec plus de possibilites : « Grok Imagine 1.5 Reference » recoit jusqu'a 14 images (gros plans du visage, fiche, objets, lieu), l'image de depart imposee (la derniere image du plan precedent) et, si elle existe, l'image de fin ; 1 a 15 s, 720p, 0,14 $ la seconde plus 0,01 $ par image envoyee. « Grok Imagine 1.5 » (texte ou image de depart) et « Grok Imagine 1.5 Lite » (0,03 $ la seconde, pour les brouillons) aussi.
- Clef xAI dans Preferences › IA et dans « Connecter une IA » (lien vers console.x.ai, etapes, test gratuit) ; elle va dans le trousseau du systeme. Credit : xAI ne le donne pas aux logiciels, « Recharger » ouvre la console.
- Pas encore essaye avec une vraie clef : le premier plan dira si tout est bon.

### 1.4.37
- Construction pas a pas : « Elle dit… » fait parler une personne dans un plan (Philippe, 01/12 : « la personne IA fait semblant de narrer le texte » ; 02/12 : « reprendre les voix de la bibliotheque »). Vous ecrivez sa phrase, choisissez une voix gardee dans votre bibliotheque (ou la voix de synthese du poste) et l'ecoutez. Le plan est fabrique face a nous, la bouche visible ; une fois garde, « Faire parler » pose la voix et cale les levres dessus, sur ce poste (gratuit) ou par fal.ai (prix affiche, avec le credit et « Recharger… »). La video gardee sans parole n'est pas perdue : « Retirer la parole » la remet. Les levres ne s'animent que sur un visage invente, le votre, ou celui d'une personne d'accord (case a cocher). Une phrase trop longue pour le plan est signalee avant tout calcul. Pose dans le film, le plan garde sa voix.
- Banc d'essai : 6 scenarios (consigne du plan qui parle, phrase trop longue, voix de la bibliotheque et levres, accord, autre prise, la fenetre).

### 1.4.36
- Gros plans (bibliotheque) : « Reunir plusieurs images » : vous cochez les photos d'une meme personne (fiche, photos, gros plans), celle du haut donne la coiffure, le maquillage et les bijoux a garder, et Gemini en tire un seul vrai gros plan net, de face (environ 0,04 $). « Trois angles » : le trois quarts et le profil dessines a partir du premier gros plan, meme coiffure et meme maquillage (environ 0,08 $). Les boutons des gros plans tiennent dans la fenetre.

### 1.4.35
- Reprend tout le contenu de la 1.4.34, qui n'a pas ete publiee : un nom en double dans le code cassait la relecture de continuite des plans (« scripte ») ; corrige.

### 1.4.34
Rien ne change sans qu'on le demande (Philippe, 02/12 : le visage derive, la chaise en cuir passe du marron au noir ; « en plus de la consigne, il faut des images precises »).
- Gros plans : dans « Ma bibliotheque de creations », chaque personnage, musicien, objet, tenue et lieu a ses gros plans (visage, detail, point particulier), plusieurs possibles : encadres gratuitement sur la fiche, une photo ou un rush, ou dessines par Gemini (environ 0,04 $). Sur une carte de l'assistant (photo, rush) : « Gros plan du visage… ». Les moteurs video les recoivent EN PREMIER : avant, l'image « de face » qu'ils recevaient etait la fiche entiere, ou le visage est minuscule. L'image de depart les recoit aussi.
- Feuille de continuite (« Continuite… », page « 5. La video ») : la liste de ce qui ne doit pas changer (meubles et leur couleur, ordinateur ferme, tenue piece par piece, bijoux, coiffure, lumiere). L'IA l'ecrit en regardant l'image validee (environ 0,01 $, ou gratuit avec l'IA de ce poste), vous la corrigez, et elle part avec la consigne de chaque plan et des images de depart.
- « Images jointes… » : ce que le moteur recoit en plus de l'image de depart. PhilCut propose (gros plan, fiche, photo ; objet et lieu seulement s'il le faut), vous cochez ; la limite du moteur est affichee et tenue (Kling O3 : 3 personnes ou objets avec l'image de depart, 4 images chacun ; Kling 4.0 Flash : 9 images).
- Le retour d'un personnage : quand quelqu'un revient dans un plan sans etre dans la derniere image du plan d'avant, PhilCut le signale et « Faire entrer… » l'ajoute a l'image de depart d'apres sa fiche et son gros plan (Gemini, environ 0,04 $), l'image d'avant restant telle quelle ; vous la validez avant la video.
- Voix : une voix gardee par la musique comme voix de narration (timbre, avec l'accord) dit aussi un texte : elle apparait dans la voix off et partout ou l'on choisit « ma voix ».
- Banc d'essai : 7 scenarios (gros plan avant la fiche, image de depart, feuille de continuite, limites des moteurs, choix de l'utilisateur, retour d'un personnage, la fenetre).

### 1.4.33
- Nouveaux moteurs video (fal.ai, votre clef) : « Kling 4.0 Flash » (texte ou image de depart) et « Kling 4.0 Flash Reference » (personnage d'apres sa fiche), plans de 3 a 20 s en 720p, environ 0,094 $ la seconde. Construits d'apres les pages de fal du 02/12/2026 ; pas encore essayes avec une vraie clef : le prix est annonce avant de payer, une demande refusee a l'entree n'est pas facturee.
- Timeline : un plan pose par une creation (assistant, sequence IA, motion, intro) recoit sa bande d'images, sa copie legere et sa forme d'onde en tache de fond, comme un fichier importe (Philippe, 02/12 : « pourquoi je ne vois pas les images sur la timeline »).
- Assistant video, construction pas a pas : bouton « Consigne… » pour lire, dans votre langue et en anglais, ce qui sera envoye au moteur avant de payer, et le corriger ; la correction est oubliee si le texte du plan change.
- « Regler moi-meme » : une consigne redigee par PhilCut est reecrite toute seule quand le texte, les personnes, le lieu ou la camera du plan changent ; une consigne retouchee a la main est gardee, avec un avertissement. En construction pas a pas, « Deux actions dans ce plan / Couper en deux plans » n'est plus propose.

### 1.4.32
- Apercu : la lecture ne scintille plus sur un plan dont le debut a ete coupe (Philippe, 02/12 : « quand je fais play, le systeme scintille », l'export etant bon). Le lecteur met un instant a sauter au debut voulu ; pendant ce temps l'apercu se croyait avant le plan et repassait au plan d'avant ou au vide, en boucle. Le compteur n'affiche plus de temps negatif (« -1:60.0 »).

### 1.4.31
- Construction pas a pas : plus d'image en double au raccord. Un plan qui part de la derniere image du precedent commencait par cette meme image : posee bout a bout, elle passait deux fois (un micro-arret a chaque raccord ; Philippe, 02/12 : « on a l'impression que ca saute »). Le plan est garde sans sa premiere image ; la video entiere reste dans les prises.
- Le bouton de la page des images annonce le bon plan (« fabriquer le plan N »), pas toujours le plan 1.
- Banc d'essai : pas d'image en double au raccord ; ajouter un plan apres le dernier plan garde.

### 1.4.30
- Le lieu de chaque plan ne se perd plus : il n'avait pas de colonne dans le tableau des plans et disparaissait a chaque passage par l'etape « 3. Les plans » (Philippe, 02/12 : « j'ai remis le lieu qui avait disparu »). Defaut ancien.
- Construction pas a pas : quand le debut d'une video saute (le moteur n'est pas parti de l'image de depart), PhilCut le signale et regle deja le debut juste apres le saut, sous l'apercu ; on peut le changer.
- Le debut regle sous l'apercu (« Garder de ») est maintenant dans le plan garde : avant, il n'etait repris nulle part quand la sequence etait posee dans le film.
- Les boutons d'etape (« Fabriquer le plan N », « Garder ce plan… ») restent toujours visibles au-dessus de la page, qui defile sans eux.
- Banc d'essai : le lieu des plans apres un passage par le tableau ; le debut qui saute, signale et coupe.

### 1.4.29
- Un lieu choisi par l'utilisateur (bibliotheque, photo, image) n'est plus jamais retire ni remplace par une reponse de l'IA (demande en clair, redecoupage, IA locale). Nomme autrement (« bureau » pour « Bureau Phimax »), il est relie ; oublie, il est remis ; une creation a un seul lieu choisi y reste. Defaut vu par Philippe le 01/12 : le Bureau Phimax avait disparu de « 2. Qui et quoi » et Gemini inventait une autre piece a chaque image.
- Sous l'image de depart, un avertissement orange quand aucune photo du lieu n'a ete envoyee.
- Image de depart : la personne est mise en place DANS le lieu (echelle par rapport aux meubles, pieds au sol, perspective, ombres), au lieu d'etre posee devant, face camera.
- Un lieu invente sans photo, laisse par l'IA a cote du lieu choisi (« bureau » et « Bureau Phimax »), ne lui passe plus devant : le lieu qui a une photo est pris, meme si le plan n'a pas de lieu ecrit.
- « Ce qui ne va pas » ne montre plus les remarques de l'IA sur un plan qui n'a pas (ou plus) de video : elles venaient d'anciennes videos.
- Fenetre « Sequence IA » (reglage a la main) : elle reste entiere dans l'ecran, boutons du bas compris.
- Banc d'essai : 5 scenarios « lieu choisi jamais perdu », et les remarques perimees.

### 1.4.28
- Image de depart : la fiche d'un personnage de la bibliotheque est enfin envoyee a Gemini. Elle etait ecartee a cause du nom de son fichier (« planche.png »), seules ses photos partaient, sans la tenue (defaut vu par Philippe le 01/12 : la jupe de la fiche devenue un pantalon). Ce defaut existait aussi avec l'ancienne methode.
- « Corriger le depart… » ne peut plus changer le lieu ni la tenue : la correction ne porte que sur les positions et les poses ; la photo du lieu est LA piece, a prolonger dans le meme style si le cadrage montre une partie qu'elle ne montre pas (une porte).
- Chaque image de reference est maintenant nommee a Gemini juste avant elle (« fiche de Character A : visage et TENUE », « LE lieu du plan : cette piece exactement ») ; avant, les images partaient sans un mot et Gemini devinait laquelle etait le lieu.
- Sous l'image de depart : « Envoye a Gemini pour cette image : … » (fiches et lieu). Le controle avant de payer signale une image faite sans la fiche d'une personne ou sans la photo du lieu.
- Banc d'essai : scenario « corriger le depart garde le lieu et la tenue » ; les fiches du banc portent desormais le nom qu'elles ont dans la bibliotheque (le banc ne voyait pas ce defaut).

### 1.4.27
- Construction pas a pas : l'image de depart du plan 1 montre l'instant d'AVANT l'action (defaut vu par Philippe le 01/12 : le plan disait « entre dans le bureau » et l'image la montrait deja assise, ordinateur ouvert). Sans etat de depart ecrit, la consigne dit que rien de l'action n'a commence, et que rien de ce que font les plans suivants n'est deja visible (objet encore ferme, personne pas encore arrivee).
- La page de l'image de depart dit ce qu'on cherche ; l'aide de « 3. Les plans » ne parle plus d'une image de depart par scene quand la construction pas a pas est cochee.
- Banc d'essai : scenario « le depart du plan 1 montre l'instant d'avant ».

### 1.4.26
- Assistant video : CONSTRUCTION PAS A PAS (idee de Philippe, 01/12). Une seule image est preparee avant la video : le depart du plan 1. On fabrique un plan, on le regarde, on le garde : PhilCut montre ses quatre dernieres images et dit ce qu'on cherche (visages nets, geste fini, lieu et tenues justes) ; l'image choisie termine le plan (la video est coupee exactement dessus) et devient la premiere image du plan suivant. Plus aucune image de depart ou de fin inventee a l'avance : ni faux lieu, ni objet disparu, ni personne en double.
- Chaque plan a son bouton « Fabriquer le plan N » avec son prix ; rien d'autre ne part. Les fiches des personnes et du lieu restent jointes a chaque plan (contre la derive d'image en image).
- Changement de cadrage : « Cadrage du depart… » recompose le depart du plan a partir de la derniere image du plan d'avant, meme decor et meme tenue (Gemini, environ 0,04 $) ; vide = l'image telle quelle.
- « Une autre prise… », « Modifier le texte du plan… » ; refaire un plan du milieu defait ceux d'apres (leurs videos restent dans leurs prises).
- Brouillon puis vraie qualite : « Tout refaire avec un autre moteur… » refait la sequence plan par plan avec le moteur choisi.
- La case « Construire pas a pas (conseille) » est a l'etape « 3. Les plans » et dans Preferences ; decochee, l'ancienne methode (tout d'un coup) reste disponible. Guide : « Construire une sequence IA pas a pas ».
- La page « 5. La video » de l'assistant defile si l'ecran est petit (elle depassait 768 de haut avec l'apercu).
- Banc d'essai : 7 nouveaux scenarios (une seule image avant la video, fin d'un plan = depart du suivant, refaire au milieu, changement de cadrage, brouillon puis qualite, retour a l'ancienne methode, la fenetre de bout en bout).

### 1.4.25
- Fiabilite (nouveautes gelees) : banc d'essai de l'assistant video (scenarios complets joues a chaque version, IA simulee) et controle avant de payer : juste avant « Fabriquer la video », PhilCut verifie format, lieu de chaque plan, cartes et tenues, visages, ordre et presences ; un defaut grave est dit en clair avec quoi faire (« Corriger d'abord » ou « Fabriquer quand meme »).
- Corrige grace au banc : la planche du lieu pouvait sauter des images de depart et des images clefs (limite de 4 images, les photos des personnes passaient avant) : c'est la cause du bureau change aux plans 2 et 3 ; le lieu d'un plan ecrit autrement (« la cuisine ») n'est plus perdu a la lecture ; un objet cite par un plan sans carte en recoit une ; « discutent avec des passagers » : seuls les passagers sont retires.

### 1.4.24
- Assistant de creation : le lieu choisi (sa planche) sert a tous les plans, meme quand un plan l'ecrit autrement (« bureau » pour « Bureau Phimax ») ou ne le nomme pas ; avant, ces plans etaient dessines dans un decor invente.

### 1.4.23
- Assistant de creation : « Tenue dans cette scene » aussi pour un personnage pris dans la bibliotheque. Une autre tenue que celle de sa fiche : la fiche est refaite pour cette creation seulement (environ 0,04 $) ; avec sa tenue habituelle, sa fiche est reprise telle quelle, sans rien payer.

### 1.4.22
- Relecture des plans : « entre dans le bureau » n'est plus pris pour une sortie ; seul monter dans un vehicule (avion, voiture, taxi...) ou a bord fait passer un plan avant.
- Assistant (IA locale surtout) : un objet nomme dans « Qui » d'un plan sans avoir de carte (l'ordinateur portable) en recoit une, decrite, pour rester le meme d'un plan a l'autre.

### 1.4.21
- Pendant un calcul, « Repartir de zero », « ‹ Precedent » et le retour a une etape ne sont plus muets : PhilCut propose d'arreter le calcul (ce qui est deja fait reste garde), puis fait ce qui est demande.

### 1.4.20
- Assistant de creation : fidele a l'idee. Autant de plans que de moments decrits, sans geste, vetement ni objet invente ; un plan de coupe n'est ajoute que si vous le demandez ou si la scene compte au moins quatre moments. La relecture automatique propose de retirer un plan de coupe que l'idee ne demandait pas (« Corriger »).

### 1.4.19
- Fenetres : une fenetre qui s'ouvrait avec sa barre de titre au-dessus de l'ecran (assistant de creation) ou qui depassait sur un cote est ramenee dans l'ecran.

### 1.4.18
- Synchronisation : un gros fichier (au-dela de 5 Mo) part au Drive par morceaux de 2 Mo, avec un delai adapte a sa taille ; un envoi qui echoue attend 1, 2, 4... minutes (au plus une heure) sans bloquer les autres fichiers ; sans changement sur ce poste, le Drive n'est plus interroge chaque minute.
- Ma bibliotheque de creations : les boutons d'une fiche vont a la ligne (trois par ligne) au lieu d'etre rognes ; « ▶ Ecouter » fait entendre le morceau, la voix isolee ou l'extrait deja fait ; pour une voix, la case dit « Accord de la personne dont c'est la voix (ou c'est ma voix) ».
- Mes voix : une voix de narration se pre-ecoute en phrase dite (sa propre voix gardee sur ce poste, sinon voix de synthese, ou Gemini par le cloud), plus en chanson.

### 1.4.17
- Timeline : « Coller ici » aussi au clic droit dans le vide (et « Copier » quand des plans sont selectionnes) ; dans le menu d'un plan, « Coller ici » est toujours visible, grise tant que rien n'est copie.

### 1.4.16
- Paroles ecrites par l'IA : une reponse coupee (fin au milieu d'un mot, ou limite de longueur atteinte, IA locale ou cloud) est completee automatiquement, jusqu'a deux fois ; plus de place est laissee a la reponse cloud.

### 1.4.15
- Timeline : Ctrl+C, Ctrl+X et Ctrl+V sur les plans selectionnes (aussi au clic droit et dans le menu Edition). Les plans colles gardent effets, transition et son ; ils se collent aussi dans un autre projet ouvert, avec leur media. Collage a la ligne rouge ; si un plan y est deja, juste apres lui.
- Plusieurs plans selectionnes (Ctrl + clic) se deplacent ensemble, du meme ecart, meme sur des pistes differentes.

### 1.4.14
- Ma bibliotheque de creations : un modele de musique se cree et se modifie directement depuis la bibliotheque (« Nouveau… › Modele de musique », puis « Preparer dans la Fabrique musique… ») ; « ☆ Garder cette fiche comme modele » met a jour ce modele, sans creer la musique.

### 1.4.13
- Ma bibliotheque de creations : « Chercher en ligne… » aussi pour une musique (le morceau telecharge est garde dans la fiche, avec ses droits), et « Image d'un extrait en ligne… » pour un lieu ou une image (trois images d'un extrait libre ou YouTube, une seule pour une image).

### 1.4.12
- Assistant de creation : « Style visuel : » prend un style visuel de la bibliotheque (lumiere, couleurs, grain, cadrages) et le donne a toutes les images et videos de la creation. Jusqu'ici, un style visuel garde dans la bibliotheque ne servait nulle part.

### 1.4.11
- Voix : « Garder son timbre » sert vraiment de reference. Avant, le timbre garde depuis la bibliotheque n'etait pas transmis et la pre-ecoute partait d'une description vague (une voix d'homme pouvait sortir en voix de femme). La voix est aussi decrite (homme ou femme, registre), y compris pour un timbre garde avec une version precedente. Par le cloud, seule la description est envoyee : PhilCut le dit avant.

### 1.4.10
- Mes voix : un clic sur une voix gardee d'apres un morceau fait entendre tout de suite la voix d'origine (le passage isole), sans rien fabriquer. « Pre-ecouter » fait ensuite chanter cette voix avec ses reglages ; l'extrait est garde et n'est plus refait. Le passage d'une voix seulement decrite sert a l'ecoute, jamais de timbre.

### 1.4.9
- Ma bibliotheque de creations : « Chercher en ligne… » pour un style musical, une voix et un style visuel, comme pour creer une musique (archives libres, YouTube Music, YouTube ; extraits video libres et YouTube pour un style visuel, avec les regles rappelees). Le fichier telecharge est ecoute ou regarde puis decrit « a la maniere de », jamais copie ; un timbre n'est garde qu'avec l'accord de la personne.
- Style visuel : « D'apres une image ou une video… » decrit la lumiere, les couleurs, le grain et les cadrages (trois images envoyees a l'IA, environ 0,01 $, apres accord) ; jamais un visage ni un nom.

### 1.4.8
- Forme des images : la question « preparer les images comme les rushes ? » est aussi posee quand la creation part d'un seul rush (la 1.4.6 ne regardait que deux rushes relies). L'image reelle du rush n'est jamais retiree.

### 1.4.7
- « Reprendre une creation en cours » : chaque ligne donne la date de derniere modification et la date de creation, et la creation modifiee en dernier est en tete (une creation commencee il y a une semaine et reprise ce soir n'est plus perdue en bas de la liste).

### 1.4.6
- Assistant de creation : la forme des images suit les rushes. Si les rushes sont en paysage et le projet regle en portrait (ou l'inverse), « Preparer les images » le dit et propose de preparer les images comme les rushes ; les images deja faites dans l'autre forme sont refaites (les anciennes restent dans le dossier).
- Images clefs et images de depart : chaque personne n'apparait qu'une seule fois ; celle qui a bouge (entree dans l'avion) n'est dessinee qu'a sa nouvelle place, jamais aussi a l'ancienne.
- Relecture automatique des plans : une personne presente au plan d'avant et au plan d'apres ne disparait plus entre les deux ; un plan ou des personnes sont de nouveau dehors juste apres etre entrees (avion, voiture) est signale et « Corriger » le place avant. Les memes regles sont donnees a l'IA qui decoupe et qui modifie les plans.

### 1.4.5
- Images de depart et images clefs : le format du projet est tenu meme quand le modele Gemini ignore le reglage de format. Une toile vide au bon format est montree a Gemini ; une image rendue dans la mauvaise forme est reprise une fois au bon format (le decor est prolonge sur les cotes), et en dernier recours posee au centre sur un fond flou. Chaque cas est ecrit dans le journal (modele, taille).

### 1.4.4
- Assistant video : la page des plans se relit toute seule, sur ce poste et gratuitement. Elle signale une personne sans fiche ajoutee dans l'action (agents de piste, passagers, foule : le moteur les inventerait), un plan de coupe a deux actions ou trop court, plus de deux visages de face ; « Corriger » applique la correction proposee, qui reste modifiable.
- L'IA du decoupage recoit aussi ces regles : jamais de personne sans fiche, un plan de coupe = une seule action, de 4 a 5 s.

### 1.4.3
- Assistant video : une creation encore decoupee en scenes de 10 a 15 s (sans « De face » ni plan de coupe) propose bien d'etre redecoupee en plans de montage, meme si une correction recente l'avait marquee a tort comme deja redecoupee.

### 1.4.2
- Multicamera : jusqu'a 4 videos du meme moment (GoPro du cockpit, telephone, lunettes). Colonne des medias, Ctrl-clic sur 2 a 4 videos, clic droit › « Synchroniser en multicamera » (ou Montage › Montage automatique › Multicamera).
- « Caler les angles », sur ce poste et gratuit : par le son (au centieme de seconde), sinon par l'heure des fichiers, sinon a la main (chaque decalage reste modifiable). Vous choisissez l'angle principal et la source son : une seule court sous tous les angles, sur sa propre piste.
- La mosaique 2 × 2 suit la ligne rouge pendant la lecture : un clic sur un angle, ou les touches 1 a 4, coupe et montre cet angle ; le cadre rouge montre l'angle a l'ecran. Un angle qui s'arrete avant la fin du plan rend la suite a l'angle d'avant.
- « Proposer les angles » : un premier montage sur ce poste (plans de 3 a 10 s, l'angle qui bouge le plus), que vous corrigez.
- Chaque coupe est un plan normal : clic droit › « Changer d'angle » ou « Mosaique multicamera… » ; Edition › Annuler defait chaque coupe. « Dites-le en clair » sait aussi changer l'angle d'un plan.
- Nouveau guide : « Monter plusieurs cameras du meme moment ».

### 1.4.1
- Volume du film (norme EBU R128) : PhilCut mesure le film sur ce poste, gratuitement (volume integre en LUFS, crete vraie, plage). Dans la barre du bas, « ♪ … LUFS » donne pendant la lecture le volume sur 3 s a la ligne rouge et celui du film entier, en couleur selon la cible ; un clic : mesurer, choisir la cible.
- Cibles toutes pretes : YouTube, Instagram et TikTok, ecran LED (-14 LUFS), podcast (-16), television (-23), ou selon la destination de l'export. Par defaut dans Preferences › Export, et par film dans l'Inspecteur (sans selection) ou la barre du bas.
- L'export ramene le film a sa cible, puis mesure le fichier fait et affiche son volume. Preferences › Export : « Ramener le volume du film a la cible » decoche laisse le son tel quel ; PhilCut previent alors avant l'export si le film mesure est loin de la cible, avec « Corriger ».
- « Dites-le en clair » : « mesure le volume du film », « vise la television ».
- Nouveau guide : « Mettre le film au bon volume ».

### 1.4.0
- Piloter PhilCut par une IA, premier lot (choix de Philippe, 27/11) : un registre de commandes, ou chaque action est declaree une seule fois. « Dites-le en clair » connait maintenant le montage courant : poser un rush, supprimer, deplacer, raccourcir ou dupliquer un plan, changer l'ordre, retirer ou garder une partie du film, refermer les trous, regler le son d'un plan, ajouter, regler, renommer ou retirer une piste, placer la ligne rouge, retirer les marqueurs.
- Claude, Gemini ou l'IA de ce poste voient tout le montage (medias, pistes, plans numerotes, marqueurs, ligne rouge) pour repondre par des commandes precises. Rien n'est fait sans votre clic ; un seul Annuler defait tout ; une piste verrouillee n'est jamais modifiee.
- Sans IA, les demandes simples sont comprises : « supprime le plan 3 », « mets le plan 3 en premier », « duplique le plan 1 », « referme les trous », « rends muette la piste musique ».
- Nouveau guide : « Monter en le disant ».

### 1.3.13
- Ma voix dans la bibliotheque : « Continuer avec ma voix » a un bouton « ☆ Garder cette voix… » (10 a 15 s de votre voix, une fois) et une liste « Voix gardee » ; plus besoin de rechercher l'extrait. Plusieurs extraits du meme nom font des variantes (« Ma voix — calme », « Ma voix — enjouee »).
- Voix › « Voix off lue par une voix de synthese… » : vos voix gardees sont en tete de la liste, le texte est dit avec votre voix sur ce poste, gratuitement.
- Clip de groupe : « ☆ Garder ce groupe… » relie d'office la voix de meme nom de la bibliotheque (Archangel) ; s'il n'y en a pas, PhilCut propose d'en choisir une. Le bouton de voix du clip est retire.
- Bibliotheque : une croche ♪ marque les entrees qui ont deja un son genere (extrait de voix, morceau) ; « voix parlee gardee » dans la description.
- Nouveau guide : « Faire dire un texte avec ma voix, sans l'enregistrer ».

### 1.3.12
- Clip de groupe, construction du concert (choix de Philippe, 27/11) : des plans de 6 a 10 s (une vingtaine pour une chanson, au lieu d'une cinquantaine) ; environ un plan sur quatre montre le chanteur ou la chanteuse de face, en plan moyen, visage net, pour des levres bien synchronisees ; dans les autres plans personne ne chante face camera et les instruments restent en partie caches (contre-jour, fumee, silhouettes), le rythme vient des coupes.
- Les levres se calculent sur ce poste d'abord (gratuit, prises illimitees), sinon par fal.ai. « Refaire les levres de ce plan » et « Levres par le cloud… » refont seulement les levres, la video payee est gardee.
- Un refrain qui revient ne reprend plus un plan qui chante (ses levres suivaient une autre phrase).
- « Poser le clip sous la chanson » remet d'abord chaque plan au format du projet (meme taille, meme cadence, duree exacte, sans ralenti) : la lecture de la timeline est plus fluide.
- La case des musiciens accepte vos propres musiciens d'accord (moi, mon groupe) ; jamais une celebrite. « Voix du chant… » devient « Voix du groupe pour mes prochains morceaux… » : elle ne change rien au clip, elle sert a la Fabrique musique.

### 1.3.11
- Assistant video, methode de montage (choix de Philippe, 27/11) : des plans de 5 a 8 s, au plus deux visages de face par plan (les autres de dos ou de loin), et des plans de coupe sans visage (mains, pieds, porte, roue, reacteur) qui cachent les raccords, comme au cinema. La colonne « De face » du tableau des plans dit qui est de face ; « Plan de coupe » pour un plan sans visage ; tout se corrige a la main.
- Le depart, le lien avec le plan d'avant et l'image clef proposes par l'IA ne se perdent plus en passant par « 3. Les plans ».
- « Une autre prise… » remplace « Refaire ce plan… » : chaque essai d'un plan est garde, et « Prise » choisit celle qui sera posee dans le film.
- Une creation decoupee avec une ancienne methode propose d'etre redecoupee en plans de montage (« 1. Votre idee » puis « Suivant »).
- Clip de groupe : « Mes musiciens… » prend un ou plusieurs musiciens (ou un groupe) de la bibliotheque ; chacun remplace le musicien propose du meme instrument, plus besoin de retirer la liste. « Prendre un groupe » explique quoi faire quand aucun groupe n'est encore garde. La mention « musiciens inventes » et le bouton « Voix du chant » (la chanson est deja chantee) sont retires de cette fenetre ; la voix reste gardee avec le groupe.
- Clip de groupe : « Enregistrer le clip avec la chanson… » fait un fichier MP4 a part, les plans a leur place avec la musique.

### 1.3.10
- Motion design IA (look pro) : la colonne de gauche n'est plus jamais plus etroite que son contenu ; « Recharger… » et les cases ne sont plus coupes a droite (les cases du look pro sont une par ligne).

### 1.3.9
- Assistant video : les images de depart et les images clefs ont toujours le format du projet (paysage 16:9 ou portrait 9:16). Avant, Gemini suivait parfois le format des fiches et rendait une image en portrait dans un projet en paysage.
- Une creation marquee « scenes » mais encore decoupee geste par geste (plans de 3 a 4 s) propose aussi d'etre redecoupee quand on fait « Suivant » depuis « 1. Votre idee ».

### 1.3.8
- C'est l'IA qui propose le lien entre les scenes : « enchainer » quand la scene continue exactement le meme moment au meme endroit, avec une image clef a la fin de la scene d'avant quand le raccord doit etre exact (la meme image finit l'une et commence l'autre) ; sinon un raccord de cinema. Le « pourquoi » s'affiche ; vos choix a la main restent prioritaires.

### 1.3.7
- Assistant video en scenes : le lien avec la scene d'avant se choisit par scene (« Enchainer sur la fin de la scene d'avant »). Coche : la scene part de la vraie fin de la precedente ; avec une image clef sur la precedente, la meme image finit l'une et commence l'autre. Decoche : sa propre image de depart, composee avec les memes fiches et le decor de la scene d'avant (son image clef si elle en a une).

### 1.3.6
- Assistant video en scenes : une image clef que vous cochez a la main (« Image clef a la fin de ce plan ») reste gardee apres une correction ou un redecoupage.

### 1.3.5
- Assistant video, nouvelle methode : des scenes, pas des gestes. L'histoire est decoupee en quelques scenes de 8 a 15 s, chacune jouee d'une traite ; les actions simultanees restent ensemble (plus de phrase coupee en deux plans).
- Chaque scene part de sa propre image de depart, que vous validez ; plus d'image d'arrivee imposee ; une erreur ne se propage plus d'un plan au suivant.
- References propres : les personnes en fiches ; l'avion, la voiture et le lieu viennent de l'image de depart (leur planche n'est plus recopiee par le moteur).
- Brouillon avant de payer : toute la sequence en basse definition, relue par l'IA ; « Reprendre les corrections de l'IA », que vous modifiez, puis « Appliquer » ; le rendu cher ne part que quand le brouillon vous va.
- Un vehicule qui s'en va a sa scene, sans personnage.
- Une creation en cours faite avec l'ancienne methode : « 1. Votre idee » puis « Suivant » propose de la redecouper en scenes ; personnages, fiches et lieux gardes.

### 1.3.4
- Video par fal.ai : une coupure ou une lenteur du reseau pendant l'attente ne fait plus echouer le plan (la video deja payee n'est plus perdue) ; PhilCut redemande l'etat puis le resultat.

### 1.3.3
- Assistant video : quand un plan compte plus de deux personnes, toutes leurs fiches tiennent sur une seule image de reference (« Character A, B, C, D »). Avant, la quatrieme etait laissee de cote et l'IA copiait une personne de la photo du lieu (l'hotesse devenait un agent de piste). Les personnes des photos du lieu qui ne sont pas dans l'histoire ne sont plus dessinees.

### 1.3.2
- Les longs messages (ex. « Fiches manquantes ») s'affichent dans une boite assez large : le texte passe a la ligne, plus rien de coupe.

### 1.3.1
- Motion design IA « look pro » : nouvelle case « 3D, physique et effets pixel ». Quand la description le demande, l'IA construit une vraie scene 3D (Three.js : objets arrondis, lumiere, ombres, camera qui tourne), avec une physique reelle (Rapier : des cubes qui tombent, rebondissent, s'effondrent), de la lueur, du grain, du flou ; ou elle pose des effets pixel art (244 effets pixelfx : feu, explosions, magie, meteo, bestioles…). Gratuit, calcule sur ce poste (mise a jour du moteur d'animation).
- « Blocs eprouves » propose aussi 124 plans tout prets de Video ShotCraft (mouvements de camera, ouvertures, entrees d'interface, transitions) : l'IA reprend leur technique avec votre contenu.
- Relectures : l'IA regarde une planche de controle (toutes les etapes d'un coup d'oeil) au lieu d'images separees, moins cher.
- Calage sur la musique : l'IA recoit toute la grille des temps, pas seulement les temps forts.

### 1.3.0
- Personnage anime (pantin) : Fabrique IA › Animation › « Personnage anime (pantin) : il bouge, il parle… ». Le personnage est cree par l'IA, ou d'apres une photo (personne d'accord, case a cocher), dans le style choisi (environ 0,09 $). PhilCut le decoupe en pieces qui tournent autour des articulations ; le squelette se corrige a la souris.
- Onze mouvements tout faits (applaudir, courir, danser, marcher, montrer, saluer, sauter…), enchaines en douceur ; places notees pour traverser l'image ; expressions ; les yeux clignent.
- La bouche suit la voix (fichier, partie en jaune du film ou voix de synthese) grace a Rhubarb Lip Sync, nouveau moteur gratuit « bouches » (Aide › Mises a jour des IA).
- L'apercu est exactement la video finale, calculee sur ce poste ; fond en couleur, en image ou transparent ; la scene est gardee a chaque changement (Reprendre une creation en cours) et se rouvre depuis le media.

### 1.2.4 (1.2.3 n'est pas sortie pour Windows)
- Nouveau moteur de voix de synthese (Piper, piper1-gpl, licence GPL-3.0) : il lit les nouvelles voix de Hugging Face comme les anciennes. Aide › Mises a jour des IA : « Moteur voix » d'abord (en tete de liste), puis les voix.
- La pause entre les phrases est gardee : PhilCut lit le texte phrase par phrase et pose lui-meme le silence demande.

### 1.2.2
- « Mes voix… › Nouvelle voix › D'apres un morceau » : comme avant, la voix decrite peut servir pour ce morceau seulement ; la garder dans « Mes voix » est un choix.

### 1.2.1 (variantes du catalogue, mon groupe, reprendre une creation)
- Chaque voix « a la maniere de » du catalogue a ses propres variantes (crooner et swing pour un crooner, flow serre pour un rappeur, criee pour le metal…) ; une voix deja rauque n'a pas de variante « rauque ».
- Fabrique musique : « Mon groupe… » prend le style et la voix du chanteur ou de la chanteuse d'un groupe garde ; tout reste modifiable ; le clip de groupe reprend ensuite ses musiciens.
- Fabrique IA › « Reprendre une creation en cours… » : Fabrique musique, assistant musique et video, clip de groupe, motion design IA, gardes a chaque changement ; rien de deja paye n'est refait.

### 1.2.0 (mes voix, par familles)
- Fabrique musique, ligne Voix : un seul bouton « Mes voix… ». Vos voix gardees en arbre, chacune avec sa voix principale et ses variantes (chaude, aigue, rapide…), puis la branche « A la maniere de (catalogue) ». Recherche en haut.
- Un clic ecoute l'extrait garde (rien n'est refait ni paye) ; « Pre-ecouter » le fabrique une fois, sur ce poste ou par le cloud (prix demande). Il chante une ligne de vos paroles.
- Sept reglages visibles (hauteur, etendue, chaleur, brillance, souffle, vibrato, debit) : changes sans « Garder », ils ne valent que pour ce morceau ; « Garder comme variante… » les range sous la voix.
- Nouvelle voix : d'apres un morceau (maniere decrite) ou voix reelle (fichier, timeline, micro, en ligne), separee de la musique, avec la case d'accord.
- Ecrire « a la maniere d'Archangel, voix chaude » dans la phrase prend la voix et sa variante ; un mot sans variante (« douce ») : PhilCut demande.
- Aussi dans l'assistant musique (carte Voix), le clip de groupe (« Voix du chant… », gardee avec le groupe) et la bibliotheque (« Variantes et reglages… »).

### 1.1.23 (fiches des vraies personnes)
- Une vraie personne a toujours sa fiche (face, trois quarts, profil, en pied) faite d'apres sa photo : le visage reste le sien.
- La photo ne montre que le haut : l'IA complete la tenue (bas, chaussures) d'apres ce qu'on voit, la description et la scene.
- Gemini refuse un vrai visage : Seedream 4.5 (fal.ai, environ 0,04 $) fait la fiche a sa place.
- La video ne part pas tant qu'une personne n'a pas sa fiche : PhilCut propose de la faire.

### 1.1.22
- Kling O3 Reference : une personne qui n'a qu'une image (la decoupe de votre photo) est acceptee ; la meme image sert d'appui.

### 1.1.21 (plans video : refus de fal evites)
- Kling O3 Reference : avec une image de depart ou d'arrivee, 3 personnages ou objets au plus (limite du moteur) ; les personnes passent avant les objets.
- Tout refus connu de fal.ai (nombre d'elements, image d'arrivee, longueur des consignes, nom de l'image de depart) est corrige et la demande renvoyee seule ; une demande refusee n'est pas facturee.
- Kling 3.0 Pro avec une image de depart : parametre corrige (le plan aurait ete refuse) ; images ramenees aux regles de fal pour tous les modeles.

### 1.1.20 (centre d'activite et fiches de l'assistant)
- Centre d'activite : boutons compacts, toujours entiers et visibles (« Arreter » n'est plus coupe a droite) ; la fenetre s'elargit si besoin.
- Assistant de creation, page des images : une personne reelle sans fiche dessinee montre la decoupe de votre photo, qui sert de fiche, au lieu de « Pas de fiche ».

### 1.1.18 (plantage et synchronisation)
- Plantage « code 0xc0000374 » pendant la synchronisation corrige : le nettoyage de la memoire de Python se fait maintenant dans le fil de l'interface, plus jamais dans un fil de fond ou il pouvait detruire un objet de la fenetre.
- Synchronisation : un fichier identique des deux cotes (meme empreinte sur le Drive) n'est plus propose a chaque ouverture.

### 1.1.17
- Animation simple : la taille des images est lue aussi sans Qt (outils de verification du moteur d'animation).

### 1.1.16 (motion design : look pro et animation simple avec images)
- Fabrique IA › Animation : deux entrees. « Motion design IA (look pro) » et « Animation simple » (les types tout faits).
- Look pro, avec la methode des outils en ligne, chaque cout demande avant :
  - l'IA prepare d'abord : blocs de la bibliotheque HyperFrames (registre officiel de HeyGen, Apache 2.0, 236 composants eprouves), objets a dessiner, effets realistes a filmer, complexite ;
  - vrais dessins : Gemini dessine chaque objet sur fond vert, PhilCut le detoure ;
  - effets realistes en video IA (feu, fumee, explosion…) filmes sur fond noir et poses en mode ecran au bon instant ;
  - le modele qui ecrit suit la complexite : Claude Sonnet, ou Claude Opus pour une animation riche (ou Gemini Flash / Pro) ;
  - relectures : l'IA regarde une image par etape de son apercu et fait corriger ce qui ne se voit pas, jusqu'a 3 fois.
- Animation simple : une ou deux images (photo, logo, produit), a droite, a gauche, en haut, dans un coin ou en fond discret, dans les trois moteurs.
- Tous ces reglages sont aussi dans les Preferences.

### 1.1.15 (animation libre, suite)
- Un element cache qui doit apparaitre plus tard (flamme du canon, onde de choc) n'est plus visible des le debut.
- L'IA est prevenue des pieges vus sur l'essai des canons : objet en miroir qui sort du cadre, paires gauche et droite a placer symetriquement.

### 1.1.14 (animation libre)
- Animation libre : quand l'IA donnait les styles d'un element sous forme d'objet, ils etaient tous perdus (couleurs, positions, transparence) : mots sans couleur, canons mal places, flammes visibles en etoiles des le debut. PhilCut accepte maintenant les deux ecritures ; les animations deja construites sont corrigees en relancant l'apercu.

### 1.1.13 (fabrication du tarmac)
- Kling O3 Reference : l'erreur HTTP 422 « End Image Url is not supported with Multi Prompt » est corrigee. Un plan avec image clef est maintenant toujours fabrique seul : il part de la vraie derniere image du plan d'avant et arrive sur son image clef ; les plans entre deux images clefs restent faits d'un seul calcul.
- Assistant, page « Votre idee » : « Reprendre une creation en cours… » reprend une video preparee sur ce poste (fiches, images clefs, plans deja faits), sans rien refaire ni payer deux fois.

### 1.1.12 (aide par discussion, groupe entier)
- Aide › « Demander a l'aide (discussion avec l'IA)… » : posez votre question en clair. L'aide recoit le manuel de PhilCut tire des vrais menus (barre et clic droit), des guides et de fiches d'aide mises a jour en ligne, l'etat du montage et, sur clic, une capture de l'ecran.
- Chaque reponse donne les etapes, « Montrez-moi » (le menu s'ouvre, la ligne est surlignee), « Le faire pour moi » (l'outil s'ouvre) ou une phrase pour « Dites-le en clair ». Un chemin invente par l'IA n'est jamais montre.
- Au choix : Claude ou Gemini avec votre clef (quelques centimes la question, le manuel est garde en cache), ou l'IA de ce poste (gratuit). Aussi dans « Dites-le en clair » et dans les guides (« Pas trouve ? »), et dans les Preferences.
- Clip de groupe : « ☆ Garder ce groupe… » range le groupe entier dans la bibliotheque, « Prendre un groupe de ma bibliotheque… » remet les memes musiciens, memes visages, dans le clip suivant. Le groupe se modifie aussi dans la bibliotheque (genre Groupe).

### 1.1.11 (atelier de creation : plans, image clef, video)
- Fabrication : une image de reference trop allongee (rapport largeur/hauteur hors de 0,4 a 2,5) est encadree de gris avant l'envoi : fini l'erreur HTTP 422 de fal.
- Relecture du remplacement : l'erreur « string argument without an encoding » est corrigee (toutes les images envoyees a l'IA sont converties).
- Les plans suivent le texte jusqu'au dernier evenement (roulage, decollage…), jusqu'a 14 plans.
- Cocher « Image clef » ne fait plus planter PhilCut, et un message dit comment la creer (« Creer… », environ 0,04 $) ou la prendre a la ligne rouge (gratuit).
- Un personnage nomme dans le texte (ex. « Pilote Maxime ») est repris directement de la bibliotheque.

### 1.1.10 (bibliotheque)
- Les boutons des photos (« Ajouter des photos… », « Decrire d'apres les photos… », « Image d'un rush… ») sont sur leur propre rangee : ils ne sortent plus de la fenetre.
- La fiche faite par Gemini reste en grand en haut de l'entree, meme si une photo est choisie comme vignette ; une ligne dit si la fiche est faite.
- Quand Gemini ne dessine pas une fiche d'apres des photos, le message conseille « Decrire d'apres les photos » puis « Invente ».

### 1.1.9 (apercu de l'animation libre)
- L'apercu leger etait faux : rendu en demi-taille, il decalait tout ce que l'IA place en pixels (cadeau en bas a droite, textes qui se chevauchent). Il garde maintenant la vraie mise en page, seule l'image est reduite (HyperFrames et Remotion).
- « Nouvelle animation » et « Construire » effacent l'apercu precedent : plus jamais l'ancienne animation a l'ecran.
- Les etapes signalees absentes par la verification n'empechent plus de fabriquer et de poser.

### 1.1.8 (double-clic, bruitages, verification des etapes)
- Double-clic sur un plan : une animation rouvre sa fenetre avec tout ce qui l'a faite, une creation IA son atelier, tout autre plan (rush, son, bruitage) ses reglages dans l'Inspecteur. Les effets et transitions restent au clic droit.
- Bruitages : poses sans fondus, a plein volume ; si l'IA n'a pas ecrit de sons, PhilCut les deduit de son plan (apparition, feu d'artifice, confettis, machine a ecrire, ouragan, explosion…).
- Animation libre : le plan se lit en entier (zone qui defile) ; « Verifier les etapes sur l'apercu » : l'IA regarde une image par etape et dit ce qui ne se voit pas, puis « Faire corriger ces erreurs ».

### 1.1.7 (bibliotheque : photos)
- Un clic sur une photo en fait la vignette de l'entree.
- « Decrire d'apres les photos… » : l'IA ecrit la description de ce qu'on voit (allure, cheveux, age apparent, tenue), sans jamais dire qui c'est ; avec « Invente », on cree quelqu'un de nouveau dans le meme esprit.
- Quand Gemini ne rend pas d'image, PhilCut dit pourquoi (ressemblance avec une personne reelle, contenu bloque…) et ce que Gemini a repondu.
- Une coupure de connexion avant l'envoi est reessayee une fois toute seule.

### 1.1.6 (animation libre : bruitages et musique)
- « Bruitages places par l'IA » : l'IA ecrit aussi la liste des sons de son plan (pop, boum, machine a ecrire, souffle, cymbale…), choisis parmi les bruitages de PhilCut. L'apercu les fait entendre ; ils sont poses avec l'animation sur des pistes de son, chacun modifiable.
- « Calee sur la musique du film » : les temps forts de la musique du montage, a partir de la ligne rouge, sont donnes a l'IA ; les moments forts tombent dessus et l'animation est posee au meme endroit.
- Les deux reglages sont aussi dans les Preferences (Assistant et IA).

### 1.1.4 (mes modeles)
- Fabrique musique : « Garder cette fiche comme modele… » et « Reprendre un modele… » (style, paroles, voix, inspiration, duree), sans avoir a creer la musique. Les morceaux deja gardes avec leur fiche se reprennent aussi.
- Animation libre : « Garder comme modele… » et « Reprendre un modele… » (description, moteur et code : rien a repayer).
- Les modeles sont dans « Ma bibliotheque de creations », sur tous vos postes.
- 1.1.5 : voix de reference comme avant (la question « C'est ma voix » ou « Une personne d'accord » : votre reponse fait foi).

### 1.1.3 (fenetres de travail)
- Toutes les fenetres de travail (Fabrique musique, Sequence IA, Atelier IA, plan de liaison, faire parler, continuer avec ma voix, separer les sons, narration, clip de groupe, assistant…) ont « Reduire », toujours visible. Fermer une fenetre qui contient un travail la range : le meme menu ou « Afficher la fenetre » dans la barre du bas la rouvre telle quelle. « Repartir de zero » ouvre une fenetre neuve.

### 1.1.2 (animation libre pour Remotion, recherche YouTube Music)
- Animation libre : au choix, ecrite pour HyperFrames ou pour Remotion (fenetre et Preferences). Changer de moteur fait reecrire l'animation par l'IA, meme allure et meme minutage.
- L'IA ecrit d'abord le plan, une ligne par etape avec ses secondes ; il s'affiche, chaque etape de votre texte doit y figurer, et PhilCut refuse un plan qui depasse la duree.
- « Reduire » toujours present ; fermer range la fenetre sans rien perdre ; « Nouvelle animation » repart de zero.
- YouTube Music : un nombre ecrit en lettres cherche aussi en chiffres (« seventeen » trouve « 17 ») ; les titres qui contiennent ce que vous cherchez passent en tete ; artiste et duree completes pour toute la liste.

### 1.1.1 (synchronisation)
- Un fichier supprime sur ce poste (par exemple une image remplacee dans la bibliotheque) n'est plus propose a « recevoir » a chaque ouverture. Le groupe s'appelle « Recevoir du Drive » (il n'y a pas besoin d'un autre poste).

### 1.1.0 (animation libre)
- Fabrique IA › Animation › « Animation libre : decrivez-la, l'IA la construit… » : vous decrivez l'animation en phrases ; l'IA (Claude) ecrit une vraie composition HyperFrames (dessins SVG, graphiques, particules, textes, aux couleurs de votre charte).
- PhilCut verifie la composition (regles du rendu image par image, « hyperframes lint »), montre un apercu leger rendu gratuitement sur ce poste, puis vous demandez des changements en phrases (« Version d'avant » pour revenir) ; une erreur trouvee repart a l'IA d'un clic.
- Fabrication en qualite sur ce poste (gratuit) ou chez HeyGen, puis pose au-dessus du film ou a la ligne rouge ; « Ouvrir le projet HyperFrames » pour la retoucher dans HyperFrames Studio ou Claude Code.

### 1.0.9 (remplacer un element : deux facons, et une relecture)
- « Gemini trouve et remplace tout seul » (conseille, rien a tracer ; un cadre l'aide s'il le faut) ou « Je place moi-meme » (on trace ou va le nouvel element, a sa taille, et on choisit son orientation : vers la gauche, la droite, de face, de trois quarts, de profil).
- Apres chaque essai, une relecture par l'IA compare avant, apres et la fiche de la bibliotheque : ancien element remplace, ressemblance, personnes inchangees, decor inchange, avec les defauts vus. Clic sur le resultat : avant / apres.

### 1.0.8 (brouillon de toute la sequence)
- Brouillon Gemini Omni : chaque plan part de la derniere image du plan d'avant du brouillon (ou de l'image clef), comme dans la vraie fabrication. Avant, plusieurs plans repartaient de la photo de depart et la scene recommencait.
- Bouton « Ouvrir le dossier » a cote de « Revoir le brouillon » : la sequence entiere et chaque plan.

### 1.0.7 (enregistrement)
- « Enregistrer » ne s'arrete plus sur « WinError 32 : le fichier est utilise par un autre processus » (Google Drive, OneDrive ou l'antivirus qui lit le projet a ce moment-la) : PhilCut reessaie quelques secondes.

### 1.0.6 (retours du test du tarmac)
- Assistant : une carte renommee en la prenant dans la bibliotheque (« Maxime » devenu « Pilote Maxime ») garde ses plans ; avant, le personnage disparaissait des plans et n'avait pas de fiche.
- Plans coupes en deux : le sujet est repris en entier (« Les deux femmes marchent », et non « Les marchent »).
- HeyGen : « Recharger… » ouvre platform.heygen.com/billing.

### 1.0.5 (remplacer un element de l'image)
- Clic droit sur un plan › « Remplacer un element de l'image par un de ma bibliotheque… » : on trace un cadre autour de ce qui doit disparaitre (un avion, une voiture), on dit ce que c'est, on choisit l'element de la bibliotheque qui le remplace ; Gemini refait l'image, le reste (personnes, decor, lumiere) ne change pas. On regarde avant de poser ; environ 0,04 $ par essai, accord des personnes demande.

### 1.0.4 (plantage au demarrage)
- Corrige un plantage de Windows (code 0xc0000374) quand la mise a jour se telechargeait pendant la synchronisation : les verifications de certificats par Windows passent desormais une par une.

### 1.0.3 (Higgsfield : Seedance 2.5, console developpeur)
- Nouveau moteur video « Seedance 2.5 (Higgsfield) » : texte vers video, 4 a 30 s, 720p, tous les formats (9:16 compris), son du moteur seulement si demande.
- « Recharger… » et « Connecter » de Higgsfield ouvrent la console developpeur (open.higgsfield.ai, cles d'API et solde).

### 1.0.2 (retours du 20/11)
- Sous-titres animes en 9:16 plus gros d'office (texte une fois et un tiers plus grand, lignes plus courtes pour tenir dans l'ecran).
- Higgsfield : PhilCut precise que l'API se recharge sur la console (console.higgsfield.ai), en dollars ; les credits du site higgsfield.ai ne servent pas a l'API.

### 1.0.1 (neuf types d'animation de plus, « Recharger… » pour chaque modele)
- Animation : camembert (parts d'un total), jauge en pourcentage, comparaison avant / apres (avec l'evolution en %), classement en barres horizontales, chiffres clefs en tuiles, chronologie (frise, une ligne par date), liste a points, citation (mot par mot, puis l'auteur), appel a l'action (un bouton « S'abonner » que la souris vient cliquer, pose au-dessus du film).
- Ces types se calent eux aussi sur la voix (chaque element arrive quand il est dit) ou sur la musique, et sortent pareil avec les quatre moteurs (PhilCut, HyperFrames sur ce poste ou chez HeyGen, Remotion).
- « Preparer avec l'IA » connait les nouveaux types (lignes, texte du bouton) ; les vignettes des propositions gardent leurs proportions.
- Fabrique IA › « Credits et recharges des IA… » : chaque service payant (Claude, Gemini, fal.ai, Higgsfield, HeyGen), a quoi il sert, ses modeles, son credit, ce que PhilCut y a depense ce mois, « Recharger… » et « Connecter… ».
- Fabrique (plan genere par IA) : la ligne de credit suit le modele choisi ; Preferences › Assistant et IA : « Recharger… » a cote de chaque clef ; fenetre Animation : le credit de l'IA qui prepare et corrige.
- Remotion : le projet installe se met a jour tout seul avec PhilCut (pas besoin de reinstaller le moteur).

### 1.0.0 (sous-titres animes, habillage, animations calees sur la voix ou la musique)
- Sous-titres animes : les mots dits du montage (transcrits sur ce poste si besoin), en mot surligne, mots qui sautent, un grand mot a la fois ou karaoke ; poses au-dessus du film, exactement sous la voix.
- Habillage : bandeau nom et fonction, barre de progression sur toute la video avec vos reperes comme chapitres, capture qui defile dans un cadre.
- « Caler sur » la voix (le chiffre finit de monter quand il est dit, chaque barre arrive quand son mois est dit, le record quand il est dit) ou sur les temps de la musique du montage.
- Un seul horaire commun : le moteur PhilCut, HyperFrames (poste ou HeyGen) et Remotion donnent le meme film, cale au meme instant.

### 0.9.99 (animations : motion design dans PhilCut)
- Fabrique IA › Animation (motion design) : chiffre qui monte, barres qui poussent, courbe qui se trace, titre anime, ou les trois a la suite. On ecrit ce qu'on veut (« Preparer avec l'IA » remplit la fiche sans inventer de chiffres) ou on colle ses donnees (Excel, Sheets, CSV) ; apercu immediat, trois propositions (style de la charte, plus vif, plus sobre), curseurs (vitesse, rebond, decalage, epaisseur, lueur, taille du texte), remarque a l'instant corrigee par l'IA.
- Quatre moteurs au choix, PhilCut conseille (★) et dit pourquoi : moteur maison (rien a installer), HyperFrames sur ce poste (gratuit, installe une fois, environ 200 Mo), HyperFrames chez HeyGen (cloud, environ 0,10 $ la minute, credit affiche et « Recharger… »), Remotion sur ce poste (licence gratuite a confirmer une fois ; installe depuis npm). Le meme film quel que soit le moteur.
- Transparent (pose au-dessus du film, MOV ProRes 4444), formats 16:9, 9:16, 1:1, 4:5, zones sures de Reels, Shorts et TikTok, chiffres a la francaise (34 390), source affichee.
- « Ma charte » : couleurs, polices, logo, allure, mouvement, a eviter ; tiree d'un logo, d'une image ou de votre site ; contraste verifie (« Rendre lisible ») ; elle suit sur vos autres postes.
- « Projet HTML (HyperFrames, Claude Code)… » : pour qui veut retoucher l'animation a la main ; PhilCut suffit pour tout le reste.
- Nouveaux fournisseurs avec leur clef et leur credit : HeyGen (rendu des animations) et Higgsfield (plans video Kling, Hailuo… en paiement a l'usage, sans abonnement).

### 0.9.98 (le Realisateur et son correcteur)
- Assistant de creation : « Le Realisateur enchaine tout » (coche en premiere page, et dans Preferences). Il prend dans la bibliotheque ce qui porte le meme nom, prepare plans et images clefs, montre le brouillon gratuit et ne s'arrete que sur le brouillon et avant de payer. « ‹ Precedent » le met en pause, « Relancer le Realisateur » le reprend.
- Relecture des plans par l'IA (proposee apres la fabrication, environ 0,01 $ par plan) : visages, objets, gestes, raccords ; chaque defaut est note avec son instant.
- « Ce qui ne va pas » : vos remarques ecrites a l'instant de l'apercu, ou avec l'instant dans le texte (« a 0:12 le pilote n'a plus sa barbe »).
- « Proposer une correction » : la cause probable (plan, fiche ou image clef), ce qui est refait et le prix ; rien n'est paye sans votre accord.
- Deux remarques sur le meme element : proposition de l'ecrire dans sa fiche et dans la bibliotheque.

### 0.9.97 (synchronisation et Centre d'activite)
- Quitter : la synchronisation de fond ne bloque plus la sortie (elle reprend au prochain lancement, rien n'est perdu).
- Synchronisation avec Google Drive environ deux fois plus rapide (un dossier demande une fois au lieu de deux).
- Centre d'activite : plus de defilement horizontal ni de bouton coupe ; la colonne Tache passe a la ligne.


### 0.9.96 (retours du premier vrai essai)
- Fabrication d'un seul tenant : plus d'erreur 422 de Kling (« Prompt must not exceed 512 characters ») : chaque plan d'un meme calcul a une consigne courte (l'action d'abord ; visages et objets tenus par les fiches).
- « Reponse de l'IA illisible » : Gemini reflechit avant de repondre et cette reflexion mangeait la reponse ; la place est laissee, une reponse abimee est reparee ou redemandee une fois.
- Preparer les images : une erreur en route (reseau, credit) ne fait plus perdre les fiches et images deja faites ; un delai depasse est reessaye une fois.
- Bibliotheque, « Image d'un rush… » : apres le cadre, choix « Isoler par Gemini » (le sujet seul, entier, sur fond blanc, environ 0,04 $), « Garder le cadre tel quel » ou, pour une personne avec le modele installe, « Detourer sur ce poste ». Le detourage approximatif (qui melangeait le pilote et l'avion) est retire.
- « Nouveau… » : le nom se tape tout de suite.
- Credits : a cote de chaque service, ce que PhilCut a depense ce mois (images, videos) ; fal.ai ne donne son solde qu'a une clef de portee « ADMIN ».


### 0.9.95 (credit et Recharger partout)
- Les fenetres qui utilisent une IA payante montrent le credit restant et un bouton « Recharger… » : Ma bibliotheque de creations (Gemini, Claude), Clip de groupe et Narration (Gemini, fal.ai), Plan de liaison (Gemini, Claude), Atelier de logo et Fabrique musique (Claude, Gemini) ; deja la : assistant, Sequence IA, Prolonger, Faire parler, Transformer la voix, Tampons.
- Credit epuise : le bouton « Recharger… » du service concerne passe en rouge.


### 0.9.94 (credit epuise dit en clair)
- Quand le credit Gemini, Claude ou fal.ai est epuise, le message le dit en francais, precise que rien n'a ete fait ni facture et donne l'adresse ou recharger (au lieu de « 402 : Your prepayment credits are depleted… »).


### 0.9.92 et 0.9.93 (levres sur ce poste)
- Faire parler un plan sur votre son, gratuitement, sur votre carte NVIDIA de 8 Go : moteur "LatentSync 1.5 sur ce poste" (Windows). A installer une fois dans Preferences › IA locale, "Levres synchronisees sur ce poste" (environ 9 Go : programme et modeles).
- Quand il est installe, c'est le moteur propose d'abord ; aucun cout, la barre du bas suit le calcul (visage, levres, recollage). Si la memoire de la carte manque ou si le visage est introuvable, la raison est dite.
- Le reperage du visage (InsightFace) est reserve a un usage non commercial.


### 0.9.91 (brouillon de toute la sequence)
- Assistant, etape des images : "Brouillon de toute la sequence…" pour voir la sequence entiere, a la bonne duree, avant de payer la vraie fabrication. Rien n'est pose dans le film.
- Trois facons : images et textes plan par plan (gratuit, immediat ; fondu vers l'image clef), IA video de ce poste (gratuit, lent), Gemini Omni 360p (video bon marche, prix demande).
- "Revoir le brouillon" le rouvre.


### 0.9.90 (sequences continues)
- Avec Kling O3 Reference, les plans qui se suivent jusqu'a la prochaine image clef (15 s et six plans au plus) sont fabriques d'un seul calcul : les gestes continuent d'un plan a l'autre, sans arret ni saut ; la video est ensuite coupee en ses plans. Meme prix (a la seconde).
- Dans la liste des plans, ⛓ relie les plans faits ensemble ; "Refaire ce plan…" refait aussi les plans suivants du meme calcul (ils partent de sa fin).
- Meme chose dans la Sequence IA. Preferences › IA locale : "Faire d'un seul calcul les plans d'un meme moment" (decoche = plan par plan).
- Images d'exemple de la bibliotheque toute faite : 175 images (tenues, pieces, lieux, vehicules, avions, personnages types).


### 0.9.89 (bibliotheque toute faite)
- "Toute faite…" dans Ma bibliotheque de creations et sur les cartes de l'assistant : 188 descriptions pretes, avec leurs mots anglais pour les IA. Tenues completes ; pieces : hauts, bas, robes, vestes et manteaux, chaussures (baskets, mocassins, bottines, bottes, santiags, escarpins talons hauts, moyens ou petits, ballerines…), chapeaux (casquette, bonnet, borsalino, texan, panama…), accessoires, matieres (luxe, cachemire, cuir, daim, soie…) ; 33 lieux (piscine, bord de mer, monuments, maison, jardin…) ; vehicules (limousine, sportive, citadine, berline, SUV…) ; avions et autres transports (avion de ligne, jet, helicoptere…) ; personnages types inventes.
- Filtre Femme / Homme et recherche par mot ; image d'exemple quand elle existe. Une description prise devient la votre, modifiable ; vos creations s'ajoutent a cote.
- Tenue : "Composer…" piece par piece (haut, bas ou robe, veste, chaussures, chapeau, accessoire, matiere).


### 0.9.88 (atelier de creation : personnages, lieux, tenues)
- Ma bibliotheque de creations : chaque personnage, objet ou lieu se cree "Reel" (vos photos), "Inspire de photos" (ressemblance gardee, adapte par la description) ou "Invente" (description). Plusieurs photos par element ; "Image d'un rush…" prend une image a la ligne rouge dans n'importe quel rush, a encadrer. L'accord de la personne est demande pour "Reel" et "Inspire".
- Lieux : "Faire sa planche (Gemini)…" : quatre vues du meme lieu, meme lumiere ; elle sert de decor aux images clefs.
- Tenues : nouveau genre "Tenue" ; "Tenues toutes faites…" (bureau et ville, soiree, decontracte et sport, uniformes et metiers) ; image de la tenue par Gemini. Un personnage a sa tenue habituelle ; dans l'assistant, "Tenue dans cette scene" sur chaque carte de personne (la fiche est refaite avec la nouvelle tenue).
- Assistant : sur une carte, "Une photo a moi" › "Image d'un rush…" ; les images clefs disent pourquoi elles sont la.


### 0.9.87 (images clefs, relier deux rushes)
- Nouvelle facon de fabriquer : chaque plan part de la vraie fin de la video du plan d'avant (plus d'image de depart inventee) ; une image de fin n'est imposee qu'aux images clefs (nouveau lieu, quelqu'un qui attend ou arrive, la fin). Les gestes s'enchainent naturellement, les visages restent ceux des fiches.
- "Ce qui n'a pas ete filme entre ce plan et le suivant" : la video part de la derniere image du premier rush et arrive exactement sur la premiere image du suivant ; l'assistant voit l'avant et l'apres cote a cote et prevoit les images clefs entre les deux.
- Images clefs creees avec les fiches (personnes, objets, vehicules) et les photos reelles des lieux, ou prises dans un rush : "Image de la ligne rouge". Case "Image clef a la fin de ce plan" pour en ajouter ou en retirer.
- Jusqu'a quatre personnes ou objets suivis par plan (Kling O3).


### 0.9.86 (corrections de l'assistant de creation, image par image)
- Timeline : au-dessus des pistes, ◀| et |▶ avancent d'une image exactement, [ et ] choisissent les images (une seule image possible), "Supprimer N image(s)" les retire et recolle la suite. Maj + fleches : une image de plus ou de moins.
- Assistant : les images envoyees au moteur video sont agrandies si elles sont trop petites (fal refusait les decoupes : "image too small") ; la photo JPEG n'est plus annoncee PNG a Claude (erreur 400) ; si l'image est refusee, l'idee est relue sans elle.
- Les personnes decoupees sont detourees sur fond blanc ; la photo de groupe n'est plus envoyee comme reference d'une seule personne.
- Continuite : chaque plan dit qui on voit ("Qui", vide = personne) et ou sont les autres (au survol) ; nouvelle colonne "Cadrage" (plan large, serre, mouvement) ; "✨ Verifier la continuite". Les personnes montees en voiture ne reapparaissent plus ; l'image d'arrivee suit le cadrage.
- Revenir en arriere ne perd plus rien : "‹ Precedent" puis "Suivant" sans changement retrouve tout ; clic sur une etape du fil en haut ; seul ce qui a change est refait (et le plan qui en part).
- Une image corrigee est montree et entouree en orange ; l'assistant propose de refaire l'image suivante qui en part ; la consigne de correction parle du cadrage.
- "Images de controle" au choix : Gemini (fidele, payant), IA de ce poste (gratuite), aucune ; aussi dans Preferences › IA locale.
- Assistant visible et modifiable a chaque etape ; credits et "Recharger…" des IA utilisees (Claude, Gemini, fal.ai) ; explication de la phrase "dites-le en clair".
- "Regler moi-meme…" puis "‹ Retour a l'assistant" depuis la Sequence IA, avec les reglages faits.
- Exemples des champs neutres et varies (plus d'exemples personnels).


### 0.9.85 (catalogue des IA et mises a jour)
- Aide (ou Fabrique IA) › "Mises a jour des IA (locales et cloud)..." : onglet "Sur ce poste", les moteurs et modeles de l'IA locale qui ont une nouvelle version (ce qui change, pourquoi, taille) ; on coche, "Mettre a jour la selection". Le telechargement se fait en fond (fermer ou "Reduire" ne l'arrete pas), puis l'IA est essayee : si l'essai rate, l'ancienne version revient toute seule.
- L'ancienne version est gardee : "Revenir" la remet ; "Liberer la place" efface les anciennes versions. Un modele retire du catalogue est propose avec son remplacant (l'ancien reste installe).
- Chaque semaine, PhilCut regarde s'il y a du nouveau et le dit dans la barre du bas ("✦ IA : ... mise(s) a jour") ; rien ne s'installe sans vous. Preferences › IA locale : case "Chercher les mises a jour des IA" et bouton "Mises a jour des IA...".
- Onglet "Dans le cloud" : chaque service IA cloud (fond, suivi, levres, bruitages, voix, videos IA), a quoi il sert, son prix indicatif et son etat. Adresses et prix sont relus chaque jour dans le catalogue en ligne : un service retire est remplace par celui indique, et la barre du bas le dit. Le prix est toujours demande avant de payer.
- Cote projet : veille hebdomadaire des modeles (Hugging Face) avec essai reel avant publication, et des prix fal.ai.


### 0.9.84 (fond leve pour tout sujet, suivi precis par le cloud)
- Changer le fond d'un rush sans fond vert, quel que soit le sujet (personne, animal, objet, avion) : effet "Changer le fond (detourage)", Inspecteur › "Preparer par l'IA cloud (environ ... $)..." (Bria VRMBG 3.0 sur fal.ai, environ 0,05 $ la seconde, prix demande). La video rendue avec sa transparence est gardee sur ce poste : le meme passage n'est jamais repaye ; a l'export, elle sert de masque au plan (ses effets et son cadrage restent). Methode au choix : "IA de ce poste (personnes, gratuit)" ou "IA cloud, tout sujet".
- Suivi precis par le cloud (SAM 3 sur fal.ai, quelques centimes) : pour une zone (flou, cache), Inspecteur ou clic droit › "Suivre precisement (IA cloud)" ; pour une fleche, un texte ou un Goodie, "Accrocher..." › case "Suivi precis par l'IA cloud". Le sujet est suivi meme s'il se tourne, se cache un instant ou change de taille, en avant et en arriere.


### 0.9.83 (la bibliotheque partout)
- Sequence IA, onglet Personnages et lieux : bouton "Ma bibliotheque" (prendre un personnage, un objet ou un lieu garde, avec sa fiche ; ou garder la ligne choisie).
- Clip de groupe : "Depuis ma bibliotheque..." ajoute un musicien garde, avec son visage (il n'est pas redessine) ; "☆ Garder" range le musicien choisi.
- Fabrique musique : "A la maniere de..." › "Une voix de ma bibliotheque..." (voix decrite, ou timbre garde avec accord) ; "Choisir un morceau..." › "Un style de ma bibliotheque..." ; apres la creation, "☆ Garder dans ma bibliotheque" range le morceau, et aussi le style entendu et la voix decrite s'il y en a.


### 0.9.82 (intro et logo anime, de l'idee au resultat)
- Fabrique IA › Logo, intro et vignette › "Assistant de creation : une intro ou un logo anime..." (ou "Une intro ou un logo anime" dans l'assistant) : "une intro de 3 s style cinema avec mon logo et un impact" donne quatre cartes pre-remplies.
- Logo : un de vos logos (Atelier), une image a vous, dessine par l'IA (environ 0,04 $, confirme), de la bibliotheque, ou aucun. Style : un des modeles animes et sa couleur d'accent (ou choisi d'apres une description). Fond : degrade, couleur unie, images du film floutees, pose sur le film, une image (a vous, dessinee, de la bibliotheque). Son : un bruitage, un jingle cree sur ce poste, un son a vous, de la bibliotheque, ou aucun.
- Titre et sous-titre avec "✨ Ameliorer", duree, ou la poser (debut, fin, ligne rouge, medias) : l'apercu anime suit en direct.
- La fabrication mele le son a l'animation ; on regarde avec le son avant de poser. "☆ Garder ce style d'intro" range le modele, les couleurs et le fond dans la bibliotheque ; logo, fond et son se gardent aussi.
- "Regler moi-meme" ouvre la Fabrique habituelle avec le titre et le logo.


### 0.9.81 (ma bibliotheque de creations, lieux)
- Fabrique IA › "Ma bibliotheque de creations..." : personnages et musiciens (avec leur fiche), objets, lieux, voix (chanteur, chanteuse, narration ; voix decrite ou timbre garde avec accord), styles musicaux et visuels nommes, musiques, images. Chercher, renommer, retirer (corbeille, rien n'est efface), "Nouveau..." pour en creer : "Faire sa fiche", "Decrire d'apres un morceau", "Garder son timbre", "Ecouter un morceau".
- Rangee avec vos reglages : elle vous suit sur vos autres postes, et servira aux autres logiciels PhilFactory. On n'y range que sur clic : "☆ Garder" sur chaque carte de l'assistant, sur une fiche a l'etape des images, sur la musique creee.
- Chaque carte de l'assistant propose "Dans ma bibliotheque" : la fiche, la voix ou le style gardes sont repris tels quels (une fiche gardee n'est pas repayee).
- Assistant video : les lieux ont leur carte (le decor de l'image, une photo, decrit, ou de la bibliotheque) ; chaque plan sait dans quel lieu il se passe.


### 0.9.80 (de l'idee au resultat : video et musique)
- L'assistant de creation commence par une seule question, "Que voulez-vous faire ?" : vous l'ecrivez en quelques mots ; il devine s'il s'agit de la suite du plan, d'une scene, ou d'une musique ou chanson (modifiable d'un clic).
- Video : une carte par personne et par objet important, deduite et pre-remplie (une fiche par personne, jamais deux ; le chauffeur invente a la sienne). Sur la derniere image, l'IA propose le cadre de chaque personne ; un clic ou un trace le corrige, et c'est cette decoupe qui fait la fiche. Pour chaque carte : dans l'image, une photo a vous, ou invente d'apres la description ("Completer la description" par l'IA).
- Musique et chanson (Fabrique IA › Musique › "Assistant de creation") : "une ballade rock de 3 minutes, rapide avec au milieu un long passage lent, le style de mon groupe et sa voix plus feminine et chaude" donne trois cartes (style, voix, paroles) et un deroule. Style : un morceau a vous ou trouve en ligne, dont on s'inspire ou que l'on reorchestre (s'il est a vous, declare) ; voix : sa maniere de chanter decrite, ou son timbre garde (accord de la personne), avec ce qu'il faut changer ; paroles ecrites par vous ou par l'IA.
- La musique est creee partie par partie, chacune a son tempo, meme style, meme voix, meme tonalite, puis enchainee en fondu d'une mesure ; une partie se refait seule.
- Tout texte propose (idee, descriptions, plans, parties, paroles) a son bouton "✨ Ameliorer" : l'IA reformule sans changer le sens, les deux versions sont montrees, vous choisissez.
- "Regler moi-meme" ouvre ce qui est prepare dans la Sequence IA ou la Fabrique musique : rien n'est perdu.
- Budget : tant que rien n'est prevu, seul le depense s'affiche (plus de "depasse" rouge a tort apres la premiere lecture).


### 0.9.79 (assistant de creation : le mode assiste)
- Nouveau : Fabrique IA › Video › "Assistant de creation : guide pas a pas..." et, au clic droit sur un plan, "Continuer ce plan avec l'assistant IA...". Vous racontez la suite d'un trait ; l'assistant (Claude par defaut, Gemini ou l'IA de cet ordinateur, au choix) regarde la derniere image, propose les personnes, les objets importants et les plans d'une seule action ; vous corrigez dans les tableaux ou en clair ("le chauffeur plus age", "un plan de plus ou elles saluent").
- Il prepare ensuite les fiches et les images de depart et d'arrivee, vous les montre AVANT la video ("Corriger..." refait une image d'apres ce que vous ecrivez), fabrique les plans a la chaine puis relit chacun : ✓ ou ⚠ avec la raison (visages, action). Un plan rate est signale et propose a refaire : c'est vous qui decidez.
- Budget toujours affiche en bas : prevu et depense ; le depense passe en rouge avec "depasse" s'il franchit le prevu. Rien de payant ne part sans confirmation.
- "Le regler moi-meme..." ouvre la meme histoire dans la Sequence IA (mode manuel) ; "Prolonger ce plan" propose le mode assiste.
- Fiche d'un objet important (vehicule...) pour le garder identique d'un plan a l'autre ; "Style" = une allure "a la maniere de" (jamais un visage copie).
- A venir sur le meme modele : intro et logo, puis musique, voix et chanson.


### 0.9.78
- Fichier : "Exporter la video vers un emplacement (cloud, NAS)..." et "Envoyer une video deja exportee vers un emplacement..." ; dans la fenetre d'export, la case "Puis l'envoyer vers un emplacement (NAS, Google Drive, pCloud, OneDrive...)".
- Fondus donnes d'office aux musiques et sons : reglables dans Preferences › Export (0 = aucun).
- La disposition (largeur des medias, de l'apercu, du volet de droite, hauteur de la timeline) est remise a l'ouverture une fois PhilCut a sa vraie taille (avant, Qt la redistribuait).
- Tampons maison : ceux qui sont prets portent ✓ et se posent directement depuis leur onglet (double-clic ou "Mettre dans le film...") ; plus besoin d'aller les chercher dans "Ma bibliotheque".
- Bruitages (fenetre et listes des tampons IA) et modeles de tampons IA : par ordre alphabetique.
- Telecharger un son ou un extrait en ligne : quand FFmpeg echoue pendant le decoupage fait par yt-dlp (journal du 17/11 : "ffmpeg exited with code 3436169992"), le fichier est telecharge tel quel puis PhilCut coupe et convertit lui-meme.


### 0.9.77 (visages gardes sur toute l'histoire)
- Sequence IA : un plan enchaine demarre sur l'image d'arrivee validee du plan precedent (propre, visages d'apres la fiche) et non plus sur la derniere image de sa video, ou les visages avaient deja derive : la derive ne s'accumule plus de plan en plan.
- Image d'arrivee : les fiches des personnages passent en premier ; un visage qui a derive dans l'image de depart est corrige d'apres la fiche.
- Fiche personnage d'apres une photo de groupe : Gemini ne dessine que la personne decrite (ex. : "a gauche, cheveux longs bruns, manteau noir"). Un personnage nomme comme un groupe ("Les deux") est signale : une fiche = une personne.
- Personnage invente sans photo (le chauffeur) : sa fiche est dessinee d'apres sa description et le garde identique d'un plan a l'autre.
- Un plan dont le champ "Personnages" est vide recoit maintenant TOUS les personnages de l'histoire (avant : aucun, et le moteur inventait les visages).
- "pour que", "afin que", "pendant que" sont reconnus comme deux actions dans un plan (avertissement et "Couper en deux plans").
- Journal : le clic dans le guide qui provoquait une erreur ("CaseGuide already deleted") est corrige.


### 0.9.76 (prolonger un rush par l'IA, en une fois)
- "Prolonger ce plan" › "Prolonge par l'IA cloud, fidele" : une PHOTO etait prolongee en image fixe (zoom lent) au lieu d'etre animee : corrige, la photo est le point de depart de la video.
- Toute la suite se decrit d'un coup ("elles descendent les marches, puis vont vers la limousine, puis le chauffeur les aide a monter, puis la limousine demarre") : PhilCut en fait des etapes d'une seule action (une indication de camera reste avec son action), les montre avec leur duree et le prix total, puis les fabrique a la chaine, chaque etape partant de la derniere image de la precedente, et montre le tout avant de le poser. Duree jusqu'a 60 s.
- La confirmation dit ce qui part : la derniere image du plan (point de depart) et deux images de repere (debut et milieu) pour que le moteur connaisse les personnes ; pour une photo, la photo seule.
- "Recharger..." ouvre directement la page des credits de fal.ai.
- Bulles d'aide longues : elles passent a la ligne au lieu d'etre coupees par le bord de l'ecran. Prix de la Sequence IA avec une virgule.


### 0.9.75 (transformer une voix, guides)
- "Transformer la voix..." (Inspecteur, groupe Voix et son ; bouton Voix et son de la barre) : sur ce poste, gratuit, hauteur et timbre (formants) reglables, prereglages "Plus masculine", "Plus feminine", "Voix d'enfant", "Narrateur pose", "Grosse voix", "Petite voix" ; on ecoute avant d'appliquer, la transformation se rend a l'export et se retire. Par l'IA cloud (fal.ai, 0,30 $ la minute, prix demande) : la voix du plan est redite par une voix toute faite (femme ou homme) avec les memes intonations, bruit de fond retire au choix ; ecoutee avant d'etre posee sur la piste Voix (son d'origine coupe, un Annuler). Seulement sa voix ou celle d'une personne d'accord (case obligatoire).
- Guides : "Transformer une voix", "Une fleche, un texte ou un goodie qui suit une personne ou un objet" (c'etait deja possible : clic droit sur l'element, "Accrocher a une personne"), "Changer le fond" corrige (l'effet "Changer le fond (detourage)" detoure deja sur ce poste un rush filme n'importe ou).


### 0.9.74 (son des tampons IA par le cloud)
- Tampons IA : nouveau choix "Son" : sur ce poste (gratuit) ou "IA cloud : voix Gemini, bruitages d'apres la video (fal.ai)". Les bruitages sont fabriques d'apres la video du tampon (environ 0,001 $ la seconde), la phrase est dite par la voix Gemini dans le style choisi (grosse voix, petite voix, robot, radio...). Prix demande, credit fal.ai affiche.
- Nouveau champ "Son decrit" ("roulement de tambour, quelques cymbales"). La phrase d'image ne fait aucun son : ce qui y decrit le son ("en son...", "on entend...", "and the sound of...") en est retire et passe a "Son decrit".

### 0.9.73 (images vues avant la video, voix)
- Sequence IA, moteur Reference : avant toute video, la fenetre "Images des plans" montre pour chaque plan l'image de depart et l'image d'arrivee composees par Gemini (quelques centimes chacune). On garde, on refait avec une precision ("assise, l'ordinateur ouvert"), on met sa propre image ou l'image du film a la ligne rouge, ou on laisse le plan finir librement. Seuls les plans valides partent en video ("Fabriquer" renvoie vers cette fenetre sinon).
- Retouches de voix : "Ecouter avec ces retouches" marche (le son n'etait jamais joue) et part de la ligne rouge ; choisir une retouche depuis "Voix et son" la fait entendre aussitot ; un seul traitement complet a la fois (studio, narration...) : en cocher un remplace l'autre, grave et aigu s'excluent ; "Appliquer a..." recopie les retouches sur les plans selectionnes, la piste ou le meme rush.
- Continuer avec ma voix : un mot qui fait se perdre le modele ("video" avec accent) n'arrete plus la fabrication : la phrase est refaite sans accents ; sinon, le message dit quelle phrase coince.
- Guides : "Retoucher une voix et l'entendre", "Creer un tampon IA avec un vrai son".

## Nouveautes de 0.9.72

### 0.9.72 (personnage fidele d'un plan a l'autre, plans plus longs, rallonger un rush)
- Nouveau moteur "Kling O3 Reference : personnage fidele (fal)" : il recoit le personnage comme "element" (sa fiche et ses images) et le garde identique ; image de depart ET image d'arrivee ; jusqu'a 15 s par plan ; 0,084 $/s sans son.
- Sequence IA, onglet des personnages : "Fiche personnage..." compose avec Gemini une planche du personnage (face, trois quarts, profil, en pied) d'apres ses images ; on la regarde avant de la garder. Faite d'office avant le premier plan si elle manque (case "Image d'arrivee et fiche personnage").
- Image d'arrivee : la pose a la fin du plan est composee d'apres l'image de depart ; le moteur doit la rejoindre, il ne peut plus faire traverser la table ni changer de visage en route.
- "Enchainer" (coche d'office) : chaque plan demarre sur la derniere image exacte du plan precedent, raccord parfait. Un plan rate en cours de fabrication n'efface plus les plans deja payes.
- "Prolonger ce plan" : nouvelle maniere "Prolonge par l'IA cloud, fidele" (Kling O3 Reference) : la suite part de la derniere image du rush, avec ses personnes et objets en reference, jusqu'a 15 s, "Suite" a decrire dans votre langue ; prix demande avant.
- Credit restant : Sequence IA, Prolonger et Faire parler montrent le credit fal.ai restant et un bouton "Recharger..." (Google ne donne pas le solde d'une clef Gemini : le bouton ouvre le suivi des depenses).
- Fenetres de travail : toutes recoivent "Reduire" pendant un calcul (Tampons video compris) ; la vignette composee ne bloque plus PhilCut.
- Tampons, "Ma bibliotheque" : glisser une icone la met a la place de celle survolee ; elle ne part plus hors de vue.
- Faire parler : la case du visage et le cout restent visibles pres des boutons, et le message dit pourquoi "Faire parler" est grise.
- Guide "Comment faire" : "Garder le meme personnage d'un plan a l'autre", "Rallonger un rush ou creer sa suite", "Voir le credit restant et le recharger".

## Nouveautes de 0.9.71

### 0.9.71 (journal des plantages sans fausses alertes)
- "Installer et redemarrer" pendant une synchronisation ne laisse plus une fausse "access violation" dans le journal : la sortie voulue coupe d'abord la surveillance.
- La fenetre de fichiers de Windows ne laisse plus de fausse "Windows fatal exception 0x80040155" (erreur interne de Windows qu'il rattrape lui-meme).
- Google Drive lent ou injoignable n'est plus annonce comme "autorisation expiree, autorisez a nouveau" : "ne repond pas pour le moment, la synchronisation reessaiera seule".
- Feuille de test : les fiches validees par Philippe sont rangees dans "guideline-tests-validees.md".

## Nouveautes de 0.9.70


### 0.9.70 (Sequence IA : gestes coherents, personnage fidele a son image)
- Une action par plan : les moteurs video ne reussissent bien qu'une action simple ; deux actions enchainees ("contourne le bureau et s'assoit") donnent des gestes incoherents (traverser la table). PhilCut les repere (signe ⚠ dans la liste, avertissement sous "Ce qu'on voit" et avant de fabriquer), "Couper en deux plans" ou "Une action par plan" pour tous.
- Le decoupage par l'IA ne fait plus qu'une action simple par plan (4 a 6 s) ; la consigne envoyee au moteur demande une seule action lente et physiquement possible (on contourne les meubles, on ne traverse rien) ; les consignes ecrites par PhilCut avant cette version sont refaites a la fabrication.
- Personnage fidele : sans image de depart, le moteur reinventait le personnage d'apres sa description. Desormais, si le personnage (ou le lieu) a des images, l'image de depart est composee d'office avec elles par Gemini (0,04 $ par plan, compte dans le prix ; case "Image de depart par Gemini").

## Nouveautes de 0.9.69


### 0.9.69 (la voix : un seul reglage)
- Sequence IA, "Repliques" decide tout : "Aucune voix : personne ne parle" ; voix de ce poste ou voix Gemini posees ensuite par PhilCut ; ou nouveau "Voix du moteur video" : le moteur (Kling, Seedance, Gemini) fait parler les personnages avec la video, levres naturelles, d'apres les repliques ecrites.
- Avec "Voix du moteur", le son fabrique est demande et garde au montage ; sinon il n'est pas fabrique (Kling, Seedance) ou coupe au montage (Gemini). Le prix suit le reglage (Kling : 0,112 $/s sans son, 0,168 $/s avec).

## Nouveautes de 0.9.68


### 0.9.68 (fenetres qui ne bloquent plus, certificats, histoire sans voix)
- La Sequence IA ne bloque plus PhilCut : on continue a monter pendant la fabrication ; "Reduire (suivi dans la barre du bas)" pendant un calcul ; le menu la rouvre. Meme chose pour la presentation de photos, les modeles de montage, prolonger un plan, les tampons video, l'atelier de logo et la publication : fermer pendant un calcul range la fenetre, le calcul continue et la barre du bas le suit (l'atelier de logo ne fige plus PhilCut 30 s, la publication n'est plus arretee).
- Erreur "CERTIFICATE_VERIFY_FAILED" (fal.ai sous Windows) : toutes les connexions sont verifiees par Windows lui-meme, comme le navigateur (le correctif n'etait branche que pour la mise a jour).
- Sequence IA : "Repliques > Aucune voix : personne ne parle" ; la consigne demande des bouches fermees et le son invente par le moteur (Gemini) est coupe au montage.
- Kling 3.0 et Seedance (fal.ai) ne fabriquent plus de son ni de voix : PhilCut pose le sien. Kling passe de 0,14 a 0,112 $ la seconde.

## Nouveautes de 0.9.67


### 0.9.67 (video de narration d'apres ce qui est dit)
- Clic droit sur la voix > "Illustrer ce qui est dit (video de narration)..." (ou Fabrique IA > Video > "Video de narration d'apres ce qui est dit...").
- "Ecouter et decouper" : la voix est transcrite sur ce poste au mot pres, puis decoupee en idees de 2 a 8 secondes (fin de phrase, silences, virgules), sans trou.
- Une image animee proposee par idee, modifiable ; "Idees d'images avec l'IA" (Claude, Gemini ou ce poste) propose des plans concrets et varies, sans texte a l'ecran.
- Rendu : cinema realiste, documentaire, dessin anime, aquarelle animee, animation 3D ; paysage ou vertical.
- Presentateur facultatif : il apparait au debut, a la fin et de temps en temps, et dit exactement son passage de voix (levres calees, OmniHuman) ; son image : un fichier, ou creee par Gemini d'apres une description ; case du visage obligatoire.
- Fabrication par le cloud, prix total detaille et demande avant ; fermer la fenetre n'arrete rien ; un plan rate n'arrete pas les autres. Apercu de chaque plan, puis "Poser sous les mots" : chaque plan exactement sous les mots qu'il illustre, au-dessus du film, muet ; un seul Annuler. La narration est gardee avec la voix et se rouvre.
- Tableaux du clip et de la narration : les textes longs passent a la ligne (plus de texte coupe).
- Nouveau guide : "Illustrer ce qui est dit : video de narration".

## Nouveautes de 0.9.66


### 0.9.66 (clip de groupe deduit de la chanson)
- Clic droit sur une chanson > "Creer le clip du groupe d'apres ce morceau..." (ou Fabrique IA > Video > "Clip de groupe d'apres une chanson...").
- PhilCut ecoute le morceau sur ce poste : tempo, mesures, parties (intro, couplets, montee, refrains, solo, fin, en couleurs), voix separee pour savoir quand on chante.
- Il invente le groupe d'apres le son (ou d'apres le style de la Fabrique musique) : chanteur ou chanteuse, guitare, basse, batterie, claviers, machines, cordes, cuivres ; descriptions modifiables.
- Lieu : concert sur scene ou clip tourne ailleurs (lieu propose d'apres l'ambiance) ; dessin anime ou realiste ; paysage ou vertical.
- Decoupage plan par plan cale sur les mesures (plans longs au calme, courts au refrain), modifiable ; "Idees avec l'IA" d'apres l'ambiance et les paroles. Un refrain qui revient reprend les plans du premier : bien moins cher.
- Fabrication par le cloud (Gemini, fal.ai) : memes visages dans tous les plans (portraits puis images de depart), levres du chanteur calees sur la voix separee ; prix total detaille et demande avant ; fermer la fenetre n'arrete rien ; un plan rate n'arrete pas les autres.
- Apercu de chaque plan, puis "Poser le clip sous la chanson" : chaque coupe sur une mesure, plans muets, un seul Annuler. Le clip est garde avec le morceau et se rouvre.
- Fabrique musique : nouvelle ligne "Clip video" (concert, ailleurs, dessin anime) : la fenetre du clip s'ouvre des que le morceau est pose.
- Nouveau guide : "Creer le clip d'un groupe d'apres une chanson".

## Nouveautes de 0.9.65


### 0.9.65 (faire parler un personnage sur votre son)
- Le son d'abord : posez la voix (ou la chanson) sur la timeline, puis les levres sont fabriquees dessus.
- Clic droit sur un plan video > "Faire parler ce plan sur le son dessous..." : seule la bouche est refaite pour dire le son qui passe sous le plan (voix et musiques a leur place). LatentSync (0,20 $ jusqu'a 40 s) ou Sync lipsync-2 (3 $ la minute, le plus precis), par fal.ai.
- Fabrique IA > Video > "Personnage qui parle (une image et votre son)..." : une image du personnage devient une video qui dit votre son (levres, tete, regard). OmniHuman 1.5 (0,16 $ la seconde), attitude et gestes ecrits dans votre langue.
- "Isoler d'abord la voix" : pour une chanson ou une musique derriere, les levres suivent la voix seule.
- Cout annonce et demande avant ; apercu avant de poser ; le plan pose est muet (le son reste celui de la timeline) ; un seul Annuler. Case obligatoire : personnage invente, votre visage, ou une personne d'accord, jamais une personnalite.
- Fermer la fenetre ne perd rien : la barre du bas suit le calcul.
- Nouveau guide : "Faire parler un personnage sur ma voix".

## Nouveautes de 0.9.64


### 0.9.64 (fermer une fenetre ne perd plus une creation)
- Fermer la Fabrique musique (ou le plan de liaison, Continuer avec ma voix, Separer voix et musique, la Sequence IA) pendant un calcul : la fenetre se range, le calcul continue. La barre du bas le suit avec "Afficher la fenetre" ; a la fin, "Voir le resultat" rouvre la fenetre avec le resultat a ecouter ou regarder et a poser.
- Le Centre d'activite (barre du bas, clic) garde ces boutons : on retrouve le resultat meme plus tard.
- La Fabrique musique ne bloque plus PhilCut : on continue a monter pendant la creation ; Fabrique IA > Musique rouvre la meme fenetre tant qu'une creation est en route ou pas encore vue.
- Atelier IA (effets video et image) : "Voir le resultat" a la fin, comme les autres.

## Nouveautes de 0.9.63


### 0.9.63 (Fabrique musique : a la maniere de, voix, passage)
- "A la maniere de" : la liste passe de 74 a plus de 250 references (rock, metal, pop, chanson, rap, electro, jazz, musiques de film et compositeurs d'aujourd'hui, classique, musiques du monde). Elle vient aussi du catalogue en ligne : elle s'enrichit et suit la mode sans nouvelle version.
- Fenetre "a la maniere de" : filtre par famille, recherche tolerante ("metallic" trouve Metallica et tout le metal ; une faute de frappe passe), liste alphabetique. Un nom absent : "Utiliser", l'IA le decrira sur votre clic.
- Ligne Voix, bouton "A la maniere de..." : chanter a la maniere d'un chanteur ou d'un groupe ; ou "Decrire la voix d'un morceau" (de ce poste ou en ligne) : on choisit le passage ou la voix chante, PhilCut l'isole de la musique, mesure registre, etendue, vibrato, timbre, et l'ecrit dans la consigne. La voix n'est jamais copiee.
- S'inspirer d'un morceau : on choisit le passage (tout le morceau, un refrain, une intro) ; seul ce passage est analyse, et reorchestre si le morceau est libre.
- Musique en ligne : "Plus de resultats" (30 de plus a chaque clic, jusqu'a 300). "S'inspirer de ce morceau" (et "Poser dans le film") sont actifs des qu'un morceau est choisi : le clic telecharge puis continue tout seul.
- Le bouton "Style a la maniere de" de la ligne Phrase decrit maintenant l'orchestre ET la voix ; celui de la ligne Voix, la voix seule.
- Nouveau guide : "Creer une musique a la maniere de...".

## Nouveautes de 0.9.62


### 0.9.62 (dossiers des clouds)
- Dossier des projets (ou des rushes) pas encore cree sur le cloud : la fenetre "Choisir un dossier" s'ouvre dans le dossier parent et le dit, avec "Le creer maintenant".
- En validant les Preferences, si le role des comptes a change, PhilCut cree le dossier des projets et celui des rushes sur leurs comptes (resultat dans la barre du bas).
- Correction importante : envoyer un projet sur pCloud aurait cree un dossier portant le nom du fichier ; "Nouveau dossier" sur kDrive creait un dossier "_" en trop.
- Les fenetres Ouvrir / Enregistrer / Choisir un dossier d'un emplacement s'ouvrent centrees sur PhilCut et ne depassent plus de l'ecran.
- Mots de passe et clefs entre vos postes (Preferences > Comptes et synchro), comme PhilPDF : sous la case "Synchroniser aussi les mots de passe et clefs", l'etat (phrase gardee sur ce poste, indice, ce qui est partage, dernier envoi), les boutons "Phrase secrete..." et "Changer la phrase ou l'indice...", et l'explication. Cocher la case demande la phrase tout de suite. L'onglet Assistant et IA dit ou cela se regle.

## Nouveautes de 0.9.61

### 0.9.61 (consignes en anglais : on ecrit dans sa langue, on voit les deux)
- Partout ou une consigne doit partir en anglais (plan de liaison, sequence de personnages, tampons IA, musique IA) : une case "Dans votre langue", traduite en direct dans une case "En anglais, envoye au moteur". La traduction reste modifiable pour l'ameliorer ; corrigee a la main, c'est elle qui part.
- Une consigne redigee en anglais par l'IA (ou par "Rediger la consigne", ou une proposition du plan de liaison) est traduite dans votre langue pour que vous la lisiez.
- Fabrique : sous la phrase, l'anglais qui partira au moteur s'affiche en direct (avec la description du style "a la maniere de") ; corrige a la main, c'est lui qui part.
- Mots sans traduction : signales, a ecrire en anglais ; PhilCut en anglais : une seule case.

## Nouveautes de 0.9.60

### 0.9.60 (police du titre des vignettes)
- Vignette : nouvelle liste "Police du titre" dans le groupe Style. Par defaut "Celle du kit" (Anton pour Punchy, Bebas Neue pour Documentaire et Aviation, Poppins pour Editorial et Tech) ; sinon les polices livrees avec PhilCut, puis celles de l'ordinateur, chaque nom ecrit dans sa propre police. Le reste du style (contour, ombre, couleurs) ne change pas ; le choix reste modifiable en rouvrant la vignette.

## Nouveautes de 0.9.59

### 0.9.59 (correction)
- Le modele "Continuer avec ma voix" n'apparaissait pas dans Preferences > IA locale : PhilCut ne relisait le catalogue des modeles qu'une fois par jour. Il le relit maintenant aussitot apres une mise a jour de PhilCut, et quand une fonction demande un modele qu'il ne connait pas encore.
- Le bouton "Installer le modele..." des fenetres "Continuer avec ma voix" et "Separer voix, musique et bruits" lance directement le telechargement (progression dans la barre du bas) ; la fenetre se met a jour toute seule a la fin.

## Nouveautes de 0.9.58

### 0.9.58 (projets et rushes dans vos clouds, comme PhilPDF)
- Chaque compte a son role (Preferences > Comptes et synchro > "Role de chaque compte") : un pour les reglages et la session, un pour deposer et retrouver les projets (par exemple pCloud), un pour les rushes (gros fichiers). Le role de chaque compte est ecrit a cote de son nom dans la liste.
- Fichier > "Ouvrir un projet depuis un emplacement (cloud, NAS)..." (Ctrl+Maj+O) et "Enregistrer le projet vers un emplacement (cloud, NAS)..." : le compte des projets est propose d'abord, dans son dossier. Un projet ouvert depuis un compte y retourne a chaque Enregistrer (un nuage devant son nom). Si un autre poste l'a modifie entre-temps, PhilCut demande : remplacer, ou garder les deux.
- Projets recents du cloud sur l'Accueil et dans Fichier > Projets recents ; sur un autre poste avec le meme compte, double-clic : le projet est repris du cloud.
- Rushes : apres l'enregistrement, on peut aussi deposer les originaux sur le compte des rushes (jamais coche d'office). Sur un autre poste, "Medias introuvables sur ce poste" propose, rush par rush, "Telecharger la copie legere" ou "Telecharger l'original". Le compte des rushes n'est plus recu d'office : rien de lourd n'arrive sans clic.
- Fichier > "Importer des rushes depuis un emplacement (cloud, NAS)..." (plusieurs a la fois) et Outils > "Envoyer une video exportee vers un emplacement..." (aussi propose apres l'export).
- "Nouveau dossier" dans les fenetres Ouvrir / Enregistrer vers un emplacement.
- Guide "Retrouver mes projets et mes rushes sur un autre PC (cloud)".

## Nouveautes de 0.9.57

### 0.9.57 (continuer avec ma voix)
- Continuer avec ma voix : PhilCut fait dire une nouvelle phrase avec la voix d'un extrait de 5 a 15 secondes du film, pour continuer un commentaire ("Et maintenant, passons a autre chose...") sans tout reenregistrer. Clic droit sur le plan qui porte la voix > "Continuer avec cette voix...", Montage > Son, Fabrique IA > Musique, ou le bouton "Une phrase avec ma voix sur ce plan..." apres la pose d'un plan de liaison.
- L'extrait propose : les dernieres secondes de voix avant la ligne rouge (ou un fichier : un enregistrement de votre voix). "Isoler d'abord la voix" retire la musique derriere (si "Separer voix, musique et bruits" est installe).
- Uniquement votre voix ou celle d'une personne qui vous a donne son accord : case a cocher obligatoire qui engage l'auteur, jamais la voix d'une personne connue.
- Tout se fait sur ce poste, gratuitement : modele Chatterbox multilingue de Resemble AI (licence MIT, 17 langues proposees dont le francais, environ 1,6 Go a installer une fois dans Preferences > IA locale). Environ 4 secondes de calcul par seconde de voix sur un processeur ordinaire.
- La voix est posee sur la piste Voix, au meme niveau sonore que l'extrait ; le fichier porte la mention "voix fabriquee par IA". Un seul Annuler.
- Guide "Continuer un commentaire avec la meme voix" : faisable, avec "Montrez-moi".

## Nouveautes de 0.9.56

### 0.9.56 (plan de liaison intelligent)
- Plan de liaison : un plan qui part de la derniere image d'un rush et arrive a la premiere image du suivant, pour passer d'un lieu a l'autre sans coupe seche. Clic droit sur le premier plan > "Plan de liaison avec le plan suivant...", clic droit dans un vide > "Remplir ce vide par un plan de liaison...", Montage > Pistes et passage choisi, ou Fabrique IA > Video.
- La fenetre montre les deux images du raccord, mesure la lumiere, les couleurs et le mouvement de la camera, et propose des passages (mouvement continu, passage par la lumiere ou l'ombre, envolee, fondu des formes). "Analyser avec l'IA de ce poste" (gratuit) ou "avec l'IA cloud" (cout affiche avant) : l'IA regarde les deux images et propose trois passages. La consigne reste modifiable.
- Trois facons de fabriquer : transition 3D (gratuite, immediate) ; IA video de ce poste (part de l'image A, rejoint l'image B par un fondu) ; Gemini Omni (votre clef, prix maximal affiche et demande avant : part exactement de l'image A et arrive exactement sur l'image B). Pour une IA, case d'accord des personnes visibles obligatoire.
- On regarde le plan, on garde le morceau voulu, puis "Poser entre les deux plans" : il remplit le vide s'il y en a un, sinon la suite du film (plans, marqueurs, titres) se decale d'autant. Un seul Annuler revient en arriere.
- Guide "Lier deux rushes par un plan de passage" : faisable, avec "Montrez-moi".
- Garde-fou de plus : un contenu plus large que sa zone qui defile (coupe a droite sans prevenir) est detecte. Deux cas corriges : le volet Proposition et la colonne de la fenetre Vignette.

## Nouveautes de 0.9.55

### 0.9.55 (garde-fous, guides en ligne)
- Garde-fous automatiques : chaque regle de conception, et chaque incident passe, est verifie a chaque version (listes alphabetiques, rien de tronque, fenetres qui tiennent dans un ecran de 1024 x 768, reglages dans les Preferences, progression des taches, dossiers du systeme, aucun secret dans le code, jamais une erreur vide, aucune tache detruite en plein travail, guides qui ne citent que des menus existants, IA essayees en vrai, tout se defait d'un seul Annuler).
- 53 messages d'erreur qui pouvaient s'afficher vides disent maintenant au moins la nature de l'erreur. Trois autres taches de fond sont protegees contre le plantage de "Dites-le".
- La barre de lecture sous l'apercu passe a la ligne : PhilCut s'utilise des 1024 pixels de large (il en fallait 1113). La fenetre Vignette tient aussi.
- Guides "Comment faire..." : ils arrivent aussi par le catalogue en ligne, comme les Goodies (marques "Nouveau"). Premier guide livre ainsi : "Echanger ses rushes entre ses postes par pCloud".
- Sequence IA : sous le choix du moteur, ce que chacun garde du personnage (IA de ce poste : visage qui derive, levres immobiles ; Gemini : meme visage d'un plan a l'autre).

### 0.9.54 (pCloud direct)
- pCloud : connexion directe par l'application PhilFactory acceptee par pCloud (autorisation dans le navigateur, sans donner de mot de passe). Le WebDAV reste possible.

### 0.9.53 (separer voix, musique et bruits)
- Clic droit sur un plan (video ou son) > "Separer voix, musique et bruits..." ; aussi Fabrique IA > Musique pour un fichier. Trois choix tout faits : "Retirer la voix", "Garder la voix seule", "Les trois pistes". Calcul sur ce poste (gratuit, rien n'est envoye), avec sa progression ; on ecoute chaque piste ; "Poser dans le film" les pose sous le plan, a la place exacte, et coupe le son d'origine. Un seul Annuler revient en arriere.
- Les trois pistes ensemble redonnent exactement le son d'origine (rien ne se perd). Modele HT-Demucs (Meta, licence MIT, environ 170 Mo) a installer une fois : Preferences > IA locale. Verifie sur une vraie voix et une musique : voix retrouvee a 99 %, plus rapide que le temps reel sur un processeur ordinaire.
- La voix seule de la Fabrique musique utilise ce modele quand il est installe (meilleure et plus rapide).
- Guide "Retirer la voix d'une musique" : faisable, avec "Montrez-moi".

### 0.9.52 (guides pas a pas)
- Aide > "Comment faire... (guides pas a pas)" : des cas concrets (changer le fond, couper, faire parler des personnages, lier deux rushes, retirer la voix, suivre une personne, passer d'un rush a l'autre...), par ordre alphabetique, avec recherche. Chaque guide dit ce qui est faisable aujourd'hui, en partie, ou pas encore.
- Chaque etape a un bouton "Montrez-moi" : PhilCut ouvre lui-meme le bon menu en surlignant la bonne ligne, le menu du clic droit sur le plan, ou l'onglet du volet avec la bonne recherche. L'etape se coche toute seule quand c'est fait. La fenetre reste a cote du film, sans bloquer.
- Aussi depuis le bouton IA ("Comment faire..."), et en ecrivant une question dans Dites-le en clair ("comment retirer la voix ?").
- Sequence IA : avant de donner les images d'un personnage, l'auteur certifie l'accord de la personne (case a cocher qui l'engage).

### 0.9.51 (corrections apres les essais du 12/11 au soir)
- Plantage corrige : dans "Dites-le en clair" avec l'IA locale, cliquer sur une autre action pendant que l'IA reflechissait encore faisait fermer PhilCut d'un coup (Windows : Qt6Core.dll, code 0xc0000409). Une tache relancee avant la fin de la precedente ne peut plus faire planter PhilCut, partout dans le logiciel. Dans Dites-le, les boutons d'actions attendent la reponse, et seule la derniere demande compte.
- Timeline : le clic droit sur un endroit vide ne faisait rien (erreur). Il ouvre de nouveau son menu, et sur un vide entre deux plans propose "Refermer ce vide : recoller les plans" (annulable).
- Atelier IA non bloquant : on continue a travailler dans le film pendant le calcul. Le fermer pendant un calcul le range seulement ; "Afficher l'Atelier" dans la barre du bas le rouvre.
- Une erreur sans texte dit au moins sa nature, et son detail va au journal des plantages et erreurs.
- Tri des rushes : tremble mesure comme un stabilisateur (points suivis), la marche qui secoue est reperee ; le message nomme le rush et la raison ; le plan dans la timeline affiche aussi "⚠" et le probleme ; au survol de la vignette, une ligne "Mesures" donne les chiffres. La barre de progression vide ne reste plus affichee a cote des messages.

### 0.9.50 (plusieurs chaines YouTube, effets sur une image d'exemple)
- Publier : plusieurs chaines YouTube reliees. Liste "Chaine", bouton "Ajouter une chaine..." (le navigateur demande quel compte ou quelle chaine de marque), "Delier" ne delie que la chaine choisie. La confirmation rappelle la chaine qui recoit la video. Une chaine deja reliee est reprise telle quelle.
- Journal des plantages : Outils > Journal des plantages et erreurs. PhilCut y note les erreurs (avec le detail technique) et, en cas de plantage brutal, l'endroit ou il s'est arrete. Rien n'est envoye : c'est a copier pour me le transmettre. La fenetre de recuperation apres plantage propose de l'ouvrir.
- Volet Effets : sans plan video dans la timeline, les vignettes montrent chaque effet sur un paysage d'exemple dessine par PhilCut (fabrique une fois sur ce poste). Des qu'un plan est pose, elles le montrent sur vos images.

### 0.9.49 (tri des rushes)
- Tri des rushes, calcule sur ce poste (sans IA, rien n'est envoye ni retire) : pastilles sur les vignettes des medias. D = doublon (meme fichier, ou memes images et meme duree), F = flou, T = tremble (un panoramique regulier n'est pas signale), S = son rate (sature, tres faible, vent probable), ... = silences (le tiers du rush, ou un blanc de plus de 5 s). Detail au survol ; "a revoir", "flou", "doublon"... dans la recherche des medias.
- Propose a la fin de chaque import (Preferences > Import > Tri des rushes : proposer, toujours, jamais), clic droit sur les medias > Trier, bouton IA > "Trier les rushes", ou "trie les rushes" dans Dites-le en clair.
- La barre du bas ne cache plus un message tout juste affiche (un seul minuteur).

### 0.9.48 (bouton IA, marqueurs)
- Bouton "IA" toujours visible a droite de la barre d'outils : il ouvre "Dites-le en clair", avec des actions d'un clic (par ordre alphabetique). Le plan est toujours montre, case par case, avant d'agir ; tout se defait d'un coup.
- Nouvelles actions : etalonnage de toute la sequence (auto, "memes couleurs partout comme le plan 2", "un peu plus chaude / lumineuse / contrastee"), ranger les rushes de la bibliotheque (date de prise de vue, nom, type, duree), poser des marqueurs (a chaque plan, sur les temps forts de la musique, a un instant, avec un nom).
- Marqueurs : touche M (Montage > Pistes et passage choisi > Poser un marqueur a la ligne rouge) ; fanion sur la regle, clic pour y revenir, clic droit pour le nommer ou le supprimer.

### 0.9.47 (Audionautix)
- Musique en ligne : nouvelle source "Audionautix : musiques libres de Jason Shaw". Licence Creative Commons BY 4.0 donnee par l'auteur : utilisable meme dans une video monetisee, a condition de citer "Music by audionautix.com". PhilCut lit le catalogue du site (garde une semaine), cherche par titre ou genre (jazz, piano, calm...), telecharge sans yt-dlp, garde le credit avec le fichier et l'ajoute a la description quand vous publiez. Les sources sont classees par ordre alphabetique.

### 0.9.46 (menus ranges, IA partagees entre logiciels PhilFactory)
- Menu Montage en cinq sous-menus : Image du plan, Montage automatique, Pistes et passage choisi (partie jaune), Son, Textes et habillage ; tout par ordre alphabetique ; "Monter par le texte" devient "Couper en supprimant des phrases (texte de ce qui est dit)" ; la partie jaune est expliquee.
- Menu "Fabrique IA" : le seul endroit ou l'on cree (Image, Logo intro et vignette, Musique, Video), par ordre alphabetique ; le clic droit sur l'apercu et le bouton Musique ouvrent le meme menu.
- IA locale partagee entre les logiciels PhilFactory : dossier commun "IA PhilFactory" choisi par vous ; les modeles deja telecharges y sont ranges (deplaces sur le meme disque, sinon copies et verifies) ; un modele deja telecharge par un autre logiciel (dossier commun, portable range a cote, donnees d'un autre logiciel Phil...) est repris sans retelechargement ; un modele encore utilise par un autre logiciel n'est jamais efface. Preferences > IA locale > "Dossier commun des IA PhilFactory...".

### 0.9.45
- Tampons video > Chercher en ligne (YouTube) : comme sur le site, la suite arrive quand on descend en bas de la liste, ou par "30 resultats de plus" ; la liste garde l'endroit ou vous etiez.

### 0.9.44 (retours du 11 novembre, fin de soiree)
- Fenetre de mise a jour comme PhilPDF : plus de bouton de reduction de Windows ; "Reduire" la range dans la barre du bas, la croix et Echap aussi tant que le telechargement continue.
- Recherche YouTube (tampons video, musique en ligne) : vos mots exacts, YouTube ne les corrige plus ("tonton flingur" reste "tonton flingur") ; toujours 30 resultats en tout (20 videos puis 10 Shorts, ou 30 videos, ou 30 Shorts).
- Fabrique musique : "Choisir un morceau..." propose un fichier ou la recherche en ligne (archives libres, YouTube Music, YouTube) ; voix de reference : un enregistrement, la voix seule d'un morceau de ce poste ou trouve en ligne (separee sur ce poste, experimental, modele "Voix seule d'un morceau" a installer), toujours seulement votre voix ou celle d'une personne d'accord.
- Atelier de logo : en tete du menu Logo, intro et vignette ; votre logo se pose dans la vignette (coin au choix).
- Vignette de la video (miniature YouTube) : nom et explication clairs, bouton principal "Utiliser comme vignette de la video", aussi dans Outils et dans Publier, ou elle est envoyee a YouTube avec la video (si la chaine est validee par telephone).

### 0.9.43 (retours d'ergonomie du 11 novembre)
- Menu Fabrique range en trois sous-menus, chacun avec une phrase d'explication : Video, Musique, Logo intro et vignette ; noms plus clairs ; une seule entree pour la Sequence IA ("Nouvelle histoire..." est dans sa fenetre).
- Plan video a partir d'une phrase : l'IA de ce poste est proposee en premier (gratuite, 5 s au plus), puis Gemini, puis Google Flow ; le plan calcule se regarde avant d'etre integre.
- Sequence IA : texte plus grand, l'essentiel en gras ; video par ce poste d'abord, Gemini ensuite, Flow en dernier.
- Atelier IA : effets par ordre alphabetique, noms longs a la ligne (plus de defilement horizontal).
- pCloud par WebDAV (adresse e-mail et mot de passe, dans le coffre du systeme) : sans application a declarer chez pCloud. Envois et receptions WebDAV en flux (gros rushes).
- Menu Aide : "Guide de test de la premiere version" retire.

### 0.9.42
- pCloud en direct : autorisation dans le navigateur (aucun mot de passe donne a PhilCut), envoi des gros fichiers en flux.
- kDrive d'Infomaniak par son API : adresse ou numero du kDrive et jeton d'API (range dans le coffre du systeme), envoi par morceaux des gros fichiers.
- Preferences > Comptes et synchro > Projets entre vos appareils : choix du compte qui recoit les copies legeres des rushes (par exemple pCloud, et Google Drive pour les reglages) et du dossier d'echange des rushes sur ce compte (bouton "Choisir..."), le meme pour tous vos postes.

### 0.9.41
- Mise a jour et relance (theme, langue) : PhilCut se ferme proprement avant l'installation (memes questions qu'a la fermeture, arret des taches et du son), l'installation attend qu'il soit ferme puis le relance. Windows ne signale plus de "plantage" de PhilCut.exe au redemarrage.

### 0.9.40 (retours des essais du 9 novembre)
- Aucune fenetre ne depasse plus l'ecran, meme quand elle grandit apres coup (apercu d'un resultat, liste qui s'allonge) : son contenu defile.
- Plan video IA (Gemini, Kling...) : range dans Videos > PhilCut > Plans IA, avec un bouton "Ouvrir le dossier" ; pendant l'attente, le temps ecoule et une explication (le service ne donne pas son avancement) ; ses reglages sont gardes : clic droit > "Reprendre la creation" rouvre la Fabrique remplie. Meme chose pour un plan recu de Flow.
- Nouveau modele "Gemini Omni 1.2 Flash 720p" (avec repli automatique sur la 1.1 si votre clef n'y a pas encore acces).
- Aide Flow refaite d'apres notre essai : reglages a choisir, 50 credits par jour, Veo 3.1 Lite (10 credits pour 8 s), file d'attente, telechargement.
- Musique en ligne : bouton "Mettre a jour yt-dlp" ; artiste, album, annee et duree des titres YouTube Music ; curseur pour aller au passage voulu, ce qui est lu est affiche ; "Pause" ne reste plus affiche en changeant de morceau ; la case "libre de droits" n'est jamais cochee d'office, et la licence d'archive.org est signalee comme annoncee par la personne qui a depose le fichier.
- Menu Fabrique : l'IA locale est presentee pour ce qu'elle fait (effet ou image animee a partir du film).

### 0.9.39
- Mise a jour : la fenetre se reduit (bouton "Reduire" ou bouton de reduction) ; le telechargement se suit dans la barre du bas, avec "Afficher" pour la rouvrir et "Installer et redemarrer" a la fin. Plus d'estimation fantaisiste du temps restant pendant les premieres secondes.

### 0.9.38
- Creations a refaire ou a calculer : les images retouchees, logos et repliques se refont aussi depuis la liste, sur ce poste (gratuit) ou avec Gemini (cout total annonce et confirme, "deja payee une fois" signale). L'image de depart est gardee avec la recette, la creation se refait donc sur un autre appareil.
- Fabrique musique : pour ameliorer la consigne et ecrire les paroles, Claude est propose en premier (le meilleur pour ecrire), puis Gemini, puis l'IA locale.

### 0.9.37
- Fabrique musique (menu Fabrique, ou bouton Musique) : une fiche musicale (style, ambiance, tempo, tonalite, mesure, instruments, deroule, epoque et son, voix, paroles) devient une consigne solide en anglais, visible avant de creer. 42 styles en 8 familles, dont Symphonie, Classique, Baroque, Opera, Piano romantique, Valse, Choeur sacre, Chant gregorien, Marche, et des styles d'epoque (annees 30, musette, rock'n'roll, disco, synthwave). Nouvelles voix : tenor lyrique, mezzo-soprano, choeur de moines.
- "Ameliorer avec l'IA" : l'IA (locale, ou cloud avec cout annonce) reecrit la fiche comme un producteur ; on relit et on modifie avant de creer.
- "S'inspirer d'un morceau" : le morceau est analyse sur le poste (tempo, tonalite, mesure, son, deroule ; genre et instruments si le moteur le permet) ; seul le style est garde, jamais la melodie, les paroles ni le nom. Un morceau declare libre de droits ou a vous peut aussi etre reorchestre dans le style choisi.
- Voix de reference : votre voix, ou celle d'une personne d'accord (declare). Jamais un chanteur ou une personne connue : son style est decrit ("a la maniere de").
- Musique en ligne : chercher, ecouter et telecharger le son d'un titre YouTube Music, d'une video YouTube, ou d'un enregistrement libre d'archive.org ; texte clair sur les droits (oeuvre et enregistrement), source gardee dans le fichier.
- Creations a refaire ou a calculer (menu Fabrique) : les creations IA demandees ailleurs ou dont le fichier manque ; proposees, jamais lancees seules ; une creation deja faite ici ou sur le Drive est reprise, jamais payee deux fois ; comparaison avant / apres.

### 0.9.36
- 44 elements animes, en 6 familles (bouton Goodies) : Reactions et emoji (coeur qui bat, coeurs qui s'envolent, etincelles, visages, pouce, flamme), Fleches et reperes (fleches qui se tracent, cercle et soulignement a la main, coche, croix, !, ?, cible, curseur qui clique, chevrons), Vlog et reseaux (point d'enregistrement, cloche, bulles, chargement, epingle de lieu, avion qui passe, horloge, loupe), Meteo et nature (soleil, nuage, pluie, eclair, flocon, arc-en-ciel), Fete (feu d'artifice, ballons, etoile filante, cadeau, explosion de BD), Formes (ondes, bulles, pastille). Dessins vectoriels : nets a toute taille, couleurs modifiables, identiques sur PC et (bientot) telephone. Le catalogue s'enrichit chaque mois sans reinstaller.
- Galerie des Goodies : l'element choisi s'anime a droite ; recherche, favoris, utilises recemment.
- Inspecteur d'un element : ses couleurs, son animation (en boucle, s'arrete a la fin, disparait a la fin), sa vitesse.
- Plan grise ("Introuvable ici") : double-clic ou clic droit > "Ou est ce fichier ?" pour le rattacher directement.

### 0.9.35
- 51 nouveaux effets, en 7 familles (Effets du plan) : Retro (8 mm, Super 8, sepia, delave, raye), VHS et camescope, RVB decale, Glitch, Lentille (vignette, lampe, flou du bord, fisheye), Ouvertures (cercle, rideau, losange, coeur...), Cinematique (bandes, teal & orange, noir et blanc, projecteur), Mouvement (flash, zoom pulse, secousse, tourbillon), Lumieres (neon, contours, etoiles, lucioles, poussiere, neige, confettis, fuites de lumiere). Ils sont calcules par la carte graphique ; sans carte graphique, une version simplifiee est utilisee. Le catalogue se met a jour tout seul depuis Internet.
- Le "Lueur" ne rend plus les noirs violets.
- Projets entre vos appareils : un projet retrouve ses videos tout seul sur un autre poste (meme dossier, Telechargements, Drive...). Fichier > "Medias introuvables sur ce poste..." : on indique ou est un fichier, les autres du meme dossier suivent. Un media absent reste a sa place, grise ("Introuvable ici") : rien n'est supprime.
- Si un projet a ete modifie sur un autre appareil, votre version est enregistree et l'autre gardee dans les sauvegardes automatiques.
- A l'enregistrement, PhilCut peut proposer une copie legere 720p des videos et deposer les creations IA sur le Drive (jamais d'office) : on monte ailleurs sans l'original, et une creation IA n'est pas payee deux fois.
- Fichier > "Espace PhilCut sur le Drive..." : liste ce qui prend de la place, cases pre-cochees pour ce qui ne sert plus, suppression apres votre clic.
- Preferences > Comptes et synchro : copie legere, depot des creations, delai de nettoyage, superpositions avec transparence (attention : mal lues par certains telephones Android).

### 0.9.34
- Montage > Atelier IA : l'entree video s'appelle "Video IA sur la partie en jaune (animer l'image, dessin anime, ralenti...)" et "Sequence IA..." y est aussi, en plus du menu Fabrique.

### 0.9.33
- Sequence IA (Fabrique > "Sequence IA...") : une petite histoire devient plusieurs plans qui se suivent. L'IA (de ce poste ou cloud) propose les personnages, les lieux, les plans avec leur cadrage et des repliques ; chaque personnage garde la meme description d'un plan a l'autre, peut avoir un style "a la maniere de" (allure et jeu, jamais le visage) et des images de reference (personnes d'accord, lieux). Pour chaque plan : consigne detaillee en anglais (sans aucun nom), "Ameliorer" par l'IA, image de depart choisie ou composee (Gemini reunit personnages et lieu). Video par l'IA de ce poste, un generateur cloud avec votre clef (prix annonce), ou Google Flow pas a pas (consigne copiee, dossier des images de reference ouvert, video telechargee rattachee au plan). On regarde chaque plan, on le refait si besoin, puis "Monter la sequence" pose les plans, les repliques (dites avec la maniere de parler de chacun : froid pour un style Delon, gentleman pour un style Templar...) et une musique.
- Fabrique > Plan genere par IA : "a la maniere de ..." dans le sujet est transpose automatiquement (le nom n'est jamais envoye) ; bouton "Style a la maniere de..." ; consigne traduite en anglais.
- Nouveaux styles : Simon Templar, Roger Moore, Cary Grant ; maniere de parler "Gentleman britannique".
- Vignette composee, zone verte : ecrire OK ou NON apres chaque element (ou les boutons "Fait" / "Pas fait") ; la ligne "Pastilles" montre tout de suite ce que PhilCut a compris.

### 0.9.32
- Zones floutees (visage, plaque, ecran) : s'il y a une partie jaune, la zone tracee la couvre exactement ; le suivi part de l'image ou la zone a ete tracee, en avant et en arriere.
- Corriger le suivi : arreter la ou la zone decroche et la glisser a sa place (ou tirer un coin) ; la correction vaut a cet instant et s'estompe sur 0,6 s autour. Maj + glisser deplace toute la trajectoire. Explication dans l'Inspecteur.
- Google Flow : la Fabrique explique pas a pas ce que fait PhilCut et ce qu'il faut faire dans Flow ; l'attente du clip telecharge se voit dans la barre du bas (etape, temps ecoule, Arreter) ; le clip recu s'affiche d'abord en apercu : inserer a la ligne rouge, garder dans les medias ou jeter.
- Fabrique > "Mes plans IA deja fabriques (dossier)..." ouvre le dossier ou sont gardes les plans generes (Gemini, Kling...) et les logos, meme s'ils ne sont plus dans un projet.

### 0.9.31
- Goodies, titres, logos, tampons sur la piste du haut : on raccourcit ou allonge a la souris en tirant le bord gauche ou droit (la duree s'affiche pendant le geste).
- Modeles de montage : "Monter avec ce modele" marche aussi quand les rushes viennent d'etre ajoutes depuis la fenetre des modeles.
- Etalonnage : explication du rideau jaune (glisser pour comparer avant / apres), curseur "Image du plan" pour choisir l'image a la souris, image retrouvee de facon plus sure (sinon un message l'explique).
- Montage : Ctrl + molette (ou molette sur le nom des pistes) monte et descend dans les pistes ; ascenseurs plus larges et bien visibles.
- Menu Musique : icones accordees au reste du menu.
- Musiques : les numeros de piste ne collent plus au nom de l'artiste ("17 Queen" devient "Queen").
- Ecriture des paroles, transposition de style, replique : barre d'attente avec le temps ecoule et un bouton Arreter.
- Musique IA : temps restant, et explication quand la barre est a 100 % mais que le moteur finit le fichier. "Essayer la voix" fait 15 s pour l'ecouter avant. Onze voix de plus (crooner, rauque, soul, douce, folk, lyrique, grave, chanson, country, electro, gospel).
- Bouton "Style a la maniere de..." dans les creations : on choisit un chanteur, un acteur, un film dans une liste avec la description du style.
- "Ajouter aux medias seulement" devient "Garder dans les medias (sans poser)", avec une explication sur chaque choix.
- Transitions : leur nom est sur sa propre ligne, il ne chevauche plus le nom des plans.
- Synchro : cliquer sur "2 envoyes" montre ce qui a ete envoye et recu, avec une explication. Les reglages ne sont plus renvoyes chaque minute sans raison.
- Espace lit avec les effets quand il y en a devant la ligne rouge (option dans le clic droit de l'apercu).
- Journal des echanges et fenetre de reprise apres plantage : bouton Copier.
- Tampons : "Personnaliser (texte, duree)..." cree votre version d'un tampon.

### 0.9.30
- Presentation de photos : les images peuvent venir des videos du montage. "+ Derniere image du plan" ajoute la derniere image du plan a la ligne rouge (celui apres lequel la presentation est inseree : l'enchainement est parfait) ; "+ Images d'une video..." ouvre une planche d'images du plan (ou du plan selectionne) : on coche celles a garder, ou "Repartir sur tout le plan" en coche le nombre voulu. Les images retenues s'affichent dans une bande : glisser pour changer l'ordre, clic droit pour retirer.

### 0.9.29
- Presentation de photos animee : deux animations de plus, "Tourbillon" (la photo s'enroule en spirale et disparait au centre, la suivante en jaillit en tournoyant) et "Feuilles qui tombent" (les photos tombent comme des feuilles d'automne, en se balancant et en virevoltant, et se posent les unes sur les autres). Dix animations en tout.

### 0.9.28
- Etalonnage simple (clic droit sur un plan > "Etalonnage...", ou Montage > "Etalonnage du plan...", Ctrl+Maj+E) : l'image du plan a la ligne rouge avec un rideau avant / apres que l'on fait glisser ; trois roues de couleur (ombres, tons moyens, hautes lumieres) ; exposition, contraste, saturation, temperature, teinte. "Auto" retire une dominante et redonne du peps ; "Accorder sur ce plan" donne a un plan la lumiere et les couleurs d'un autre (deux cameras, deux heures de la journee) ; "Copier" sur les plans du meme rush ou sur tous. Meme rendu a l'apercu et a l'export ; Ctrl+Z revient.

### 0.9.27
- Presentation de photos animee (Montage > "Presentation de photos animee...") : une serie de photos devient un clip anime, dessine sur ce poste. Huit animations : lancer de cartes sur une table, explosion en particules (les fragments sont des morceaux de la photo, la suivante se reforme), puzzle qui s'assemble, pile de photos qui s'envole, mur de photos ou la camera plonge, carrousel 3D, eventail comme une main de cartes, polaroids sur une corde qui se balancent. La vignette de chaque animation bouge quand on la survole. Fond floute, sombre, table en bois ou clair ; duree par photo ; ordre de prise de vue. On regarde avant de poser ; "Ranger dans ma bibliotheque".
- 4 modeles de montage a photos (lancer de cartes, explosion, mur de souvenirs, polaroids sur une corde) : la presentation devient le montage, avec la musique et le titre anime.
- Les modeles integres evoluent par le catalogue en ligne (nouvelles transitions ajoutees, autre animation de photos) et le catalogue peut ajouter des variantes de presentations (premieres : "Confettis de photos", "Grand puzzle") ; le Diaporama passe a la pile qui s'envole.

### 0.9.26
- Nouveautes du catalogue (Aide > "Nouveautes du catalogue...", et bouton "Nouveautes..." dans la galerie des Goodies) : chaque mois, une veille automatique ajoute des Goodies, des modeles de montage, des styles "a la maniere de" et des modeles de tampons IA, sans reinstaller PhilCut. ✦ marque ce que vous n'avez pas encore vu (dans la liste, la galerie des Goodies et les modeles) ; "Verifier maintenant" interroge le catalogue et dit s'il y a du nouveau ; un double-clic ouvre l'endroit ou l'utiliser. Copie gardee pour les jours sans reseau.
- Premier envoi : packs de Goodies "Reactions" (coeur qui bat, pouce leve, etoile, eclair, point d'exclamation, bulle WOW) et "Meteo et nature" (soleil, nuage, pluie, flocon), animes ; 3 modeles de montage (recette de cuisine, avant/apres travaux, recap de l'annee) ; 9 styles (Top Gun, Le Grand Bleu, Les Bronzes, Fernandel, Jean Reno, Dalida, Claude Francois, Charles Trenet, Michel Legrand) ; 4 tampons IA (decollage d'avion, pause cafe, a suivre, flash meteo).
- Tout ce qui arrive est verifie par les tests avant publication (dessins sans script ni lien externe, transitions et sons existants, aucun nom dans les descriptions de style).

### 0.9.25
- Modeles de montage (Montage > "Modeles de montage...") : 10 modeles tout faits (Vlog voyage 30 s vertical, Vlog 2 min, Short dynamique 15 s, Vol en avion 1 min, Souvenirs de famille, Anniversaire, Bande-annonce cinema, Presentation d'un lieu, Annonce 20 s, Diaporama de photos). PhilCut analyse vos rushes sur ce poste et monte a la facon du modele : format, duree, rythme des coupes, transitions, look, titre anime, ecran de fin, musique du projet calee sur les temps forts. Tout reste modifiable ; Ctrl+Z revient au montage d'avant. Rien de payant, aucun filigrane.
- Exports en serie : dans la fenetre d'export, "Exporter aussi en" coche autant de formats que voulu (YouTube, 4K, Reels 9:16, carre, WhatsApp, ecran LED) : un fichier par format, d'un coup ; les plans qui suivent une personne la suivent dans chaque format, les autres passent en fond flou. Les formats coches sont retenus.

### 0.9.24
- Prolonger un plan trop court : clic droit sur un plan > "Prolonger ce plan (image tenue, ralenti ou IA)...". De 0,5 a 6 s, a la fin ou au debut, de trois facons : image tenue avec un lent zoom (instantane), ralenti de la derniere seconde avec images fondues, ou suite de la scene inventee par l'IA video locale. Le son du plan est prolonge (ambiance en fondu) ou silence. On regarde le resultat avant de le poser ; la suite du montage (plans, textes, Goodies, sous-titres) est decalee ; Ctrl+Z l'enleve.

### 0.9.23
- Monter par le texte (Montage > "Monter par le texte...", Ctrl+T) : les rushes sont transcrits sur ce poste (une seule fois, garde dans le projet) et le texte de ce qui est dit s'affiche dans l'ordre du montage. Selectionner des mots puis "Couper ce passage" (ou Suppr) coupe la video et recolle la suite ; "Garder seulement ce passage" ; un clic sur un mot y amene la ligne rouge ; pendant la lecture, le mot entendu est surligne en jaune ; recherche d'un mot.
- "Retirer les euh" (euh, hum, bah, ben isoles...) et "Retirer les silences de plus de 0,8 s" (reglable), avec leur nombre affiche avant de cliquer. La musique continue sous les coupes (au choix). Ctrl+Z annule.

### 0.9.22
- Sauvegarde automatique : chaque minute (reglable : 1, 2 ou 5 minutes, ou jamais), une copie de chaque projet modifie est faite a part, sans toucher a votre fichier ; les 5 dernieres versions sont gardees (reglable). La barre du bas l'indique discretement.
- Recuperation apres plantage : si PhilCut s'est mal ferme (plantage, coupure de courant, redemarrage de Windows), il propose au demarrage de recuperer chaque projet non enregistre ("Recuperer les projets coches", "Jeter", "Plus tard"). Le projet recupere garde son emplacement : "Enregistrer" ecrit au bon endroit.
- Fichier > "Revenir a une sauvegarde automatique..." : la liste des dernieres versions du projet ; un clic y revient, Ctrl+Z ramene l'etat actuel.
- Preferences > General > Sauvegarde automatique : intervalle, nombre de versions, "Ouvrir le dossier des sauvegardes".

### 0.9.21
- Replique dite dans un clip IA : la video donne le jeu, un moteur de voix a part donne le phrase, et les deux sont meles dans le meme clip. Atelier IA > un effet video > "Replique dite" : le texte, la maniere de parler (prise automatiquement du style de la phrase, ex. "joue comme Alain Delon" > froid et impassible, "a la John Wayne" > lent et trainant, "style Belmondo" > gouailleur ; ou au choix parmi 15 : bourru, nerveux, naif, detective de film noir, crooner, heros d'action, theatral, chuchote, conteur, bande-annonce...), et le moteur : voix locale (debit, pauses entre les phrases, expressivite, hauteur, grain) ou voix Gemini (joue vraiment la phrase d'apres la consigne de jeu ; prix affiche). "Ecouter la replique" avant de creer ; "Recrire la replique a sa maniere (IA)" change les tournures sans citer de replique de film ; "Refaire seulement la voix" garde le clip. Une replique plus longue que le clip tient la derniere image. Maniere de dire, jamais la voix d'une personne : aucun clonage.

### 0.9.20
- Styles "a la maniere de" dans l'Atelier IA : "une ballade chantee a la maniere de Sinatra, musique facon Liza Minnelli", "un cow-boy a la John Wayne, look Star Wars", "un gangster joue comme Alain Delon". Le nom est remplace par la description du style (grain et maniere de chanter, orchestre, epoque ; lumiere, pellicule, decors, costumes, attitude et maniere de parler de l'acteur). La fenetre montre la transposition sous la phrase ; le nom n'est jamais envoye au moteur. Environ 80 references connues hors ligne (chanteurs, groupes, compositeurs, acteurs, films, realisateurs) ; un nom inconnu se transpose par l'IA locale ou cloud, sur votre clic, et rejoint "Mes styles" (Preferences > Assistant et IA), modifiables et synchronises. Marche aussi pour l'image des tampons IA.
- Creations de l'IA : Preferences > Assistant et IA > "Ouvrir le dossier des creations", taille du dossier, "Nettoyer maintenant", et nettoyage automatique au choix (jamais, 30 jours, 90 jours, 1 an ; 90 jours par defaut) de ce qu'aucun projet recent ou ouvert n'utilise.

### 0.9.19
- Reprendre une creation IA : chaque musique, image ou clip cree garde sa "recette" (phrase, paroles, qui chante, langue, duree, force) a cote du fichier. Clic droit sur le plan dans la timeline (ou sur le media) > "Modifier la creation IA (phrase, paroles, duree)..." : l'Atelier IA se rouvre pre-rempli ; on change ce qu'on veut, on recree, on ecoute, puis "Remplacer le morceau d'origine" (meme place dans le film ; Annuler revient a l'ancienne version, qui reste dans les medias).
- Enregistrer une copie : "Enregistrer sous..." dans l'Atelier IA (musique, image, clip) et "Enregistrer une copie sous..." au clic droit d'un media, d'un plan de la timeline ou d'un tampon de la bibliotheque. Premiere fois dans le dossier Musique, Images ou Videos du systeme, ensuite le dernier dossier choisi. La recette IA suit la copie (et le rangement dans la bibliotheque).

### 0.9.18
- Musique IA avec paroles : qui chante (femme, homme, duo, choeur, enfant, rap), langue des paroles, paroles sur plusieurs lignes, et "Ecrire les paroles par l'IA" (locale ou cloud) a partir du theme et du debut que vous avez tape.
- "Ranger dans ma bibliotheque" : musiques et clips crees rejoignent la bibliotheque (celle des tampons : rangee, synchronisee).
- Tampons IA (Montage > Tampons video > Tampons IA) : 12 modeles preremplis (fusee cartoon, BOUM bande dessinee, soucoupe volante, robot, chat surpris, trophee, jackpot, eureka, hyperespace, dodo, "quelques heures plus tard", alerte) : image dessinee par l'IA (locale ou cloud), mouvement, texte qui claque, bruitages et phrase dite avec un style de voix (robot, aigue, grave, radio, echo). Tout est modifiable.
- Trajet : vraie carte OpenStreetMap (glisser, molette, double-clic pour poser un point), recherche d'aerodrome par code, nom ou ville, telechargement de tous les aerodromes du monde (OurAirports, libre), et "Mes points" gardes et synchronises.

### 0.9.17
- Medias du projet plus compacts, avec une vraie vignette : image du film, l'image elle-meme, et pour un son sa pochette (image integree au MP3, FLAC, M4A) ou sa forme d'onde dessinee, avec la duree et un badge "IA" pour ce que PhilCut a cree.
- Menu Fabrique : chaque entree dit ou elle travaille ("sur ce poste" ou "IA cloud") ; nouvelles entrees "Logo, intro ou miniature par IA locale" et "Plan ou effet video par IA locale".

### 0.9.16
- Atelier IA : une musique ou un clip cree n'est plus pose tout seul. On l'ecoute (ou le regarde) dans la fenetre, on garde le morceau voulu ("Debut ici", "Fin ici", fondus), puis "Poser sous la video", "Poser a la ligne rouge", "Ajouter aux medias seulement" ou "Recreer".
- Plusieurs pistes de musique : la piste M2 (et les suivantes) s'entend enfin a la lecture.

### 0.9.15
- Voix, Sous-titres, Musique, Cadrage, formes et modeles de logo : une vraie fenetre de choix (une ligne par choix, son explication, ✓ pour ce qui est deja en place) au lieu d'un petit menu sous la souris.
- Bruitages : 29 sons au lieu de 8 (whoosh inverse, montee, descente, boum, tic-tac, buzzer, validation, notification, laser, roulement de tambour, cymbale, gong, sonnette, battement de coeur, boing, machine a ecrire, sifflet, vent, pluie, glitch, caisse enregistreuse...), un clic pour ecouter, et "Plus de sons" ouvre la bibliotheque des tampons (vos sons, repliques, sons en ligne).

### 0.9.14
- YouTube : regarder et telecharger marchent a nouveau. YouTube oblige yt-dlp a utiliser Deno (petit programme libre, depot officiel) : PhilCut propose de l'installer (environ 45 Mo), aussi par "Mettre a jour yt-dlp".
- "Videos et Shorts" : les Shorts sont cherches a part (la recherche simple de YouTube n'en renvoie presque pas) et places a la fin ; toutes les vignettes ont la meme taille, le nombre annonce est celui affiche ("30 video(s) et 15 Short(s)").
- Choisir une image, une video, un son : la premiere fois le dossier du systeme (Images, Videos...), ensuite le dernier dossier utilise pour ce genre (Fabrique, Goodies, logo, rushes, tampons, sous-titres...).
- Volet Proposition : rien ne deborde quand on le retrecit (boutons et listes suivent sa largeur).
- Musique IA : le moteur Windows refait avec Visual C++ est en ligne (Reinstaller le moteur).

### 0.9.13 : test des modeles plus clair
- "Tester ce modele" efface tout de suite l'ancien resultat : "Test en cours..." avec sa barre d'avancement, puis le nouveau resultat (ou l'ancien remis si le test est arrete). Le cadre d'aide grandit avec son texte, les boutons restent a leur place.
- Tableau de bord, carte du trajet et manche a air ne sont plus dans le menu Montage ni dans le clic droit : ils sont dans les Goodies (bouton "Tableau de bord complet..." pour plusieurs instruments ensemble).
- Moteur de musique Windows : la fabrication avec Visual C++ est reparee (Visual Studio du serveur trouve automatiquement).

### 0.9.12 : musique IA reparee
- Le moteur de musique pour Windows avait ete fabrique avec le mauvais compilateur (MinGW) : il demandait libgomp-1.dll, libgcc_s_seh-1.dll, libstdc++-6.dll et libwinpthread-1.dll, absentes de Windows (code 3221225781). Il est refait avec Visual C++, sans aucune bibliotheque a installer. Preferences > IA locale > Musique > "Reinstaller le moteur".
- Chaque moteur Windows publie est desormais verifie : la fabrication echoue s'il demande une bibliotheque qui n'est ni livree ni dans Windows.

### 0.9.11 : agrandissement IA repare
- L'archive du moteur d'agrandissement (Real-ESRGAN) etait publiee sans ses modeles ("_wfopen models/realesrgan-x4plus.param failed") : elle est refaite avec ses modeles. Preferences > IA locale > Agrandissement IA > "Reinstaller le moteur" (ou decocher puis recocher) la telecharge.
- PhilCut verifie la presence du modele avant de lancer, et le diagnostic dit "Les modeles du moteur manquent" (ni la carte graphique ni le pilote ne sont en cause).

### 0.9.10 : la bonne solution, et la synchronisation des reglages
- Moteur d'IA qui ne demarre pas (code 3221225781) : PhilCut cherche lui-meme quelle bibliotheque manque et propose la seule bonne solution (Visual C++ de Microsoft, reinstaller le moteur, ou pilote Nvidia seulement si c'est son fichier qui manque).
- Outil a lancer a la main : outils/dll_manquantes.ps1 (PowerShell) liste les bibliotheques qui manquent a chaque moteur.
- Synchronisation avec un Drive en direct (Google Drive...), un NAS ou un FTP : elle est enfin faite. Au demarrage, comme PhilPDF, la fenetre "Synchronisation avec ..." montre ce qui arrive de vos autres postes ; ensuite, chaque minute et a la fermeture, les changements de ce poste partent sans rien demander ; la barre du bas dit ce qui a ete recu et envoye. Outils > "Synchroniser maintenant" refait l'echange complet.

### 0.9.9 : clarte
- IA locale en panne : la cause en clair et la solution en boutons (installer Visual C++ de Microsoft, passer sur le processeur, reinstaller le moteur, mettre a jour le pilote), dans Preferences > IA locale et dans l'Atelier IA. Musique et images : si la version carte graphique ne demarre pas, nouvel essai automatique sur le processeur. Agrandissement et ralenti : la carte dediee (Nvidia, AMD) est choisie toute seule sur un portable a deux cartes.
- Resultats des tests des modeles lisibles : une ligne verte ou rouge, les details replies.
- Tampons : fenetre "Ou mettre ce tampon ?" (debut, ligne rouge, partie en jaune, fin ; inserer, par-dessus, remplacer ; accelerer, ralentir ou couper ; format different du projet : fond flou, bandes, recadre, suivi de la personne).
- Bibliotheque des tampons rangee a votre idee (mon ordre par glisser, favoris, plus utilises...), qui suit sur vos autres postes. Nouvelle page Preferences > Tampons et extraits.
- Recherche YouTube : plus de resultats, avec vignettes, sur le YouTube de votre pays, sans traduction ; Shorts ; "Vouliez-vous dire ... ?" ; regarder la video dans PhilCut et choisir le morceau ; coller un lien (YouTube, Vimeo, fichier .mp4).
- Vignettes : chaque couleur expliquee avec un exemple ; chaque zone a son texte (pastilles, titre, etiquette de la fleche), lu aussi par l'IA.
- Mes musiques : classement par artiste et album corrige (etiquettes FLAC/OGG/M4A, artiste de l'album, ordre des pistes, plus de numeros pris pour un artiste), lecture des etiquettes plus rapide et visible.
- Menus : libelles courts avec l'explication au survol, "echanges radio" range dans Sous-titres, "tete de lecture" devient "ligne rouge".

### 0.9.8 : fiabilite
- Mise a jour : "Telecharger et installer" ouvre une fenetre qui montre le telechargement (Mo, vitesse, temps restant, Arreter), puis "Installer et redemarrer". Depuis une version 0.8.x, telecharger une fois la nouvelle version a la main.
- Fermeture : plus de plantage a l'arret (taches de fond encore vivantes) ; le son est arrete proprement avant de quitter ; l'attente des operations ne bloque plus la fenetre (3 s au plus en tout).
- Quitter avec des operations en cours : la liste de ce qui tourne (nom, pourcentage, etape), "Voir les operations", "Quitter quand meme" ou "Rester".
- Bibliotheque musicale : le dossier (disque reseau, NAS endormi) n'est plus touche a l'ouverture de la fenetre ; plus de gel.
- La fenetre ne depasse plus l'ecran a l'ouverture d'un projet ; la timeline peut retrecir davantage (petits ecrans).

### 0.9.7 : extraits de videos en ligne
- Tampons > Chercher en ligne > "Videos en ligne : YouTube et autres, par yt-dlp" : une adresse ou des mots, la liste des resultats (titre, chaine, duree, licence Creative Commons mise en avant), puis seul le morceau choisi (de ... a ...) est telecharge, video ou son seulement, et rangé dans la bibliotheque avec son credit.
- Ce qui est permis, clairement indique (70 ans apres la mort du dernier auteur en France et en Europe, licences libres, courte citation), avec une confirmation la premiere fois. yt-dlp est telecharge au premier usage depuis son depot officiel et se met a jour d'un clic.
- "Films du domaine public : Internet Archive" : recherche et morceau extrait sans telecharger tout le film.
- Preferences > IA : groupe "Extraits en ligne" (ajout automatique des telechargements, yt-dlp, ce qui est permis).
- ZoneSons retire.

### 0.9.6 : bibliotheque de sons et d'extraits
- Tampons > Chercher en ligne : Kaamelott (fspot) ; la recherche reste en francais sur ce site et sur Voicy (pas de traduction en anglais) ; pour Kaamelott, la replique tapee est copiee, a coller dans la recherche du site.
- Ce que vous telechargez depuis le site arrive tout seul dans votre bibliotheque : PhilCut guette le dossier Telechargements pendant 15 minutes (case "Ajouter tout seul ce que je telecharge").
- Ma bibliotheque : un clic sur un son l'ecoute (table de sons), bouton "Ecouter", "Raccourcir..." (garder seulement de ... a ..., avec ecoute avant).

### 0.9.5 : retirer le fond d'une image
- Une image sans transparence (JPG d'un logo sur fond blanc, photo d'un objet ou d'une personne) devient une copie PNG transparente, sur ce poste : bouton "Retirer le fond..." de la fenetre Goodie (propose tout seul quand on choisit un JPG), clic droit sur l'image dans les medias, ou sur son plan dans la timeline.
- Avant / apres sur damier, methode (automatique, fond uni, sujet d'une photo), tolerance, recadrage au sujet, interieur des lettres et des anneaux au choix. L'original est garde.

### 0.9.4 : timeline plus simple
- Un clic ou un glissement deplace toujours la tete de lecture rouge : plus de partie jaune creee par erreur.
- Partie jaune : double-clic sur la regle au debut, puis a la fin (fanion "Debut" entre les deux) ; ou boutons [ ] a cote de la tete rouge ; ses bords se tirent sur la regle pour l'ajuster.
- La molette zoome la timeline la ou est la souris (Maj + molette : defiler) ; un rappel "Zoom" anime en haut a gauche, clic dessus : tout voir.
- Le curseur et les bulles d'aide disent ce que fera le clic a chaque endroit de la regle.

### 0.9.3 : vignettes et images fixes composees
- Fabrique > "Vignette YouTube composee" (aussi au clic droit sur l'apercu et sur la regle de la timeline) : on prend une image du film et on entoure des zones a la souris. Rouge : ce qu'on veut montrer (objet ou personne du film, detoure, contour, effet loupe ou projecteur). Jaune : designer (fleche ou cercle). Bleu : le titre, ajuste tout seul. Vert : les elements precises (pastilles validees ou non). Blanc : zone a laisser libre.
- PhilCut dessine tout lui-meme d'apres un kit coherent (Punchy, Editorial, Documentaire, Tech, Aviation) et une palette tiree de l'image : pas d'aspect "fait par IA". Phrases pretes a l'emploi et modifiables ; l'IA locale ou cloud peut proposer le titre, les elements et le style.
- Avant / apres coupe en diagonale, apercu en taille telephone avec conseils de lisibilite, 3 variantes d'un clic.
- Resultat : miniature YouTube de l'export (integree au MP4 et JPG a cote), image enregistree, ou image fixe posee dans le film au-dessus de la video (duree au choix), que l'on rouvre par clic droit > "Modifier l'image composee".
- Preferences > IA locale > "Tester les modeles installes" (et "Tester" par modele) : un petit travail reel chronometre par modele, avec carte graphique ou processeur, progression et arret ; avertissement sur la qualite des images IA sans carte graphique dediee.

### 0.9.2
- Plus de sous-menu "Aviation" : tableau de bord, carte animee du trajet, indicateur de vent et sous-titres radio sont ranges avec les Goodies et les sous-titres, dans le menu Montage et au clic droit sur l'apercu.

### 0.9.1
- Fenetre d'un Goodie (double-clic) : apercu anime sur l'image du film, joue en boucle de son debut a sa fin ; chaque reglage (genre, style, position, taille, texte, valeurs) se voit tout de suite.

### 0.9.0
- Musique > "Mes musiques" s'ouvre dans une fenetre : recherche (titre, artiste, album, dossier), classement par dossier, album, artiste ou titre, groupes repliables, ecoute, double-clic pour poser sous la video. Fini le menu geant.
- Atelier IA : la phrase s'ecrit dans sa langue ; PhilCut la traduit en anglais avant de l'envoyer au moteur (images, video, musique) et montre le texte envoye. Sans traduction possible, il demande d'ecrire ces mots en anglais.
- Atelier IA : l'avancement se voit dans la fenetre (etape en cours, pourcentage, temps ecoule) ; en cas d'echec, message clair, journal du moteur et bouton Reessayer.
- Un clip plein cadre pose au-dessus du film (dessin anime IA, effet IA) se voit aussi en lecture normale, avec le son du passage, pas seulement a l'arret.
- Image creee par l'Atelier IA : "Poser au-dessus du film" sur la piste Video 2 (le film n'est plus coupe) ; "Inserer dans le film" reste au choix.
- Timeline plus grande : la barre entre l'apercu et la timeline est visible et descend bien plus haut (le volet de droite defile au lieu de bloquer la hauteur).
- Assistant de montage (Analyser et proposer) : le volet montre ce que fait la machine (lecture des rushes, demarrage du modele local ou envoi a l'IA cloud, verification), avec pourcentage, temps ecoule et bouton Arreter.
- Volet ouvert dans une fenetre plus grande (bouton agrandir) : plus de fenetre noire, le contenu s'affiche.

### 0.8.9
- Fenetre principale ouverte en plein ecran la premiere fois, puis a la taille et a la place de la derniere fois si elles tiennent dans l'ecran : la barre d'etat du bas (telechargements, taches) reste toujours visible.
- Proposition de mise a jour sur l'Accueil : les nouveautes de la version en quelques puces, au lieu des notes brutes.

### 0.8.8
- Telechargements de l'IA locale : une coupure (reseau, serveur, fichier incomplet) reprend toute seule la suite la ou elle s'etait arretee, jusqu'a 8 fois.
- Centre d'activite et fenetre des telechargements : bouton "Reprendre" sur un telechargement en erreur ou arrete ; il repart de ce qui est deja telecharge.

### 0.8.7
- Extraits de films : la recherche s'ouvre bien dans le navigateur par defaut.
- Traduction des recherches fiabilisee : seules la traduction automatique et les correspondances exactes sont gardees (fini « incroyable » -> « Business ») ; dictionnaire enrichi (incroyable, genial, c'est parti...).

### 0.8.6
- Bouton Musique : plus de gel avec un gros dossier de musiques (ou sur un NAS) ; le menu s'ouvre tout de suite, titres, albums et artistes sont lus en arriere-plan.
- Fenetre Effets : la zone Reglages explique quoi faire tant qu'aucun effet n'est pose, et indique quand un effet n'a pas de reglage.

### 0.8.5
- Preferences > IA : clefs Pixabay et Pexels (avec bouton "Creer ma clef"), dans le coffre du systeme.
- Tous les champs de mot de passe, phrase secrete ou clef ont un oeil pour afficher ce qui est tape ; l'indice de la phrase secrete passe au-dessus.
- Importer des rushes et "Rushes -> projet" s'ouvrent dans le dossier Videos du systeme, puis le dernier dossier utilise.
- La regle des temps explique comment choisir une partie en jaune (bulle d'aide).

### 0.8.4 : ecran de lancement, mise a jour reparee
- Ecran de lancement : logo, version, ce que PhilCut est en train de charger et barre de progression, jusqu'a l'ouverture de la fenetre.
- Mise a jour automatique reparee (erreur "takes 1 positional argument but 2 were given" au telechargement) ; la progression affiche les Mo recus. Depuis une version 0.4.x a 0.8.3, telecharger une fois la nouvelle version a la main.

### 0.8.3 : repliques et sons de films
- Tampons video > Chercher en ligne : repliques et sons de films sur Voicy, Movie-sounds.org, MovieSoundClips, WavSource, Sample Focus et QuoDB (recherche ouverte dans le navigateur, son telecharge par vous puis importe).
- Tampons sonores : un son (mp3, wav...) importe dans la bibliotheque se pose a la tete de lecture sur une piste de son libre, sans decaler le film.

### 0.8.2 : extraits de films, recherches traduites
- Tampons video > Chercher en ligne : extraits de films et de series sur clip.cafe, Yarn et PlayPhrase.me (recherche ouverte dans le navigateur, extrait telecharge par vous puis "Importer le clip telecharge" ; avertissement sur le droit d'auteur).
- On tape dans sa langue : PhilCut traduit en anglais les recherches de tampons (Wikimedia Commons, Pixabay, Pexels, extraits) et de musiques libres ; les mots sans traduction sont signales ("tapez en anglais").

### 0.8.1 : les clefs suivent sur vos autres postes
- Preferences > Comptes et synchro > "Synchroniser aussi les mots de passe et clefs" fonctionne : clefs IA, Pixabay, Pexels et mots de passe des comptes sont envoyes chiffres (phrase secrete choisie une fois) dans le dossier de synchronisation, et repris automatiquement sur les autres postes apres avoir donne la phrase une fois.

### 0.8.0 : langues, tampons video, Goodies dessines
- Anglais, allemand, espagnol et italien complets : tous les textes ajoutes depuis la 0.2 sont traduits (un test verifie qu'il n'en manque aucun).
- Montage > Tampons video : 12 tampons maison fabriques sur ce poste ("Quelques heures plus tard...", rembobinage VHS, tele qui s'eteint, bip de censure, tadaa, bravo, rate, amorce 3-2-1, idee, silence gene, fin...), vos propres clips, et des clips libres trouves sur Wikimedia Commons, Pixabay ou Pexels (cle gratuite dans le coffre du systeme) ; credit ajoute a la publication ; bibliotheque rangee dans le dossier de synchronisation.
- Goodies dessines et animes pour les packs Balade, Route, Fete, Maison et Commerce (montagne, sentier, profil, meteo, thermometre, compteur, compte a rebours, calendrier, ruban, panneau, etiquette de prix, pastille).
- Accueil : les projets ouverts sur vos autres postes apparaissent en gris ; double-clic pour les retrouver et les ouvrir ici.
- Catalogue d'effets en ligne rempli : 25 effets FFmpeg et 14 effets IA, mis a jour sans reinstaller.

## Nouveautes de 0.7.0

### 0.6 et 0.7 : IA creative sur ce poste (gratuite, rien n'est envoye)
- Montage > Atelier IA : image du film retouchee par une phrase (personnage 3D, anime, bande dessinee, aquarelle, peinture, croquis, neon, figurine, affiche), phrases modifiables et "mes effets".
- Logo, mascotte, embleme, fond d'intro et miniature YouTube par IA.
- Effets IA sur la partie en jaune : dessin anime (AnimeGANv3, ou OpenCV sans modele), flou d'arriere-plan, agrandissement Real-ESRGAN, ralenti fluide RIFE ; photo 3D ; transition 3D entre deux plans ; animer une image avec Wan 2.2 (experimental, carte graphique).
- Musique creee par IA selon un style (ACE-Step 1.5), a la duree du montage ; la Proposition l'utilise quand le modele est installe.
- Moteurs et modeles telecharges en cochant (Preferences > IA locale), mis a jour par la veille hebdomadaire.

### 0.5.2 : transitions automatiques
- Montage > Transitions automatiques : a chaque raccord, selon le mouvement de la camera, la ressemblance des images et les temps forts de la musique (styles Punchy, Clean, Cinema), liste cochable, annulable d'un coup.

### 0.5.1 : textes, transitions et logos modernes
- Outil Texte > Style moderne (dont deux "bas de l'ecran") ; huit transitions modernes ; gabarits de logo modernes.

### 0.5.0 : intros modernes et vignette du fichier
- Fabrique : dix intros en trois familles avec vignettes animees calculees avec votre texte ; fond "premieres images du film floutees" ; polices Poppins, Bebas Neue, Anton.
- Titre d'ouverture pose sur le film par l'assistant.
- Vignette du fichier choisie dans le film (integree au MP4 et JPG pour YouTube).
- Exemples et textes neutres partout.
