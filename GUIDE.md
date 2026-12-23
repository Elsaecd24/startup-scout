# Guide du projet Startup Scout

Ce guide est pour toi : installer, lancer, évaluer, mettre sur GitHub, comprendre chaque fichier,
et te préparer aux questions d'entretien. Le README (en anglais) est pour les recruteurs.

---

## 0. Ton projet en 30 secondes

Tu donnes le nom et le site d'une startup française. Des agents IA :

1. **lisent le site** en choisissant les pages utiles (équipe, presse, mentions légales…) ;
2. **identifient l'entité légale** (le numéro SIREN) dans le registre officiel des entreprises ;
3. **extraient des faits** (fondateurs, levée de fonds, produit…), chacun avec **la phrase exacte**
   du site qui le prouve ;
4. un **vérificateur** (du code, pas une IA) contrôle que chaque phrase est vraiment sur le site et
   recoupe avec le registre. Les faits non prouvés sont retirés ;
5. un agent **rédige une fiche investisseur** en français, avec les sources numérotées.

Puis une **évaluation** mesure, sur 30 startups, si l'architecture multi-agents fait mieux qu'un
agent unique : précision, faits inventés, coût, temps. C'est exactement ce que demande l'offre
Histia : systèmes multi-agents, orchestration d'outils, protocoles d'évaluation, arbitrages
coût / performance, collecte et structuration de l'information.

---

## 1. Installer (Windows)

1. **Dézippe le projet dans `C:\projets\startup-scout`** (crée le dossier `C:\projets`).
   Évite le Bureau et Documents : ils sont souvent synchronisés par OneDrive, ce qui casse
   l'environnement Python.
2. Fais un clic droit sur le dossier `startup-scout` → **Ouvrir avec Code**.
3. Dans VS Code, ouvre un terminal (menu **Terminal → New Terminal**) et tape :
   ```
   uv sync
   ```
   uv installe Python 3.12 si besoin et toutes les librairies dans un dossier `.venv`. Compte 1 à 3 minutes.
4. Vérifie que tout marche :
   ```
   uv run pytest
   ```
   Tu dois voir `19 passed`. Ces tests tournent sans internet et sans clé API : ils utilisent un faux
   site web, un faux registre et un faux modèle.
5. Crée ton fichier de clés :
   ```
   Copy-Item .env.example .env
   ```
   Ouvre `.env` dans VS Code et colle tes clés après les `=`, sans guillemets ni espaces :
   ```
   MISTRAL_API_KEY=ta_cle_mistral
   GEMINI_API_KEY=ta_cle_gemini
   ```
   ⚠️ Le fichier doit s'appeler exactement `.env`, pas `.env.txt`. Crée-le avec la commande
   ci-dessus plutôt qu'avec le Bloc-notes, qui ajoute `.txt` en cachant l'extension.

Si VS Code te propose de choisir un interpréteur Python, prends celui du dossier `.venv`.

---

## 2. Premier lancement

**Avec le modèle hors-ligne** (gratuit, sans clé), pour vérifier que la lecture du site et le
registre marchent depuis ton ordinateur :
```
uv run scout research "Pasqal" https://www.pasqal.com --model fake
```
Le modèle `fake` suit des règles simples : la fiche sera pauvre, c'est normal. Ce qui compte, c'est
de voir des pages lues et un SIREN trouvé dans le registre.

**Avec Mistral** (le vrai modèle) :
```
uv run scout research "Pasqal" https://www.pasqal.com
```
Compte 30 secondes à 1 minute : l'offre gratuite limite à environ une requête par seconde. La fiche
s'affiche et elle est enregistrée dans `results/` (`.md` = la fiche, `.json` = tout le détail).
Relance la même commande : elle est instantanée, car les réponses sont en cache.

**La démo web** :
```
uv run streamlit run app.py
```
Ton navigateur s'ouvre sur la démo. Pour l'arrêter : `Ctrl+C` dans le terminal.

Autres commandes utiles :
```
uv run scout models            # modèles disponibles et prix
uv run scout research "Dust" https://dust.tt --mode single     # stratégie agent unique
```

---

## 3. Mettre le projet sur GitHub

1. Dans VS Code, clique sur l'icône **Source Control** (les trois ronds reliés, barre de gauche).
2. Clique sur **Publish to GitHub**, puis connecte-toi à GitHub dans le navigateur si on te le demande.
3. Choisis **Public repository**.
4. **Vérifie que `.env` n'est PAS dans la liste des fichiers envoyés.** Il est exclu par
   `.gitignore`, mais regarde quand même : c'est ta clé.

