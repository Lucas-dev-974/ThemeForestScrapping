# ThemeForest Scraper

Un outil de scraping robuste et professionnel pour extraire des données depuis ThemeForest, avec gestion d'erreurs avancée, logging détaillé et traitement en deux étapes.

## 📋 Table des matières

- [Présentation](#présentation)
- [Fonctionnalités](#fonctionnalités)
- [Architecture](#architecture)
- [Installation](#installation)
- [Utilisation](#utilisation)
- [Structure du projet](#structure-du-projet)
- [Format des données](#format-des-données)
- [Gestion des erreurs](#gestion-des-erreurs)
- [Configuration](#configuration)
- [Dépendances](#dépendances)

## 🎯 Présentation

Ce projet permet de scraper automatiquement les données des thèmes et templates disponibles sur ThemeForest. Il est conçu pour contourner les protections Cloudflare et extraire de manière fiable les informations suivantes :

- **Étape 1** : Liste des items avec titre et lien depuis les pages de recherche
- **Étape 2** : Détails complets de chaque item (tags, description, liens de préview, listes structurées)

Le projet utilise une architecture modulaire avec deux scripts principaux qui peuvent être exécutés indépendamment ou en séquence.

## ✨ Fonctionnalités

### Scraping de base (`scrap_improved.py`)
- ✅ Scraping paginé automatique des pages de recherche ThemeForest
- ✅ Contournement de Cloudflare avec `cloudscraper`
- ✅ Détection automatique du nombre total de pages
- ✅ Gestion des retry avec backoff exponentiel
- ✅ Sauvegarde automatique avec fusion des données existantes
- ✅ Barre de progression avec `tqdm`
- ✅ Logging détaillé dans des fichiers horodatés
- ✅ Détection des doublons pour éviter les données redondantes
- ✅ Sauvegarde partielle en cas d'interruption

### Traitement des items (`process_items.py`)
- ✅ Extraction du titre H1 depuis chaque page d'item
- ✅ Récupération des tags associés
- ✅ Extraction du lien de préview
- ✅ Récupération des paragraphes de description
- ✅ Détection dynamique des listes structurées (h3, h4, h5, h6)
- ✅ Marquage automatique des items traités
- ✅ Reprise après interruption (traitement incrémental)
- ✅ Gestion des erreurs avec retry automatique

### Fonctionnalités transverses
- 🔄 Retry automatique en cas d'échec
- 📊 Logging complet avec horodatage
- 💾 Sauvegarde incrémentale des données
- ⚡ Délais configurables entre les requêtes
- 🛡️ Gestion robuste des erreurs HTTP (403, timeout, etc.)
- 📝 Documentation inline complète

## 🏗️ Architecture

Le projet suit une architecture orientée objet avec deux classes principales :

```
ThemeForestScraper (scrap_improved.py)
├── Scraping des pages de recherche
├── Extraction des titres et liens
└── Sauvegarde en JSON structuré

ItemProcessor (process_items.py)
├── Chargement du JSON généré
├── Traitement de chaque item
├── Extraction des détails complets
└── Mise à jour du JSON avec les nouvelles données
```

### Flux de données

```
1. scrap_improved.py
   └─> output/scrape_results.json (titre + lien)

2. process_items.py
   └─> output/scrape_results.json (enrichi avec détails)
```

## 🚀 Installation

### Prérequis

- Python 3.8 ou supérieur
- pip (gestionnaire de paquets Python)

### Étapes d'installation

1. **Cloner ou télécharger le projet**

```bash
cd ThemeForestScrapping
```

2. **Créer un environnement virtuel (recommandé)**

```bash
# Windows PowerShell
python -m venv venv
.\venv\Scripts\Activate.ps1

# Windows CMD
python -m venv venv
venv\Scripts\activate.bat

# Linux/Mac
python3 -m venv venv
source venv/bin/activate
```

3. **Installer les dépendances**

```bash
pip install -r requirements.txt
```

Les dépendances suivantes seront installées :
- `cloudscraper` : Contournement de Cloudflare
- `beautifulsoup4` : Parsing HTML
- `requests` : Requêtes HTTP
- `tqdm` : Barres de progression

## 📖 Utilisation

### Étape 1 : Scraping des pages de recherche

Exécutez le script principal pour scraper les pages de recherche :

```bash
python scrap_improved.py
```

**Configuration dans le script** (lignes 527-535) :
```python
config = {
    "base_url": "https://themeforest.net/search?sort=date",
    "start_page": 1,
    "delay_between_requests": 2.0,  # Délai entre requêtes (secondes)
    "max_retries": 3,
    "timeout": 30,
    "max_pages": 3  # None = toutes les pages, ou un nombre pour limiter
}
```

**Résultat** : Le fichier `output/scrape_results.json` est créé avec la liste des items (titre + lien).

### Étape 2 : Traitement des items

Une fois le scraping terminé, enrichissez les données avec les détails :

```bash
python process_items.py
```

**Configuration dans le script** (lignes 337-341) :
```python
json_file = "output/scrape_results.json"
delay = 2.0  # Délai entre chaque requête (secondes)
start_from = 0  # Index de départ (0 = depuis le début)
max_items = None  # None = tous les items, ou un nombre pour limiter
```

**Résultat** : Le fichier `output/scrape_results.json` est enrichi avec :
- Titre H1
- Tags
- Lien de préview
- Paragraphes de description
- Listes structurées (détectées dynamiquement)

### Reprendre après interruption

Les deux scripts gèrent automatiquement les interruptions :

- **scrap_improved.py** : Fusionne avec les données existantes, évite les doublons
- **process_items.py** : Ignore les items déjà traités (marqués avec `"treated": true`)

Pour reprendre le traitement à partir d'un index spécifique :
```python
start_from = 50  # Reprendre à partir de l'item 50
```

## 📁 Structure du projet

```
ThemeForestScrapping/
├── scrap_improved.py          # Script principal de scraping
├── process_items.py            # Script de traitement des items
├── requirements.txt            # Dépendances Python
├── README.md                   # Documentation (ce fichier)
│
├── output/                     # Résultats du scraping
│   ├── scrape_results.json    # Données scrapées (enrichies)
│   └── scrape_heading.json    # Fichier de métadonnées
│
├── logs/                       # Logs d'exécution
│   └── scraper_YYYYMMDD_HHMMSS.log
│
├── error_logs/                 # Logs d'erreurs détaillés
│   └── YYYY-MM-DD_HH-MM-SS/
│       ├── error.log
│       ├── page.html
│       └── screenshot.png
│
└── venv/                       # Environnement virtuel Python
```

## 📊 Format des données

### Structure JSON générée

```json
{
  "metadata": {
    "scraped_at": "2025-11-26T08:21:07.422051",
    "total_items": 90,
    "base_url": "https://themeforest.net/search?sort=date",
    "start_page": 1,
    "total_pages": 60,
    "last_update": "2025-11-26T08:21:07.422051",
    "new_items_added": 5
  },
  "items": [
    {
      "title": "Nom du thème",
      "link": "https://themeforest.net/item/...",
      "tags": ["tag1", "tag2", "tag3"],
      "preview_link": "https://preview.themeforest.net/...",
      "paragraphs": [
        "Description paragraphe 1",
        "Description paragraphe 2"
      ],
      "Overview": ["Point 1", "Point 2"],
      "Technical Excellence": ["Point 1", "Point 2"],
      "treated": true
    }
  ]
}
```

### Champs des items

| Champ | Type | Description |
|-------|------|-------------|
| `title` | string | Titre de l'item (depuis la page de recherche) |
| `link` | string | URL complète vers la page de l'item |
| `tags` | array | Liste des tags associés |
| `preview_link` | string | Lien vers la préview live |
| `paragraphs` | array | Paragraphes de description (exclut les notes) |
| `[h3_title]` | array | Listes dynamiques détectées (clé = titre h3/h4/h5/h6) |
| `treated` | boolean | Indique si l'item a été traité |

## 🛡️ Gestion des erreurs

### Erreurs HTTP

- **403 Forbidden** : Cloudflare bloque la requête
  - Solution : Retry automatique avec backoff exponentiel
  - Le scraper attend 5s, 10s, 15s entre les tentatives

- **Timeout** : Requête trop longue
  - Solution : Timeout configurable (défaut : 30s)
  - Retry automatique

- **Autres erreurs** : Loggées et retry automatique

### Sauvegarde en cas d'interruption

Les deux scripts sauvegardent automatiquement les données en cas de :
- Interruption utilisateur (Ctrl+C)
- Erreur fatale
- Échec de requête

### Logs d'erreurs

Les erreurs sont enregistrées dans :
- `logs/scraper_YYYYMMDD_HHMMSS.log` : Logs généraux
- Console : Affichage en temps réel

## ⚙️ Configuration

### Paramètres du scraper (`scrap_improved.py`)

```python
ThemeForestScraper(
    base_url="https://themeforest.net/search?sort=date",
    start_page=1,                    # Page de départ
    delay_between_requests=2.0,      # Délai entre requêtes (secondes)
    max_retries=3,                   # Nombre de tentatives
    timeout=30,                      # Timeout HTTP (secondes)
    output_dir="output",             # Répertoire de sortie
    log_dir="logs"                   # Répertoire des logs
)
```

### Paramètres du processeur (`process_items.py`)

```python
ItemProcessor(
    json_file_path="output/scrape_results.json",
    delay_between_requests=2.0,      # Délai entre requêtes (secondes)
    max_retries=3,                   # Nombre de tentatives
    timeout=30                       # Timeout HTTP (secondes)
)
```

### Recommandations

- **Délai entre requêtes** : Minimum 2 secondes pour éviter les blocages
- **Max retries** : 3 tentatives généralement suffisantes
- **Timeout** : 30 secondes adapté pour la plupart des cas
- **Max pages** : Limiter pour les tests (ex: 3-5 pages)

## 📦 Dépendances

| Package | Version | Description |
|---------|---------|-------------|
| `cloudscraper` | >=1.2.71 | Contournement de Cloudflare |
| `beautifulsoup4` | >=4.12.0 | Parsing HTML |
| `requests` | >=2.31.0 | Requêtes HTTP (dépendance de cloudscraper) |
| `tqdm` | >=4.66.0 | Barres de progression |

## 🔍 Détails techniques

### Contournement de Cloudflare

Le projet utilise `cloudscraper` qui :
- Simule un navigateur Chrome
- Gère automatiquement les challenges JavaScript
- Maintient les cookies de session
- Évite les erreurs 403

### Extraction dynamique des listes

Le processeur détecte automatiquement tous les éléments de titre (h3, h4, h5, h6) suivis d'une liste `<ul>`. Chaque liste est stockée avec son titre comme clé dans le JSON.

### Gestion des doublons

Le scraper vérifie automatiquement si un item existe déjà (basé sur le lien) avant de l'ajouter, évitant ainsi les doublons lors de multiples exécutions.

## 📝 Notes importantes

⚠️ **Respect des conditions d'utilisation** : Assurez-vous de respecter les conditions d'utilisation de ThemeForest et les lois applicables concernant le web scraping.

⚠️ **Délais entre requêtes** : Ne réduisez pas trop les délais pour éviter de surcharger les serveurs et risquer un blocage IP.

⚠️ **Cloudflare** : Bien que le projet contourne Cloudflare, des mises à jour de leur système peuvent nécessiter des ajustements.

## 🐛 Dépannage

### Erreur 403 persistante

1. Augmentez le délai entre requêtes (ex: 5 secondes)
2. Vérifiez que `cloudscraper` est à jour : `pip install --upgrade cloudscraper`
3. Attendez quelques minutes avant de réessayer

### Aucun item trouvé

1. Vérifiez que les sélecteurs CSS dans le code sont toujours valides
2. ThemeForest peut avoir modifié la structure HTML
3. Consultez les logs pour plus de détails

### Timeout fréquents

1. Augmentez la valeur du timeout (ex: 60 secondes)
2. Vérifiez votre connexion internet
3. Réduisez le nombre de pages à scraper simultanément

## 📄 Licence

Ce projet est fourni à des fins éducatives. Assurez-vous de respecter les conditions d'utilisation de ThemeForest et les lois applicables.

## 👤 Auteur

Projet développé pour le scraping de données ThemeForest avec gestion robuste des erreurs et architecture modulaire.

---

**Dernière mise à jour** : Novembre 2025

