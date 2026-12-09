# Analyseur de presets d'encodage x264 / x265

Outil de bureau (Python + tkinter, **aucune dépendance externe**) qui analyse les paramètres d'encodage d'une vidéo à partir du MediaInfo ou du NFO, et répond à deux questions :

1. **Quel preset a été utilisé ?** (`ultrafast` → `placebo`) et l'encodage est-il au moins au niveau `medium` ?
2. **L'encodage vient-il d'un diffuseur / d'une plateforme VOD, ou d'un amateur / d'un groupe ?** (estimation, avec un niveau de confiance)

> ⚠️ L'outil donne une **aide à la décision**, pas une preuve. Le nom du preset n'est jamais écrit dans un fichier : il est **déduit** des paramètres. La décision finale reste humaine.

## Captures d'écran

![Analyse d'un encodage x265](docs/capture-1.png)

![Détail des paramètres et indices d'origine](docs/capture-2.png)

## Fonctionnalités

### 1) Preset et qualité

- Détecte l'encodeur et sa version (`Writing library`) : **x265** ou **x264**.
- Compare chaque paramètre au tableau officiel des presets de la version détectée :
  - x265 : tableaux **3.3 / 3.5** (identiques) et **4.1** ;
  - x264 : tableau unique valable du core **123 au core 164**.
- Les paramètres sont **pondérés** : `ref`, `bframes`, `b-adapt`, `me`, `subme`, `rd`, `trellis`… pèsent bien plus que `sao`, `signhide` ou `scenecut`.
- Verdict :
  - **ACCEPTÉ** : niveau `medium` ou supérieur ;
  - **À VÉRIFIER** : certains réglages sont sous le niveau `medium` ;
  - **REFUSÉ** : preset plus rapide que `medium` détecté avec une bonne correspondance, ou réglages nettement plus faibles que `medium`.
- Un profil personnalisé (valeurs mélangées de plusieurs presets) est signalé comme tel au lieu d'être forcé dans un preset.
- Si la version de l'encodeur n'est pas dans les tableaux, le plus proche est utilisé et signalé comme **approximatif**.

### 2) Origine de l'encodage

Estime si l'encodage provient d'un **diffuseur / plateforme** ou d'un **amateur / groupe**, avec une confiance **forte**, **faible** ou **indéterminée**, et affiche les indices décisifs.

- Les indices qui décrivent la **même chose** sont regroupés en familles plafonnées, pour ne pas gonfler artificiellement le score :

  | Famille | Exemples d'indices | Plafond |
  |---|---|---|
  | Profil streaming | ABR / CBR, VBV, `strict-cbr`, GOP fixe, `scenecut=0`, `repeat-headers`, GOP fermé | 2,0 |
  | Conformité diffusion | `hrd`, `aud`, `slices`, `nal_hrd`, `sliced_threads`, `intra_refresh` | 2,5 |
  | Conteneur / nommage | Matroska, mkvmerge, nom de release | 2,0 |
  | Valeurs par défaut | `keyint=250`, `no-hrd / no-aud`, réglages identiques à `medium` | 1,5 |

- « Diffuseur » n'est affiché qu'avec **au moins un indice fort** (bibliothèque commerciale, HRD, AUD, `sliced_threads`, entrelacé, `strict-cbr`).
- Un cluster de conformité diffusion seul (plafond 2,5) **ne suffit jamais** à afficher une confiance « forte ».
- Si le NFO ne contient **aucune ligne « Encoding settings »**, l'outil l'indique : flux natif probable (confiance faible).

## Installation

Prérequis : **Python 3.8+** avec **tkinter** (inclus avec Python sous Windows et macOS ; sous Linux : `sudo apt install python3-tk`).

```bash
git clone <url-du-depot>
cd <nom-du-depot>
python analyseur_presets.py
```

## Utilisation

1. Lancez `analyseur_presets.py`.
2. Collez dans le champ :
   - les lignes `Writing library` + `Encoding settings` de MediaInfo, **ou**
   - un NFO MediaInfo complet.
3. Cliquez sur **Analyser** (ou `Ctrl+Entrée`). Le bouton **Coller + analyser** lit directement le presse-papiers, et l'analyse se lance aussi automatiquement au collage.

Onglets de résultat :

- **Problèmes** : paramètres sous le niveau `medium`, classés par importance (critique / important / mineur) ;
- **Détail des paramètres** : valeur du fichier, valeur `medium`, valeur du preset détecté, poids ;
- **Indices d'origine** : chaque indice, son camp, sa force, sa famille ;
- **Infos extraites** : champs lus dans le NFO.

## Limites connues

- Le preset est **déduit** ; un profil très personnalisé peut ne correspondre à aucun preset.
- L'estimation diffuseur / amateur repose sur des **indices**, pas sur une preuve. Certains groupes encodent en ABR avec VBV et GOP fixe, comme un diffuseur.
- Les indices de conteneur (Matroska, mkvmerge, nom de release) décrivent **qui a mux le fichier**, pas qui l'a encodé : ils sont plafonnés pour limiter ce biais.
- L'encodeur AV1 (SVT-AV1) n'est pas pris en charge : ses paramètres ne sont généralement pas écrits dans le fichier.
- Les tableaux de presets suivent les versions listées plus haut ; toute autre version est traitée de façon approximative.

## Ajouter une version de x265

Les tableaux se trouvent dans la fonction `x265_table(ver)`. Pour ajouter une version, reportez les valeurs de la documentation officielle des presets de cette version, puis adaptez `x265_candidates(ver)` pour l'associer aux bonnes plages de versions.

## Contribuer

Les contributions sont les bienvenues : ouvrez une *issue* pour signaler un faux positif (en joignant le bloc `Encoding settings` concerné) ou proposez une *pull request*.

## Licence

À définir.