Ensuite, à chaque modification : écris un message dans Source Control, clique sur **Commit**, puis
sur **Sync Changes**.

Bonus : l'onglet **Actions** de ton dépôt GitHub relance automatiquement les tests à chaque envoi
(c'est la « CI »). Une coche verte s'affiche sur le dépôt, c'est un bon signal pour un recruteur.

---

## 4. Construire le jeu d'évaluation

`data/startups.csv` contient 30 startups françaises (beaucoup de deeptech). Tu peux en retirer ou en
ajouter : des startups plus jeunes et moins connues (lauréats i-Lab, startups de Station F)
ressemblent davantage aux « pépites » que cherche Stolos.

Ensuite, indique pour chacune le bon SIREN et les fondateurs :
```
uv run scout label
```
Pour chaque startup, le programme affiche les entreprises trouvées dans le registre. Tape le numéro
de la bonne. En cas de doute, ouvre la page **mentions légales** du site, qui donne le numéro RCS
ou SIREN, ou cherche sur https://annuaire-entreprises.data.gouv.fr. Tape ensuite les noms des
fondateurs, séparés par `;`. Tu peux t'arrêter avec `q` et reprendre plus tard : c'est enregistré
au fur et à mesure dans `data/labels.csv`.

Compte 30 à 45 minutes pour 30 startups. C'est du vrai travail d'annotation, et tu pourras en parler
en entretien.

---

## 5. Lancer les évaluations

Lance les trois évaluations dans cet ordre :
```
uv run scout eval --mode multi
uv run scout eval --mode single
uv run scout eval --mode multi --model gemini-3.5-flash-lite
uv run scout compare
```
- Avec Mistral, compte environ 20 à 30 minutes par évaluation de 30 startups.
- Avec Gemini Flash-Lite, le quota gratuit est d'environ 500 appels par jour et 15 par minute. Une
  évaluation complète en consomme environ 250 : ça passe, mais n'en lance qu'une par jour.
- Pour un essai rapide, ajoute `--limit 5`.
- `scout compare` crée `runs/comparison.md`, le tableau à mettre dans le README.

Ouvre ensuite `runs/<date>_multi_mistral-small-latest/report.md` :
- en haut, les **métriques globales** ;
- en bas, l'**analyse d'erreurs** : mauvaise entité, faits retirés, sites illisibles. Lis-la
  attentivement. Choisis 3 erreurs intéressantes, comprends leur cause et écris-les dans la section
  « What I learned » du README. C'est la partie qui impressionnera le plus un CTO.

⚠️ **Sur le temps mesuré** : si tu relances une évaluation, les réponses viennent du cache et le temps
affiché tombe presque à zéro. Pour comparer des temps de réponse honnêtes, ajoute `--no-cache`
(ça consomme de vrais appels).

---

## 6. Finaliser le README (jour 3)

1. Remplace le tableau « Results » par celui de `runs/comparison.md`.
2. Écris 3 enseignements tirés de l'analyse d'erreurs, en une phrase chacun avec un chiffre. Par
   exemple : « Le registre seul se trompe sur X % des marques dont le nom légal est différent ; lire
   les mentions légales corrige Y cas ».
3. Ajoute une capture d'écran ou un GIF de la démo Streamlit (dossier `docs/`, puis la ligne
   `![demo](docs/demo.png)` en haut du README). Sur Windows, `Win + Maj + S` fait une capture.
4. Commit, puis Sync.

