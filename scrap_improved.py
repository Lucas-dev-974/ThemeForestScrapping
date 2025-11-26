"""
Scraper amélioré pour ThemeForest avec gestion d'erreurs robuste, logging,
sauvegarde automatique et architecture orientée objet.

Pourquoi l'erreur 403 se produit :
ThemeForest utilise Cloudflare pour protéger son site contre le scraping.
Cloudflare détecte les requêtes automatisées et demande l'exécution de JavaScript
pour vérifier que c'est un vrai navigateur. La bibliothèque 'requests' ne peut pas
exécuter JavaScript, donc elle reçoit une page "Just a moment..." au lieu du contenu réel.

Solutions :
1. cloudscraper (utilisé ici) - peut contourner certains challenges Cloudflare
2. Selenium - utilise un vrai navigateur, plus fiable mais plus lent
3. Playwright - alternative moderne à Selenium
"""

import json
import logging
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

try:
    import cloudscraper
except ImportError:
    print("❌ Le module 'cloudscraper' n'est pas installé.")
    print("\nPour l'installer, exécutez dans votre terminal :")
    print("  pip install cloudscraper")
    print("\nSi vous utilisez un environnement virtuel, activez-le d'abord :")
    print("  Windows PowerShell: .\\venv\\Scripts\\Activate.ps1")
    print("  Windows CMD: venv\\Scripts\\activate.bat")
    exit(1)

try:
    from bs4 import BeautifulSoup
except ImportError:
    print("❌ Le module 'beautifulsoup4' n'est pas installé.")
    print("\nPour l'installer, exécutez dans votre terminal :")
    print("  pip install beautifulsoup4")
    exit(1)

try:
    from tqdm import tqdm
except ImportError:
    print("⚠️  Le module 'tqdm' n'est pas installé. La barre de progression ne sera pas disponible.")
    print("Pour l'installer: pip install tqdm")
    tqdm = None


