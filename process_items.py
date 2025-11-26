"""
Classe pour traiter les items du JSON, récupérer le titre h1, les tags, le lien de préview, les paragraphes
et les listes suivant les éléments de titre (h3, h4, h5, h6, etc.) détectées dynamiquement depuis chaque lien
et marquer les items comme traités.
"""

import json
import logging
import time
from pathlib import Path
from typing import Dict, List, Optional

try:
    import cloudscraper
except ImportError:
    print("❌ Le module 'cloudscraper' n'est pas installé.")
    print("\nPour l'installer, exécutez dans votre terminal :")
    print("  pip install cloudscraper")
    exit(1)

try:
    from bs4 import BeautifulSoup
except ImportError:
    print("❌ Le module 'beautifulsoup4' n'est pas installé.")
    print("\nPour l'installer, exécutez dans votre terminal :")
    print("  pip install beautifulsoup4")
    exit(1)


class ItemProcessor:
    """
    Classe pour traiter les items d'un fichier JSON, récupérer le titre h1,
    les tags, le lien de préview, les paragraphes et les listes suivant les éléments de titre
    (h3, h4, h5, h6, etc.) détectées dynamiquement depuis chaque lien et marquer les items comme traités.
    """
    
    def __init__(
        self,
        json_file_path: str,
        delay_between_requests: float = 2.0,
        max_retries: int = 3,
        timeout: int = 30
    ):
        """
        Initialise le processeur d'items.
        
        Args:
            json_file_path: Chemin vers le fichier JSON à traiter
            delay_between_requests: Délai en secondes entre chaque requête
            max_retries: Nombre maximum de tentatives en cas d'échec
            timeout: Timeout pour les requêtes HTTP en secondes
        """
        self.json_file_path = Path(json_file_path)
        self.delay_between_requests = delay_between_requests
        self.max_retries = max_retries
        self.timeout = timeout
        
        # Initialiser le scraper Cloudflare
        self.scraper = cloudscraper.create_scraper(
            browser={
                'browser': 'chrome',
                'platform': 'windows',
                'desktop': True
            }
        )
        
        # Données chargées
        self.data: Optional[Dict] = None
        
        # Configuration du logging (minimal, juste pour les erreurs)
        logging.basicConfig(
            level=logging.ERROR,
            format='%(asctime)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)
    
    def load_json(self) -> bool:
        """
        Charge le fichier JSON.
        
        Returns:
            True si le chargement a réussi, False sinon
        """
        try:
            if not self.json_file_path.exists():
                print(f"❌ Le fichier {self.json_file_path} n'existe pas")
                return False
            
            with open(self.json_file_path, 'r', encoding='utf-8') as f:
                self.data = json.load(f)
            
            if 'items' not in self.data:
                print("❌ Le fichier JSON ne contient pas de clé 'items'")
                return False
            
            print(f"✅ Fichier JSON chargé: {len(self.data['items'])} items")
            return True
            
        except json.JSONDecodeError as e:
            print(f"❌ Erreur de parsing JSON: {e}")
            return False
        except Exception as e:
            print(f"❌ Erreur lors du chargement: {e}")
            return False
    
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
                response = self.scraper.get(url, timeout=self.timeout)
                
                if response.status_code == 200:
                    return response
                elif response.status_code == 403:
                    if attempt < self.max_retries:
                        wait_time = attempt * 5
                        time.sleep(wait_time)
                    
            except Exception as e:
                self.logger.error(f"Erreur lors de la requête (tentative {attempt}/{self.max_retries}): {e}")
                if attempt < self.max_retries:
                    time.sleep(attempt * 3)
        
        return None
    
    def _extract_page_data(self, url: str) -> Dict[str, any]:
        """
        Extrait le titre h1, les tags, le lien de préview, les paragraphes et les listes h3 depuis une URL.
        
        Args:
            url: URL à scraper
            
        Returns:
            Dictionnaire avec 'title' (str ou None), 'tags' (list), 'preview_link' (str ou None),
            'paragraphs' (list) et 'h3_lists' (dict) où chaque clé est le titre de l'élément de titre (h3, h4, h5, h6, etc.)
            et la valeur est la liste correspondante
        """
        response = self._make_request(url)
        
        result = {
            'title': None,
            'tags': [],
            'preview_link': None,
            'paragraphs': [],
            'h3_lists': {}  # Dictionnaire dynamique pour stocker les listes par titre h3
        }
        
        if not response:
            return result
        
        try:
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Extraire le titre h1 depuis div.item-header__title
            div_element = soup.find('div', class_='item-header__title')
            if div_element:
                h1_element = div_element.find('h1')
                if h1_element:
                    result['title'] = h1_element.get_text().strip()
            
            # Extraire les tags depuis span.meta-attributes__attr-tags > a
            span_tags = soup.find('span', class_='meta-attributes__attr-tags')
            if span_tags:
                tag_links = span_tags.find_all('a')
                for tag_link in tag_links:
                    tag_text = tag_link.get_text().strip()
                    if tag_text:
                        result['tags'].append(tag_text)
            
            # Extraire le lien de préview depuis a.btn-icon.live-preview
            preview_link_element = soup.find('a', class_='btn-icon live-preview')
            if preview_link_element:
                preview_href = preview_link_element.get('href', '').strip()
                if preview_href:
                    # Si le lien ne contient pas d'host, ajouter le préfixe
                    if not preview_href.startswith('http'):
                        # Enlever le slash initial s'il existe pour éviter les doubles slashes
                        preview_href = preview_href.lstrip('/')
                        result['preview_link'] = f"https://preview.themeforest.net/{preview_href}"
                    else:
                        result['preview_link'] = preview_href
            
            # Extraire les paragraphes depuis div.user-html.user-html__with-lazy-load
            # Exclure ceux qui contiennent <strong>Note</strong>
            user_html_div = soup.find('div', class_='user-html user-html__with-lazy-load')
            if user_html_div:
                paragraphs = user_html_div.find_all('p')
                for p in paragraphs:
                    # Vérifier si le paragraphe contient <strong>Note</strong>
                    strong_note = p.find('strong', string='Note')
                    if not strong_note:
                        # Le paragraphe ne contient pas <strong>Note</strong>, on l'ajoute
                        p_text = p.get_text().strip()
                        if p_text:  # Ne pas ajouter les paragraphes vides
                            result['paragraphs'].append(p_text)
                
                # Extraire dynamiquement tous les éléments de titre (h3, h4, h5, h6, etc.) suivis d'une liste UL
                all_headings = user_html_div.find_all(['h3', 'h4', 'h5', 'h6'])
                for heading in all_headings:
                    # Trouver la liste UL qui suit ce titre
                    ul_following = heading.find_next_sibling('ul')
                    if ul_following:
                        # Extraire le texte du titre pour l'utiliser comme clé
                        heading_text = heading.get_text().strip()
                        if heading_text:
                            # Extraire les éléments de la liste
                            list_items = ul_following.find_all('li')
                            list_values = []
                            for li in list_items:
                                li_text = li.get_text().strip()
                                if li_text:
                                    list_values.append(li_text)
                            
                            # Stocker la liste avec le titre comme clé
                            if list_values:
                                result['h3_lists'][heading_text] = list_values
            
            return result
            
        except Exception as e:
            self.logger.error(f"Erreur lors de l'extraction des données: {e}")
            return result
    
    def process_items(self, start_from: int = 0, max_items: Optional[int] = None) -> None:
        """
        Traite les items du JSON, récupère le titre h1, les tags, le lien de préview, les paragraphes
        et les listes suivant les éléments de titre (h3, h4, h5, h6, etc.) détectées dynamiquement, et marque comme traité.
        
        Args:
            start_from: Index de départ (pour reprendre après interruption)
            max_items: Nombre maximum d'items à traiter (None = tous)
        """
        if not self.data:
            print("❌ Aucune donnée chargée. Appelez load_json() d'abord.")
            return
        
        items = self.data['items']
        total_items = len(items)
        
        # Déterminer la plage à traiter
        end_index = total_items
        if max_items:
            end_index = min(start_from + max_items, total_items)
        
        items_to_process = end_index - start_from
        
        print(f"📋 Traitement de {items_to_process} items (de {start_from} à {end_index-1})")
        
        processed_count = 0
        skipped_count = 0
        
        for i in range(start_from, end_index):
            item = items[i]
            
            # Ignorer les items déjà traités
            if item.get('treated', False):
                skipped_count += 1
                continue
            
            link = item.get('link', '')
            
            if not link:
                print(f"⚠️  Item {i}: pas de lien, ignoré")
                item['treated'] = True
                continue
            
            # Récupérer le titre h1 et les tags
            page_data = self._extract_page_data(link)
            
            if page_data['title']:
                print(page_data['title'])
                # Ajouter les tags, le lien de préview, les paragraphes et les listes h3 au JSON
                item['tags'] = page_data['tags']
                if page_data['preview_link']:
                    item['preview_link'] = page_data['preview_link']
                if page_data['paragraphs']:
                    item['paragraphs'] = page_data['paragraphs']
                # Ajouter les listes h3 dynamiquement
                if page_data['h3_lists']:
                    # Fusionner les listes h3 dans l'item (ou les stocker dans une clé séparée)
                    for h3_title, h3_list in page_data['h3_lists'].items():
                        item[h3_title] = h3_list
                item['treated'] = True
                processed_count += 1
            else:
                # Marquer comme traité même en cas d'échec pour éviter de réessayer indéfiniment
                item['treated'] = True
                self.logger.error(f"Impossible de récupérer le titre pour: {link}")
            
            # Délai entre les requêtes (sauf pour le dernier item)
            if i < end_index - 1:
                time.sleep(self.delay_between_requests)
        
        print(f"\n✅ Traitement terminé: {processed_count} items traités, {skipped_count} items ignorés (déjà traités)")
    
    def save_json(self, output_path: Optional[str] = None) -> Path:
        """
        Sauvegarde le JSON modifié.
        
        Args:
            output_path: Chemin de sortie (optionnel, écrase le fichier original si non fourni)
            
        Returns:
            Chemin du fichier sauvegardé
        """
        if not self.data:
            print("❌ Aucune donnée à sauvegarder")
            raise ValueError("Aucune donnée chargée")
        
        if output_path:
            filepath = Path(output_path)
        else:
            filepath = self.json_file_path
        
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
            
            print(f"💾 JSON sauvegardé: {filepath}")
            return filepath
            
        except Exception as e:
            print(f"❌ Erreur lors de la sauvegarde: {e}")
            raise


def main():
    """Fonction principale pour exécuter le processeur."""
    # Configuration
    json_file = "output/scrape_results.json"  # Fichier JSON généré par scrap_improved.py
    delay = 2.0  # Délai entre chaque requête (secondes)
    start_from = 0  # Index de départ (0 = depuis le début)
    max_items = None  # None = tous les items, ou mettre un nombre pour limiter
    
    # Créer le processeur
    processor = ItemProcessor(
        json_file_path=json_file,
        delay_between_requests=delay,
        max_retries=3,
        timeout=30
    )
    
    try:
        # Charger le JSON
        if not processor.load_json():
            return
        
        # Traiter les items
        processor.process_items(start_from=start_from, max_items=max_items)
        
        # Sauvegarder le JSON modifié
        processor.save_json()
        
        print("\n✅ Traitement terminé avec succès!")
        
    except KeyboardInterrupt:
        print("\n⚠️  Traitement interrompu par l'utilisateur")
        
        # Sauvegarder les modifications même en cas d'interruption
        if processor.data:
            processor.save_json()
            print("💾 Modifications sauvegardées")
    
    except Exception as e:
        print(f"\n❌ Erreur fatale: {e}")
        
        # Sauvegarder les modifications même en cas d'erreur
        if processor.data:
            processor.save_json()
            print("💾 Modifications sauvegardées")


if __name__ == "__main__":
    main()