**Déployer la démo en ligne (facultatif)** : sur https://share.streamlit.io, connecte ton GitHub,
choisis le dépôt et `app.py`, puis ajoute tes clés dans « Secrets » sous la forme
`MISTRAL_API_KEY = "..."`. Attention : une démo publique consomme TON quota gratuit à chaque visite.
Une vidéo de 1 à 2 minutes (`Win + Alt + R` pour enregistrer l'écran) est souvent plus sûre.

---

## 7. Le code, fichier par fichier

| Fichier | Ce qu'il fait, simplement |
|---|---|
| `config.py` | Les réglages : la liste des modèles (Mistral, Gemini, fake), leur vitesse autorisée, leur prix, et le « budget » d'un agent (nombre de pages, de tours…). |
| `fetch.py` | Télécharge les pages web poliment : respecte robots.txt, attend entre deux requêtes, garde tout en cache, transforme le HTML en texte + liste de liens. |
| `registry.py` | Interroge le registre officiel des entreprises (gratuit, sans clé) et met la réponse en forme. |
| `signals.py` | Trouve les numéros SIREN dans les pages avec des expressions régulières, et les valide avec la formule de Luhn (tous les vrais SIREN la respectent). Récupère aussi l'activité GitHub. |
| `schemas.py` | Les « formulaires » que le modèle doit remplir (sortie structurée). Le plus important : `Claim` = valeur + URL + phrase exacte qui le prouve. |
| `prompts.py` | Toutes les instructions données au modèle, au même endroit. |
| `tools.py` | Les outils que les agents peuvent appeler : `read_page`, `search_registry`, `get_company_by_siren`. |
| `agents.py` | Le cœur du projet : les graphes LangGraph (multi-agents et agent unique) et la boucle d'agent (ReAct). |
| `verify.py` | Le vérificateur, sans IA : il cherche chaque phrase-preuve dans le texte des pages, retire les faits non prouvés et recoupe avec le registre. |
| `llm.py` | Crée le modèle, avec un limiteur de vitesse par fournisseur, un cache, des relances en cas d'erreur 429 et le comptage des tokens. |
| `fake_llm.py` | Un faux modèle à base de règles, pour les tests et les essais sans clé. |
| `research.py` | La fonction principale : `research(nom, site, modèle, mode)`. |
| `evaluate.py` | L'annotation, les métriques, les rapports et la comparaison. |
| `cli.py` | Les commandes `scout ...`. |
| `mcp_server.py` | Expose le projet comme outils MCP. |
| `app.py` | La démo Streamlit. |
| `tests/` | Les tests : faux site « Quantix », faux registre, et une simulation de l'API Mistral qui vérifie qu'on respecte ses règles. |

---

## 8. Les notions à maîtriser, expliquées simplement

**Agent** : un modèle de langage qui peut décider d'appeler des outils (lire une page, interroger le
registre), voir le résultat, puis décider de la suite. La différence avec un simple appel au modèle :
c'est le modèle qui choisit les actions.

**Outil (tool / function calling)** : une fonction Python décrite au modèle (nom, description,
paramètres). Le modèle répond « appelle `search_registry` avec `query="Pasqal"` », le code exécute la
fonction et renvoie le résultat au modèle.

**Boucle ReAct** : réfléchir → agir (appeler un outil) → observer le résultat → recommencer, jusqu'à
ce que l'agent réponde sans outil. Dans `agents.py`, c'est `react_agent()`. On plafonne le nombre de
tours (`max_steps`) pour qu'un agent ne tourne jamais en rond indéfiniment.

**LangGraph** : une librairie pour décrire un programme d'agents comme un graphe.
- **State** : le dossier partagé que les étapes remplissent (`ScoutState`).
- **Nodes** : les étapes (une fonction chacune).
- **Edges** : l'ordre des étapes. Deux flèches qui partent du même nœud font tourner deux branches
  **en parallèle**. Une flèche qui part de deux nœuds attend que les deux soient finis.
- **Conditional edges** : un choix de chemin. Dans la boucle ReAct, « s'il y a un appel d'outil, on va
  vers les outils, sinon on s'arrête » (`tools_condition`).
- Le champ `log` a un **reducer** (`operator.add`) : deux branches parallèles peuvent y écrire en même
  temps sans s'écraser.

**Multi-agents vs agent unique** : en multi-agents, chaque agent a une seule mission et des consignes
précises, ce qui est plus fiable avec un petit modèle, et deux branches tournent en parallèle. Mais
c'est plus de code et parfois plus d'appels. L'agent unique est plus simple et plus flexible, mais
il peut se disperser. **On ne suppose pas, on mesure** : c'est le rôle de l'évaluation.

**Sortie structurée** : on force le modèle à répondre en remplissant un schéma (classes Pydantic dans
`schemas.py`) plutôt qu'en texte libre. Le code peut alors utiliser la réponse sans l'analyser.

**Hallucination et grounding** : un modèle peut inventer un fait qui « sonne juste ». Le grounding
(ancrage) consiste à exiger une preuve. Ici, la phrase exacte doit se retrouver dans le texte de la
page. La comparaison tolère de petites différences (accents, apostrophes) grâce à une mesure de
similarité (`rapidfuzz`, seuil de 90/100).