class ThemeForestScraper:
    """
    Scraper pour ThemeForest avec gestion d'erreurs robuste et logging.
    """
    
    def __init__(
        self,
        base_url: str = "https://themeforest.net/search?sort=date",
        start_page: int = 1,
        delay_between_requests: float = 2.0,
        max_retries: int = 3,
        timeout: int = 30,
        output_dir: str = "output",
        log_dir: str = "logs"
    ):
        """
        Initialise le scraper ThemeForest.
        
        Args:
            base_url: URL de base à scraper
            start_page: Page de départ (commence à 1)
            delay_between_requests: Délai en secondes entre chaque requête
            max_retries: Nombre maximum de tentatives en cas d'échec
            timeout: Timeout pour les requêtes HTTP en secondes
            output_dir: Répertoire pour sauvegarder les résultats
            log_dir: Répertoire pour sauvegarder les logs
        """
        self.base_url = base_url
        self.start_page = start_page
        self.delay_between_requests = delay_between_requests
        self.max_retries = max_retries
        self.timeout = timeout
        
        # Créer les répertoires nécessaires
        self.output_dir = Path(output_dir)
        self.log_dir = Path(log_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.log_dir.mkdir(exist_ok=True)
        
        # Initialiser le logging
        self._setup_logging()
        
        # Initialiser le scraper Cloudflare
        self.scraper = cloudscraper.create_scraper(
            browser={
                'browser': 'chrome',
                'platform': 'windows',
                'desktop': True
            }
        )
        
        # Données collectées
        self.items: List[Dict[str, str]] = []
        self.total_pages: Optional[int] = None
        
        self.logger.info("Scraper ThemeForest initialisé")
        self.logger.info(f"URL de base: {base_url}")
        self.logger.info(f"Page de départ: {start_page}")
        self.logger.info(f"Délai entre requêtes: {delay_between_requests}s")
    
    def _setup_logging(self) -> None:
        """Configure le système de logging."""
        log_filename = self.log_dir / f"scraper_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
        
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_filename, encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        
        self.logger = logging.getLogger(__name__)
        self.logger.info(f"Logging initialisé: {log_filename}")
    
    def _make_request(self, url: str) -> Optional[object]:
        """
        Effectue une requête HTTP avec retry automatique.
        
        Args:
            url: URL à requêter
            
        Returns:
            Response object ou None en cas d'échec
        """
        for attempt in range(1, self.max_retries + 1):
            try:
                self.logger.debug(f"Tentative {attempt}/{self.max_retries} pour {url}")
                response = self.scraper.get(url, timeout=self.timeout)
                
                if response.status_code == 200:
                    return response
                elif response.status_code == 403:
                    self.logger.warning(f"Erreur 403 (Forbidden) - Cloudflare bloque peut-être la requête")
                    if attempt < self.max_retries:
                        wait_time = attempt * 5  # Backoff exponentiel
                        self.logger.info(f"Attente de {wait_time}s avant de réessayer...")
                        time.sleep(wait_time)
                    else:
                        self.logger.error("Échec après toutes les tentatives")
                else:
                    self.logger.warning(f"Code de statut {response.status_code} pour {url}")
                    if attempt < self.max_retries:
                        time.sleep(attempt * 2)
                    
            except Exception as e:
                self.logger.error(f"Erreur lors de la requête (tentative {attempt}/{self.max_retries}): {e}")
                if attempt < self.max_retries:
                    wait_time = attempt * 3
                    self.logger.info(f"Attente de {wait_time}s avant de réessayer...")
                    time.sleep(wait_time)
        
        return None
    
    def _extract_total_pages(self, soup: BeautifulSoup) -> Optional[int]:
        """
        Extrait le nombre total de pages depuis le HTML.
        
        Args:
            soup: Objet BeautifulSoup parsé
            
        Returns:
            Nombre total de pages ou None si non trouvé
        """
        try:
            page_navigation = soup.find_all('a', class_='search-controls-pagination_nav_component__pageLink')
            
            if not page_navigation:
                self.logger.warning("Aucun élément de pagination trouvé")
                return None
            
            # Utiliser l'indexation négative pour obtenir le dernier élément
            last_page_element = page_navigation[-1]
            total_pages_text = last_page_element.get_text().strip()
            
            try:
                total_pages = int(total_pages_text)
                self.logger.info(f"Nombre total de pages détecté: {total_pages}")
                return total_pages
            except ValueError:
                self.logger.error(f"Impossible de convertir '{total_pages_text}' en nombre")
                return None
                
        except Exception as e:
            self.logger.error(f"Erreur lors de l'extraction du nombre de pages: {e}")
            return None
    
    def _extract_items_from_page(self, soup: BeautifulSoup) -> List[Dict[str, str]]:
        """
        Extrait les items depuis une page HTML.
        
        Args:
            soup: Objet BeautifulSoup parsé
            
        Returns:
            Liste de dictionnaires contenant les informations des items
        """
        items = []
        
        try:
            item_elements = soup.find_all(
                'div',
                class_='shared-item_cards-list-image_card_component__contentWrapper shared-item_cards-list-image_card_component__landscapeImage'
            )
            
            if not item_elements:
                self.logger.warning("Aucun item trouvé sur cette page")
                return items
            
            self.logger.debug(f"{len(item_elements)} items trouvés sur la page")
            
            for item in item_elements:
                try:
                    item_details = item.find('div', class_='shared-item_cards-list-image_card_component__detailsWrapper')
                    
                    if not item_details:
                        self.logger.warning("Élément 'itemDetails' non trouvé, item ignoré")
                        continue
                    
                    item_title_element = item_details.find('h3', class_='shared-item_cards-item_name_component__root')
                    
                    if not item_title_element:
                        self.logger.warning("Élément 'itemTitle' non trouvé, item ignoré")
                        continue
                    
                    item_link_element = item_title_element.find('a', class_='shared-item_cards-item_name_component__itemNameLink')
                    
                    if not item_link_element:
                        self.logger.warning("Élément 'itemLink' non trouvé, item ignoré")
                        continue
                    
                    title = item_title_element.get_text().strip()
                    link = item_link_element.get('href', '').strip()
                    
                    # Validation des données
                    if not title or not link:
                        self.logger.warning(f"Item avec données incomplètes ignoré: title='{title}', link='{link}'")
                        continue
                    
                    # Convertir le lien relatif en absolu si nécessaire
                    if link and not link.startswith('http'):
                        link = urljoin(self.base_url, link)
                    
                    items.append({
                        "title": title,
                        "link": link
                    })
                    
                except Exception as e:
                    self.logger.error(f"Erreur lors de l'extraction d'un item: {e}")
                    continue
            
            self.logger.info(f"{len(items)} items extraits avec succès de cette page")
            
        except Exception as e:
            self.logger.error(f"Erreur lors de l'extraction des items: {e}")
        
        return items
    
    def _scrape_page(self, page_number: int) -> Tuple[bool, Optional[int]]:
        """
        Scrape une page spécifique.
        
        Args:
            page_number: Numéro de la page à scraper
            
        Returns:
            Tuple (success, total_pages) où success indique si la page a été scrapée avec succès
        """
        # Construire l'URL
        if page_number == 1:
            url = self.base_url
        else:
            url = f"{self.base_url}&page={page_number}"
        
        self.logger.info(f"Scraping de la page {page_number}: {url}")
        
        # Effectuer la requête
        response = self._make_request(url)
        
        if not response:
            self.logger.error(f"Échec de la récupération de la page {page_number}")
            return False, None
        
        # Parser le HTML
        try:
            soup = BeautifulSoup(response.content, 'html.parser')
        except Exception as e:
            self.logger.error(f"Erreur lors du parsing HTML: {e}")
            return False, None
        
        # Extraire le nombre total de pages (seulement sur la première page)
        if page_number == self.start_page and self.total_pages is None:
            self.total_pages = self._extract_total_pages(soup)
        
        # Extraire les items
        page_items = self._extract_items_from_page(soup)
        self.items.extend(page_items)
        
        self.logger.info(f"Page {page_number} scrapée avec succès: {len(page_items)} items ajoutés")
        
        return True, self.total_pages
    
    def scrape(self, max_pages: Optional[int] = None, check_existing: bool = True, filename: str = "scrape_results.json") -> List[Dict[str, str]]:
        """
        Scrape toutes les pages disponibles.
        
        Args:
            max_pages: Nombre maximum de pages à scraper (None = toutes)
            check_existing: Si True, vérifie si les données existent déjà avant de scraper
            filename: Nom du fichier à vérifier pour les données existantes
            
        Returns:
            Liste de tous les items scrapés
        """
        # Vérifier si le fichier existe et charger les données existantes
        existing_items = []
        if check_existing:
            filepath = self.output_dir / filename
            if filepath.exists():
                existing_data = self._load_existing_data(filepath)
                if existing_data and 'items' in existing_data:
                    existing_items = existing_data['items']
                    self.logger.info(f"Fichier existant trouvé avec {len(existing_items)} items")
        
        self.logger.info("Début du scraping")
        start_time = time.time()
        
        current_page = self.start_page
        pages_scraped = 0
        
        # Utiliser tqdm si disponible pour la barre de progression
        if tqdm:
            # On ne connaît pas encore le total, on utilisera une barre indéterminée d'abord
            pbar = tqdm(desc="Scraping en cours", unit="page")
        
        try:
            while True:
                # Vérifier la limite de pages
                if max_pages and pages_scraped >= max_pages:
                    self.logger.info(f"Limite de {max_pages} pages atteinte")
                    break
                
                # Scraper la page
                success, total_pages = self._scrape_page(current_page)
                
                if not success:
                    self.logger.error(f"Échec du scraping de la page {current_page}, arrêt")
                    break
                
                pages_scraped += 1
                
                if tqdm:
                    pbar.update(1)
                    if total_pages:
                        pbar.total = total_pages
                        pbar.set_description(f"Scraping page {current_page}/{total_pages}")
                
                # Vérifier s'il y a d'autres pages
                if total_pages and current_page >= total_pages:
                    self.logger.info(f"Dernière page atteinte ({current_page}/{total_pages})")
                    break
                
                # Passer à la page suivante
                current_page += 1
                
                # Délai entre les requêtes (sauf pour la dernière)
                if not (total_pages and current_page > total_pages):
                    time.sleep(self.delay_between_requests)
        
        finally:
            if tqdm:
                pbar.close()
        
        elapsed_time = time.time() - start_time
        self.logger.info(f"Scraping terminé: {len(self.items)} items collectés en {elapsed_time:.2f}s")
        self.logger.info(f"Pages scrapées: {pages_scraped}")
        
        # Vérifier si toutes les données scrapées existent déjà dans le fichier
        if check_existing and existing_items:
            all_exist, new_items_only = self._check_data_exists(existing_items, self.items)
            if all_exist:
                self.logger.info("Tous les items scrapés existent déjà dans le fichier. Aucune nouvelle donnée à enregistrer.")
                return self.items
            else:
                self.logger.info(f"{len(new_items_only)} nouveaux items sur {len(self.items)} items scrapés")
        
        return self.items
    
    def _load_existing_data(self, filepath: Path) -> Optional[Dict]:
        """
        Charge les données existantes depuis un fichier JSON.
        
        Args:
            filepath: Chemin du fichier à charger
            
        Returns:
            Dictionnaire contenant les données ou None si erreur
        """
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
            return data
        except Exception as e:
            self.logger.error(f"Erreur lors du chargement du fichier existant: {e}")
            return None
    
    def _check_data_exists(self, existing_items: List[Dict], new_items: List[Dict]) -> Tuple[bool, List[Dict]]:
        """
        Vérifie si les nouvelles données existent déjà dans les données existantes.
        
        Args:
            existing_items: Liste des items existants
            new_items: Liste des nouveaux items à vérifier
            
        Returns:
            Tuple (all_exist, new_items_only) où:
            - all_exist: True si tous les nouveaux items existent déjà
            - new_items_only: Liste des items qui n'existent pas encore
        """
        # Créer un set des liens existants pour une recherche rapide
        existing_links = {item.get('link', '') for item in existing_items if item.get('link')}
        
        # Filtrer les nouveaux items qui n'existent pas encore
        new_items_only = [
            item for item in new_items 
            if item.get('link') and item.get('link') not in existing_links
        ]
        
        all_exist = len(new_items_only) == 0
        return all_exist, new_items_only
    
    def save_results(self, filename: Optional[str] = None, merge: bool = True) -> Path:
        """
        Sauvegarde les résultats dans un fichier JSON.
        
        Args:
            filename: Nom du fichier (optionnel, utilise 'scrape_results.json' par défaut)
            merge: Si True, fusionne avec les données existantes si le fichier existe
            
        Returns:
            Chemin du fichier sauvegardé
        """
        if not filename:
            filename = "scrape_results.json"
        
        filepath = self.output_dir / filename
        
        try:
            existing_data = None
            existing_items = []
            
            # Charger les données existantes si le fichier existe et que merge est True
            if merge and filepath.exists():
                existing_data = self._load_existing_data(filepath)
                if existing_data and 'items' in existing_data:
                    existing_items = existing_data['items']
                    self.logger.info(f"Fichier existant trouvé avec {len(existing_items)} items")
            
            # Fusionner les données si nécessaire
            if existing_data and merge:
                # Vérifier si les nouvelles données existent déjà
                all_exist, new_items_only = self._check_data_exists(existing_items, self.items)
                
                if all_exist:
                    self.logger.info("Tous les items scrapés existent déjà dans le fichier. Aucune nouvelle donnée à ajouter.")
                    return filepath
                
                # Fusionner les items (ajouter seulement les nouveaux)
                merged_items = existing_items + new_items_only
                self.logger.info(f"{len(new_items_only)} nouveaux items à ajouter sur {len(self.items)} items scrapés")
                
                data = {
                    "metadata": {
                        "scraped_at": datetime.now().isoformat(),
                        "total_items": len(merged_items),
                        "base_url": self.base_url,
                        "start_page": self.start_page,
                        "total_pages": self.total_pages,
                        "last_update": datetime.now().isoformat(),
                        "new_items_added": len(new_items_only)
                    },
                    "items": merged_items
                }
            else:
                # Créer de nouvelles données
                data = {
                    "metadata": {
                        "scraped_at": datetime.now().isoformat(),
                        "total_items": len(self.items),
                        "base_url": self.base_url,
                        "start_page": self.start_page,
                        "total_pages": self.total_pages
                    },
                    "items": self.items
                }
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            self.logger.info(f"Résultats sauvegardés dans: {filepath}")
            self.logger.info(f"Total: {data['metadata']['total_items']} items")
            
            return filepath
            
        except Exception as e:
            self.logger.error(f"Erreur lors de la sauvegarde: {e}")
            raise


def main():
    """Fonction principale pour exécuter le scraper."""
    # Configuration
    config = {
        "base_url": "https://themeforest.net/search?sort=date",
        "start_page": 1,
        "delay_between_requests": 2.0,  # 2 secondes entre chaque requête
        "max_retries": 3,
        "timeout": 30,
        "max_pages": 3  # Nombre maximum de pages à scraper (None = toutes les pages)
                        # Exemples: 3 = scraper 3 pages, 10 = scraper 10 pages, None = toutes les pages
    }
    
    # Créer le scraper
    scraper = ThemeForestScraper(
        base_url=config["base_url"],
        start_page=config["start_page"],
        delay_between_requests=config["delay_between_requests"],
        max_retries=config["max_retries"],
        timeout=config["timeout"]
    )
    
    try:
        # Nom du fichier fixe (sans date)
        output_filename = "scrape_results.json"
        
        # Lancer le scraping (avec vérification des données existantes)
        items = scraper.scrape(max_pages=config["max_pages"], check_existing=True, filename=output_filename)
        
        # Sauvegarder les résultats (avec fusion automatique)
        output_file = scraper.save_results(filename=output_filename, merge=True)
        
        print(f"\n✅ Scraping terminé avec succès!")
        print(f"📊 Total d'items collectés: {len(items)}")
        print(f"💾 Fichier sauvegardé: {output_file}")
        
    except KeyboardInterrupt:
        print("\n⚠️  Scraping interrompu par l'utilisateur")
        scraper.logger.warning("Scraping interrompu par l'utilisateur")
        
        # Sauvegarder les résultats partiels
        if scraper.items:
            output_file = scraper.save_results("scrape_partial.json", merge=False)
            print(f"💾 Résultats partiels sauvegardés: {output_file}")
    
    except Exception as e:
        print(f"\n❌ Erreur fatale: {e}")
        scraper.logger.error(f"Erreur fatale: {e}", exc_info=True)
        
        # Sauvegarder les résultats partiels en cas d'erreur
        if scraper.items:
            output_file = scraper.save_results("scrape_error.json", merge=False)
            print(f"💾 Résultats partiels sauvegardés: {output_file}")


if __name__ == "__main__":
    main()