**Résolution d'entité** : relier une marque (« Qonto ») à la bonne entité légale, dont le nom peut
être différent (« OLINDA » pour Qonto). C'est un vrai problème métier chez Histia : une base de
startups doit savoir à quelle société correspond chaque fiche.

**Limitation de débit (rate limiting)** : les offres gratuites limitent le nombre d'appels par
seconde. `InMemoryRateLimiter` fait attendre les appels. Il est **partagé par fournisseur** : deux
agents en parallèle ne dépassent pas la limite à eux deux.

**Retry et backoff exponentiel** : si l'API répond 429 (« trop de requêtes »), on attend 4 s, puis
8 s, puis 16 s… avant de réessayer.

**Cache** : chaque réponse du modèle est stockée (fichier SQLite dans `.cache/`). La même question
posée au même modèle → réponse instantanée et gratuite. Les pages web sont aussi en cache : deux
stratégies évaluées lisent exactement le même « instantané » du web, la comparaison est équitable.

**Tokens et coût** : le modèle lit et écrit des morceaux de mots (tokens). Le prix se compte par
million de tokens en entrée et en sortie. On l'estime au tarif payant, même si ton offre est gratuite,
pour pouvoir parler du coût d'un passage à l'échelle.

**Précision / rappel (fondateurs)** : la précision, c'est la part des fondateurs trouvés qui sont
corrects (est-ce qu'on invente ?). Le rappel, c'est la part des vrais fondateurs retrouvés (est-ce
qu'on en oublie ?).

**MCP (Model Context Protocol)** : un standard pour brancher des outils sur n'importe quel assistant
IA. Ton `mcp_server.py` permet à Claude Desktop, par exemple, d'appeler ton agent. Histia publie
elle-même un plugin qui expose Stolos de cette façon : tu parles leur langage.

**Différence avec le RAG** : le RAG cherche des passages dans une base de documents indexée (avec des
embeddings) pour répondre à une question. Ici, l'agent **va chercher** l'information en direct
(navigation + registre). Une évolution naturelle : indexer les fiches produites pour faire du RAG
dessus (« quelles startups de photonique ont levé en 2024 ? »).

**Température 0** : on demande au modèle d'être le plus déterministe possible, ce qui est utile pour
l'extraction et l'évaluation.

---

## 9. Questions d'entretien probables (et comment y répondre)

**« Présente ton projet en une minute. »**
> « J'ai construit un système multi-agents avec LangGraph qui produit une fiche investisseur sur une
> startup française à partir de son site. Trois agents spécialisés lisent le site, identifient
> l'entité légale dans le registre officiel et extraient les faits, chacun avec sa phrase-preuve. Un
> vérificateur sans IA retire tout fait non prouvé. J'ai comparé cette architecture à un agent unique
> sur 30 startups annotées à la main : [tes chiffres]. Le tout tourne avec Mistral sur l'offre
> gratuite, grâce à un cache, un limiteur de débit et des relances. Il est exposé en serveur MCP et
> en démo Streamlit. »

**« Pourquoi du multi-agents ? »** Donne tes chiffres, et sois honnête s'ils sont partagés : « Le
multi-agents trouve plus souvent la bonne entité grâce aux mentions légales, mais l'agent unique
coûte X appels de moins. Le choix dépend de ce qu'on optimise. » Un CTO apprécie qu'on n'affirme
pas sans mesurer.

**« Comment évites-tu les hallucinations ? »** Phrase-preuve obligatoire + vérification par du code
+ recoupement avec une source officielle (le registre). Et on mesure le taux de faits retirés.

**« Comment évalues-tu un agent ? »** Avec deux types de métriques. Celles qui ont besoin
d'annotations : la bonne entité, les fondateurs. Celles qui n'en ont pas besoin : le taux de faits
prouvés, la couverture, la cohérence avec le registre, le coût et le temps. On compare sur le même
instantané du web (cache), puis on lit les erreurs une par une.

**« Pourquoi LangGraph plutôt qu'une boucle maison ? »** Un état partagé et typé, des branches
parallèles avec jonction, des boucles conditionnelles, et une structure qu'on peut afficher et
tester étape par étape. Même la boucle ReAct de chaque agent est un petit graphe LangGraph.

**« Comment gères-tu le coût et la latence ? »** Une partie du travail est faite par du code
(regex, registre, vérification), des budgets limitent les pages et les tours, le cache évite de
reposer les mêmes questions, deux branches tournent en parallèle, et on choisit le modèle selon la
tâche (petit modèle pour le tri des liens, plus gros pour l'extraction : une piste d'amélioration).

**« Comment passerais-tu à 100 000 startups ? »** Une file de tâches avec des workers, des appels
asynchrones, l'API batch des fournisseurs (moins chère), un rafraîchissement incrémental (ne relire
que les pages qui ont changé), un suivi du coût par fiche, des alertes sur le taux de faits retirés,
et une relecture humaine des cas à faible confiance.

**« Quelles sont les limites ? »** Les sites entièrement en JavaScript (il faudrait Playwright), le
site d'une entreprise est auto-promotionnel (il faudrait la presse, le BODACC, les brevets INPI,
les publications), les holdings et les marques multiples, et des données parfois anciennes.

**« Comment l'intégrerais-tu à Stolos ? »** En outil MCP pour leurs assistants, en enrichissement
automatique de leur base avec des faits sourcés, et en génération de mémos (leur plugin en génère
déjà). Le score de confiance et les alertes du vérificateur peuvent alimenter une file de relecture
humaine.

**« Tu as codé ça avec une IA ? »** Réponds franchement :
> « Oui, avec un assistant de code, comme beaucoup d'équipes aujourd'hui. Mes choix à moi : le
> problème, l'architecture, la méthode d'évaluation, l'annotation. J'ai fait tourner les évaluations,
> analysé les erreurs, et je peux expliquer et modifier chaque partie. »
Pour que ce soit vrai, fais au moins une modification toi-même avant l'entretien. Par exemple,
ajoute un champ au schéma (`business_model` existe déjà, ajoute « pays » ou « brevets ») et relance.

---

## 10. Ta ligne de CV (à compléter avec tes chiffres)

> **Startup Scout** — Système multi-agents (LangGraph, Mistral) qui produit des fiches investisseur
> sourcées sur des startups françaises. Vérification automatique des faits ([X] % de faits prouvés)
> et identification de l'entité légale via le registre officiel ([Y] % de SIREN corrects sur 30
> startups annotées). Comparaison multi-agents vs agent unique sur la précision, le coût et la
> latence. Serveur MCP, démo Streamlit, tests et CI. — github.com/[toi]/startup-scout

---

## 11. Dépannage

| Problème | Solution |
|---|---|
| `uv` n'est pas reconnu | Ferme et rouvre VS Code. Sinon, réinstalle uv (commande PowerShell du site d'Astral). |
| « l'exécution de scripts est désactivée » | Tape `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, réponds O, puis rouvre le terminal. |
| `MISTRAL_API_KEY is missing` | Le fichier `.env` n'existe pas, s'appelle `.env.txt`, ou la clé est mal collée. Refais l'étape 1.5. |
| Erreur 401 / Unauthorized | La clé est fausse ou a été supprimée : recrée-la dans la console Mistral. |
| Erreur 429 | Trop de requêtes : le programme réessaie tout seul. Si ça persiste, attends quelques minutes. |
| `Daily free quota reached` | Quota du jour épuisé (surtout avec Gemini) : attends demain ou change de modèle. |
| 0 ou 1 page lue | Site bloqué pour les robots, entièrement en JavaScript ou en panne. Note-le dans l'analyse d'erreurs, c'est une vraie limite. |
| Résultat bizarre après une modification des prompts | Le cache renvoie l'ancienne réponse si la question n'a pas changé : supprime le dossier `.cache` ou ajoute `--no-cache`. |
| Erreurs étranges de fichiers | Le projet est dans OneDrive : déplace-le dans `C:\projets`. |

---

## 12. Pendant que tu attends les réponses (prochaines étapes)

1. **Docker** : un `Dockerfile` pour lancer la démo partout.
2. **Langfuse** : tracer chaque appel du modèle pour voir où il se trompe (l'observabilité).
3. **Un petit modèle pour le tri des liens, un plus gros pour l'extraction** : mesure le gain.
4. **Plus de sources** : la presse, le BODACC (annonces légales : augmentations de capital, procédures collectives), les brevets INPI.
5. **Un juge LLM** pour noter la qualité des mémos, calibré sur 10 notes que tu donnes toi-même.
