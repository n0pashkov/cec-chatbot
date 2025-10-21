"""
Парсер данных о выборах с официального сайта ЦИК России (izbirkom.ru)

Этот модуль извлекает информацию о предстоящих и текущих выборах,
включая даты, типы выборов, регионы проведения и другую официальную информацию.
"""
import logging
import json
import os
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Any
import requests
from bs4 import BeautifulSoup
import time

# Selenium для рендеринга JavaScript
try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from webdriver_manager.chrome import ChromeDriverManager
    from webdriver_manager.core.os_manager import ChromeType
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False

logger = logging.getLogger(__name__)

if not SELENIUM_AVAILABLE:
    logger.warning("Selenium не установлен. Парсинг через JavaScript будет недоступен.")


class ElectionsScraper:
    """
    Парсер для извлечения данных о выборах с сайта ЦИК РФ
    """
    
    BASE_URL = "http://www.izbirkom.ru"
    CALENDAR_URL = "http://izbirkom.ru/"
    ELECTIONS_URL = f"{BASE_URL}/region/izbirkom"
    TIMEOUT = 10  # Таймаут для HTTP запросов
    DELAY_BETWEEN_REQUESTS = 1  # Задержка между запросами (секунды)
    MONTHS_AHEAD = 3  # Количество месяцев вперед для парсинга календаря
    
    def __init__(self, data_file: str = "data/elections.json", months_ahead: int = None, use_selenium: bool = True):
        """
        Инициализация парсера
        
        Args:
            data_file: Путь к файлу для сохранения данных
            months_ahead: Количество месяцев вперед для парсинга (по умолчанию из MONTHS_AHEAD)
            use_selenium: Использовать Selenium для парсинга JavaScript (рекомендуется)
        """
        self.data_file = data_file
        self.months_ahead = months_ahead if months_ahead is not None else self.MONTHS_AHEAD
        self.use_selenium = use_selenium and SELENIUM_AVAILABLE
        self.driver = None
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        
        if use_selenium and not SELENIUM_AVAILABLE:
            logger.warning("Selenium запрошен, но не установлен. Используется стандартный парсинг.")
    
    def fetch_page(self, url: str) -> Optional[BeautifulSoup]:
        """
        Получить и распарсить HTML страницу
        
        Args:
            url: URL страницы
            
        Returns:
            BeautifulSoup объект или None в случае ошибки
        """
        try:
            logger.info(f"Запрос к URL: {url}")
            response = self.session.get(url, timeout=self.TIMEOUT)
            response.raise_for_status()
            response.encoding = 'utf-8'
            
            return BeautifulSoup(response.text, 'lxml')
        
        except requests.RequestException as e:
            logger.error(f"Ошибка при запросе к {url}: {e}")
            return None
        except Exception as e:
            logger.error(f"Непредвиденная ошибка при обработке {url}: {e}")
            return None
    
    def _init_selenium_driver(self):
        """Инициализация Selenium WebDriver"""
        if not SELENIUM_AVAILABLE:
            return False
        
        try:
            chrome_options = Options()
            chrome_options.add_argument('--headless=new')
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument('--disable-gpu')
            chrome_options.add_argument('--disable-blink-features=AutomationControlled')
            chrome_options.add_argument('--user-agent=Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36')
            chrome_options.binary_location = '/usr/bin/google-chrome-stable'
            
            service = Service(ChromeDriverManager(chrome_type=ChromeType.GOOGLE).install())
            self.driver = webdriver.Chrome(service=service, options=chrome_options)
            self.driver.set_page_load_timeout(30)
            logger.info("Selenium WebDriver успешно инициализирован")
            return True
        except Exception as e:
            logger.error(f"Ошибка при инициализации Selenium: {e}")
            self.driver = None
            return False
    
    def _close_selenium_driver(self):
        """Закрытие Selenium WebDriver"""
        if self.driver:
            try:
                self.driver.quit()
                logger.info("Selenium WebDriver закрыт")
            except:
                pass
            self.driver = None
    
    def get_calendar_url(self, date_from: str, date_to: str) -> str:
        """
        Формирование URL для календаря выборов
        
        Args:
            date_from: Дата начала в формате YYYY-MM-DD
            date_to: Дата окончания в формате YYYY-MM-DD
            
        Returns:
            URL календаря с параметрами дат
        """
        return f'{self.CALENDAR_URL}?votingDateFrom=%22{date_from}%22&votingDateTo=%22{date_to}%22'
    
    def _check_elections_count_on_page(self, soup: BeautifulSoup) -> int:
        """
        Проверка количества выборов на странице по тексту "Всего найдено: N"
        
        Args:
            soup: BeautifulSoup объект страницы
            
        Returns:
            Количество выборов или 0
        """
        try:
            import re
            # Ищем текст "Всего найдено: N"
            page_text = soup.get_text()
            match = re.search(r'Всего найдено:\s*(\d+)', page_text)
            if match:
                return int(match.group(1))
        except:
            pass
        return 0
    
    def _fetch_page_selenium(self, url: str) -> Optional[BeautifulSoup]:
        """
        Получение страницы через Selenium с рендерингом JavaScript
        
        Args:
            url: URL страницы
            
        Returns:
            BeautifulSoup объект или None
        """
        if not self.driver:
            return None
        
        try:
            self.driver.get(url)
            time.sleep(3)  # Ждем загрузки JavaScript
            html = self.driver.page_source
            return BeautifulSoup(html, 'lxml')
        except Exception as e:
            logger.error(f"Ошибка при получении страницы через Selenium: {e}")
            return None
    
    def _get_election_urls_by_clicking(self, date_str: str) -> dict:
        """
        Получение URL выборов через клики (для SPA с JavaScript router)
        Оптимизированная версия с правильной обработкой stale elements
        
        Args:
            date_str: Дата в формате YYYY-MM-DD
            
        Returns:
            Словарь {название_выборов: url}
        """
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC
        import time
        
        election_urls = {}
        
        if not self.driver:
            return election_urls
        
        try:
            # Загружаем страницу
            url = self.get_calendar_url(date_str, date_str)
            self.driver.get(url)
            
            # Ждем загрузки элементов
            wait = WebDriverWait(self.driver, 15)
            try:
                wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, 'a.i-elections-table__link')))
            except Exception as e:
                logger.warning(f"Timeout ожидания элементов на {date_str}: {e}")
                return election_urls
            time.sleep(1)
            
            # Получаем количество ссылок
            links = self.driver.find_elements(By.CSS_SELECTOR, 'a.i-elections-table__link')
            links_count = len(links)
            
            if links_count == 0:
                logger.info(f"Нет выборов на {date_str}")
                return election_urls
            
            logger.info(f"Найдено {links_count} выборов на {date_str}, извлекаем URL...")
            
            # Кликаем на каждую ссылку с перезагрузкой страницы
            for i in range(links_count):
                try:
                    # Перезагружаем страницу перед каждым кликом (кроме первого)
                    if i > 0:
                        self.driver.get(url)
                        time.sleep(1)
                        try:
                            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, 'a.i-elections-table__link')))
                        except:
                            logger.warning(f"Не удалось дождаться элементов после перезагрузки")
                            continue
                    
                    # Получаем элементы
                    links = self.driver.find_elements(By.CSS_SELECTOR, 'a.i-elections-table__link')
                    
                    if i >= len(links):
                        logger.warning(f"Индекс {i} вне диапазона ({len(links)} элементов)")
                        continue
                    
                    link = links[i]
                    title = link.text.strip()
                    
                    if not title or len(title) < 10:
                        continue
                    
                    # Кликаем
                    link.click()
                    time.sleep(0.6)
                    
                    # Получаем новый URL
                    new_url = self.driver.current_url
                    
                    if '/election/' in new_url:
                        election_urls[title] = new_url
                        logger.debug(f"✓ URL получен [{i+1}/{links_count}]: {title[:40]}...")
                    
                except Exception as e:
                    error_msg = str(e)[:50]
                    logger.warning(f"Ошибка при обработке ссылки {i+1}/{links_count}: {error_msg}")
                    continue
            
            logger.info(f"✓ Извлечено {len(election_urls)}/{links_count} URL на {date_str}")
            
        except Exception as e:
            logger.error(f"Ошибка при получении URL через клики для {date_str}: {e}")
        
        return election_urls
    
    def _parse_elections_from_selenium_html(self, soup: BeautifulSoup, date_str: str) -> List[Dict[str, Any]]:
        """
        Парсинг выборов из HTML после рендеринга Selenium
        
        Args:
            soup: BeautifulSoup объект
            date_str: Дата в формате YYYY-MM-DD
            
        Returns:
            Список выборов
        """
        elections = []
        
        try:
            # Сначала получаем URLs через клики
            election_urls_map = self._get_election_urls_by_clicking(date_str)
            
            # Находим все блоки с выборами
            election_bodies = soup.find_all('div', class_='i-elections-table__body')
            
            for body in election_bodies:
                # Находим регион
                region_elem = body.find('div', class_='i-elections-table__region')
                region = region_elem.get_text(strip=True) if region_elem else 'Неизвестно'
                
                # Находим все строки с выборами
                rows = body.find_all('div', class_='row')
                
                for row in rows:
                    # Пропускаем строку с регионом
                    if 'i-elections-table__region' in row.get('class', []):
                        continue
                    
                    # Находим муниципальное образование
                    ate_elem = row.find('div', class_='i-elections-table__ate')
                    municipality = ate_elem.get_text(strip=True) if ate_elem else None
                    
                    # Находим все ссылки на выборы в этой строке
                    election_links = row.find_all('a', class_='i-elections-table__link')
                    
                    for link in election_links:
                        title = link.get_text(strip=True)
                        
                        # Находим URL из собранных кликами
                        election_url = election_urls_map.get(title, self.CALENDAR_URL)
                        
                        if title and len(title) > 10:  # Проверяем, что это не пустое название
                            election = {
                                'title': title,
                                'date': date_str,
                                'date_formatted': self._format_date_russian(date_str),
                                'type': self._extract_election_type(title),
                                'region': region,
                                'municipality': municipality,
                                'status': 'upcoming',
                                'description': f"{title} в регионе {region}.",
                                'election_url': election_url,  # Конкретная ссылка на выборы
                                'source_url': self.CALENDAR_URL  # Общий сайт
                            }
                            
                            elections.append(election)
            
        except Exception as e:
            logger.error(f"Ошибка при парсинге HTML: {e}")
        
        return elections
    
    def fetch_elections_for_date_range(self, months_ahead: int = None) -> List[Dict[str, Any]]:
        """
        Получение списка выборов за указанный период
        
        Args:
            months_ahead: Количество месяцев вперед (по умолчанию используется self.months_ahead)
            
        Returns:
            Список словарей с информацией о выборах
        """
        if months_ahead is None:
            months_ahead = self.months_ahead
        
        logger.info(f"Начало получения выборов за {months_ahead} месяцев вперед...")
        logger.info(f"Использование Selenium: {self.use_selenium}")
        
        # Если используем Selenium, инициализируем драйвер
        if self.use_selenium:
            if not self._init_selenium_driver():
                logger.warning("Не удалось инициализировать Selenium, переключаемся на стандартный парсинг")
                self.use_selenium = False
        
        try:
            start_date = datetime.now()
            # Рассчитываем конечную дату (примерно months_ahead месяцев)
            end_date = start_date + timedelta(days=months_ahead * 30)
            
            all_elections = []
            seen_elections = set()  # Для избежания дубликатов
            
            # Запрашиваем календарь по дням
            current_date = start_date
            request_count = 0
            max_requests = months_ahead * 30  # Максимум запросов
            
            while current_date <= end_date and request_count < max_requests:
                date_str = current_date.strftime('%Y-%m-%d')
                
                # Формируем URL для текущей даты
                url = self.get_calendar_url(date_str, date_str)
                
                # Получаем страницу (через Selenium или обычный запрос)
                if self.use_selenium:
                    soup = self._fetch_page_selenium(url)
                    if soup:
                        elections = self._parse_elections_from_selenium_html(soup, date_str)
                    else:
                        elections = []
                else:
                    soup = self.fetch_page(url)
                    if soup:
                        elections = self._parse_calendar_page(soup, date_str)
                    else:
                        elections = []
                
                # Добавляем только уникальные выборы
                for election in elections:
                    election_key = f"{election.get('title', '')}_{election.get('date', '')}_{election.get('region', '')}"
                    if election_key not in seen_elections:
                        seen_elections.add(election_key)
                        all_elections.append(election)
                        logger.info(f"✓ Найдены выборы: {election.get('title', 'Без названия')[:60]}... на {date_str}")
                
                # Переходим к следующему дню
                current_date += timedelta(days=1)
                request_count += 1
                
                # Добавляем задержку между запросами
                if self.use_selenium:
                    time.sleep(0.5)  # Меньшая задержка для Selenium
                else:
                    time.sleep(self.DELAY_BETWEEN_REQUESTS)
            
            logger.info(f"Всего найдено уникальных выборов: {len(all_elections)}")
            return all_elections
            
        finally:
            # Закрываем Selenium драйвер если был открыт
            if self.use_selenium:
                self._close_selenium_driver()
    
    def _parse_calendar_page(self, soup: BeautifulSoup, date_str: str) -> List[Dict[str, Any]]:
        """
        Парсинг страницы календаря для конкретной даты
        
        Args:
            soup: BeautifulSoup объект страницы
            date_str: Дата в формате YYYY-MM-DD
            
        Returns:
            Список выборов для данной даты
        """
        elections = []
        
        try:
            # Ищем различные варианты структуры страницы
            # Вариант 1: Таблица с выборами
            table = soup.find('table', class_=['table', 'election-table', 'events-table'])
            if table:
                rows = table.find_all('tr')
                for row in rows[1:]:  # Пропускаем заголовок
                    cells = row.find_all(['td', 'th'])
                    if len(cells) >= 2:
                        election = self._parse_calendar_row(cells, date_str)
                        if election:
                            elections.append(election)
            
            # Вариант 2: Список событий (div/li элементы)
            if not elections:
                event_blocks = soup.find_all(['div', 'li'], class_=['event', 'election-event', 'calendar-event'])
                for block in event_blocks:
                    election = self._parse_calendar_event_block(block, date_str)
                    if election:
                        elections.append(election)
            
            # Вариант 3: Поиск по ключевым словам
            if not elections:
                # Ищем текст с ключевыми словами о выборах
                text_blocks = soup.find_all(['p', 'div', 'span'])
                for block in text_blocks:
                    text = block.get_text(strip=True).lower()
                    election_keywords = ['выборы', 'голосование', 'референдум', 'депутат']
                    if any(keyword in text for keyword in election_keywords) and len(text) > 20:
                        election = {
                            'title': block.get_text(strip=True)[:200],
                            'date': date_str,
                            'date_formatted': self._format_date_russian(date_str),
                            'type': self._extract_election_type(block.get_text(strip=True)),
                            'status': 'upcoming',
                            'source_url': self.CALENDAR_URL
                        }
                        elections.append(election)
                        break  # Берем только первое совпадение
        
        except Exception as e:
            logger.error(f"Ошибка при парсинге страницы календаря для {date_str}: {e}")
        
        return elections
    
    def _parse_calendar_row(self, cells, date_str: str) -> Optional[Dict[str, Any]]:
        """
        Парсинг строки таблицы календаря
        
        Args:
            cells: Список ячеек строки
            date_str: Дата в формате YYYY-MM-DD
            
        Returns:
            Словарь с данными о выборах или None
        """
        try:
            if len(cells) < 2:
                return None
            
            # Пытаемся извлечь информацию из ячеек
            title = cells[0].get_text(strip=True) if cells[0] else ''
            region = cells[1].get_text(strip=True) if len(cells) > 1 else ''
            election_type = cells[2].get_text(strip=True) if len(cells) > 2 else ''
            
            if not title:
                return None
            
            election = {
                'title': title[:200],
                'date': date_str,
                'date_formatted': self._format_date_russian(date_str),
                'type': election_type or self._extract_election_type(title),
                'region': region,
                'status': 'upcoming',
                'description': f"{title} в регионе {region}" if region else title,
                'source_url': self.CALENDAR_URL
            }
            
            return election
        
        except Exception as e:
            logger.error(f"Ошибка при парсинге строки таблицы: {e}")
            return None
    
    def _parse_calendar_event_block(self, block, date_str: str) -> Optional[Dict[str, Any]]:
        """
        Парсинг блока события из календаря
        
        Args:
            block: BeautifulSoup элемент блока
            date_str: Дата в формате YYYY-MM-DD
            
        Returns:
            Словарь с данными о выборах или None
        """
        try:
            title_elem = block.find(['h2', 'h3', 'h4', 'strong', 'b'])
            title = title_elem.get_text(strip=True) if title_elem else block.get_text(strip=True)
            
            if not title or len(title) < 10:
                return None
            
            # Извлекаем регион, если есть
            region_elem = block.find(['span', 'div'], class_=['region', 'location'])
            region = region_elem.get_text(strip=True) if region_elem else None
            
            # Извлекаем тип выборов
            type_elem = block.find(['span', 'div'], class_=['type', 'election-type'])
            election_type = type_elem.get_text(strip=True) if type_elem else self._extract_election_type(title)
            
            election = {
                'title': title[:200],
                'date': date_str,
                'date_formatted': self._format_date_russian(date_str),
                'type': election_type,
                'region': region,
                'status': 'upcoming',
                'description': title,
                'source_url': self.CALENDAR_URL
            }
            
            return election
        
        except Exception as e:
            logger.error(f"Ошибка при парсинге блока события: {e}")
            return None
    
    def _extract_election_type(self, text: str) -> str:
        """
        Извлечение типа выборов из текста
        
        Args:
            text: Текст для анализа
            
        Returns:
            Тип выборов
        """
        text_lower = text.lower()
        
        # Проверяем специальные типы в первую очередь
        if 'дополнительные выборы' in text_lower or 'довыборы' in text_lower or 'довыбор' in text_lower:
            return 'Довыборы'
        elif 'досрочные выборы' in text_lower or 'досрочн' in text_lower:
            return 'Досрочные выборы'
        elif 'президент' in text_lower:
            return 'Выборы Президента'
        elif 'депутат' in text_lower:
            if 'государственн' in text_lower or 'госдум' in text_lower:
                return 'Выборы депутатов Государственной Думы'
            else:
                return 'Выборы депутатов'
        elif 'губернатор' in text_lower or 'главы' in text_lower or 'главу' in text_lower:
            return 'Выборы главы региона'
        elif 'мэр' in text_lower:
            return 'Выборы мэра'
        elif 'референдум' in text_lower:
            return 'Референдум'
        else:
            return 'Выборы'
    
    def _format_date_russian(self, date_str: str) -> str:
        """
        Форматирование даты в русский формат
        
        Args:
            date_str: Дата в формате YYYY-MM-DD
            
        Returns:
            Дата в формате "DD месяц YYYY"
        """
        try:
            date_obj = datetime.strptime(date_str, '%Y-%m-%d')
            
            months = [
                'января', 'февраля', 'марта', 'апреля', 'мая', 'июня',
                'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'
            ]
            
            day = date_obj.day
            month = months[date_obj.month - 1]
            year = date_obj.year
            
            return f"{day} {month} {year} года"
        
        except Exception as e:
            logger.error(f"Ошибка при форматировании даты {date_str}: {e}")
            return date_str
    
    def parse_elections_list(self) -> List[Dict[str, Any]]:
        """
        Парсинг списка текущих и предстоящих выборов
        
        Returns:
            Список словарей с информацией о выборах
        """
        logger.info("Начало парсинга списка выборов...")
        
        # Используем новый метод парсинга через календарь
        try:
            elections = self.fetch_elections_for_date_range()
            
            if elections:
                logger.info(f"Успешно получено {len(elections)} выборов через календарь")
                return elections
            else:
                logger.warning("Календарь не вернул данных, пробуем альтернативный метод")
        except Exception as e:
            logger.error(f"Ошибка при парсинге календаря: {e}", exc_info=True)
            logger.info("Пытаемся использовать альтернативный метод парсинга...")
        
        # Fallback на старый метод парсинга главной страницы
        elections = []
        
        # Парсим главную страницу ЦИК
        soup = self.fetch_page(self.BASE_URL)
        if not soup:
            logger.warning("Не удалось загрузить главную страницу ЦИК")
            return elections
        
        try:
            # Ищем блок с информацией о выборах
            # Структура может меняться, поэтому используем несколько вариантов поиска
            
            # Вариант 1: Поиск по классу или ID
            elections_block = soup.find('div', class_='elections-list')
            if not elections_block:
                elections_block = soup.find('div', id='elections')
            
            if elections_block:
                # Извлекаем информацию о каждых выборах
                election_items = elections_block.find_all(['div', 'li'], class_=['election-item', 'event'])
                
                for item in election_items:
                    election_data = self._parse_election_item(item)
                    if election_data:
                        elections.append(election_data)
                        logger.info(f"Найдены выборы: {election_data.get('title', 'Без названия')}")
            
            # Вариант 2: Поиск по ссылкам на выборы
            if not elections:
                logger.info("Пробуем альтернативный метод поиска выборов...")
                election_links = soup.find_all('a', href=lambda x: x and 'vybory' in x.lower())
                
                for link in election_links[:5]:  # Берем первые 5 ссылок
                    election_data = self._parse_election_from_link(link)
                    if election_data and election_data not in elections:
                        elections.append(election_data)
                        time.sleep(self.DELAY_BETWEEN_REQUESTS)
            
            logger.info(f"Всего найдено выборов: {len(elections)}")
        
        except Exception as e:
            logger.error(f"Ошибка при парсинге списка выборов: {e}", exc_info=True)
        
        return elections
    
    def _parse_election_item(self, item) -> Optional[Dict[str, Any]]:
        """
        Парсинг отдельного элемента выборов
        
        Args:
            item: BeautifulSoup элемент
            
        Returns:
            Словарь с данными о выборах или None
        """
        try:
            election = {
                'id': None,
                'title': '',
                'date': '',
                'date_formatted': '',
                'type': '',
                'status': 'upcoming',
                'description': '',
                'region': None,
                'source_url': self.BASE_URL
            }
            
            # Извлекаем название
            title_elem = item.find(['h2', 'h3', 'strong', 'b'])
            if title_elem:
                election['title'] = title_elem.get_text(strip=True)
            
            # Извлекаем дату
            date_elem = item.find(['time', 'span'], class_=['date', 'election-date'])
            if date_elem:
                date_text = date_elem.get_text(strip=True)
                election['date_formatted'] = date_text
                election['date'] = self._parse_date(date_text)
            
            # Извлекаем тип выборов
            type_elem = item.find(['span', 'div'], class_=['type', 'election-type'])
            if type_elem:
                election['type'] = type_elem.get_text(strip=True)
            
            # Извлекаем описание
            desc_elem = item.find(['p', 'div'], class_=['description', 'election-desc'])
            if desc_elem:
                election['description'] = desc_elem.get_text(strip=True)
            
            # Проверяем, есть ли минимально необходимая информация
            if election['title']:
                return election
            
            return None
        
        except Exception as e:
            logger.error(f"Ошибка при парсинге элемента выборов: {e}")
            return None
    
    def _parse_election_from_link(self, link) -> Optional[Dict[str, Any]]:
        """
        Парсинг информации о выборах из ссылки
        
        Args:
            link: BeautifulSoup элемент ссылки
            
        Returns:
            Словарь с данными о выборах или None
        """
        try:
            title = link.get_text(strip=True)
            href = link.get('href', '')
            
            # Формируем полный URL
            if href.startswith('/'):
                full_url = self.BASE_URL + href
            elif href.startswith('http'):
                full_url = href
            else:
                full_url = f"{self.BASE_URL}/{href}"
            
            election = {
                'title': title,
                'source_url': full_url,
                'status': 'upcoming',
                'description': 'Информация о выборах доступна на официальном сайте ЦИК РФ',
            }
            
            return election if title else None
        
        except Exception as e:
            logger.error(f"Ошибка при парсинге ссылки на выборы: {e}")
            return None
    
    def _parse_date(self, date_text: str) -> str:
        """
        Парсинг и нормализация даты
        
        Args:
            date_text: Текст с датой
            
        Returns:
            Дата в формате ISO (YYYY-MM-DD) или исходный текст
        """
        try:
            # Словарь для замены русских месяцев
            months = {
                'января': '01', 'февраля': '02', 'марта': '03',
                'апреля': '04', 'мая': '05', 'июня': '06',
                'июля': '07', 'августа': '08', 'сентября': '09',
                'октября': '10', 'ноября': '11', 'декабря': '12'
            }
            
            # Пытаемся найти дату в формате "дд месяц гггг"
            for month_name, month_num in months.items():
                if month_name in date_text.lower():
                    parts = date_text.split()
                    if len(parts) >= 3:
                        day = parts[0].strip()
                        year = parts[-1].strip()
                        
                        # Форматируем дату
                        if day.isdigit() and year.isdigit() and len(year) == 4:
                            return f"{year}-{month_num}-{day.zfill(2)}"
            
            return date_text
        
        except Exception as e:
            logger.error(f"Ошибка при парсинге даты '{date_text}': {e}")
            return date_text
    
    def enrich_election_data(self, election: Dict[str, Any]) -> Dict[str, Any]:
        """
        Обогащение данных о выборах дополнительной информацией
        
        Args:
            election: Базовые данные о выборах
            
        Returns:
            Обогащенные данные о выборах
        """
        # Добавляем стандартные поля
        election.setdefault('voting_methods', {
            'traditional': {
                'available': True,
                'description': 'Голосование на избирательных участках по месту регистрации'
            },
            'deg': {
                'available': False,
                'description': 'Информация о дистанционном электронном голосовании уточняется'
            }
        })
        
        election.setdefault('voting_locations', 
            'Голосование проводится на избирательных участках. '
            'Найти свой участок можно на сайте ЦИК России или через бота.')
        
        election.setdefault('documents_required', [
            'Паспорт гражданина РФ',
            'Временное удостоверение личности',
            'Военный билет (для военнослужащих)'
        ])
        
        election.setdefault('additional_info',
            'Для получения подробной информации обратитесь на сайт ЦИК России: '
            'http://www.izbirkom.ru или позвоните на горячую линию: 8-800-200-00-20')
        
        return election
    
    def save_elections_data(self, elections: List[Dict[str, Any]]) -> bool:
        """
        Сохранение данных о выборах в JSON файл
        
        Args:
            elections: Список выборов
            
        Returns:
            True если успешно, False в случае ошибки
        """
        try:
            # Добавляем ID к выборам
            for i, election in enumerate(elections, start=1):
                if 'id' not in election or election['id'] is None:
                    election['id'] = i
            
            # Обогащаем данные
            enriched_elections = [self.enrich_election_data(e) for e in elections]
            
            # Подготавливаем данные для сохранения
            data = {
                'elections': enriched_elections,
                'info': {
                    'source': 'Центральная избирательная комиссия Российской Федерации',
                    'website': 'http://www.izbirkom.ru',
                    'hotline': '8-800-200-00-20',
                    'last_updated': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'update_frequency': 'Информация обновляется автоматически каждые 24 часа',
                    'data_source': 'Календарь выборов с сайта ЦИК РФ'
                }
            }
            
            # Создаем директорию если не существует
            os.makedirs(os.path.dirname(self.data_file), exist_ok=True)
            
            # Сохраняем в файл
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            logger.info(f"Данные о {len(enriched_elections)} выборах сохранены в {self.data_file}")
            return True
        
        except Exception as e:
            logger.error(f"Ошибка при сохранении данных: {e}", exc_info=True)
            return False
    
    def _load_existing_elections(self) -> tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """
        Загрузка существующих данных о выборах из файла
        
        Returns:
            Кортеж (список выборов, информационный блок)
        """
        if not os.path.exists(self.data_file):
            return [], {}
        
        try:
            with open(self.data_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            if isinstance(data, dict):
                elections = data.get('elections', [])
                info = data.get('info', {})
            elif isinstance(data, list):
                elections = data
                info = {}
            else:
                elections = []
                info = {}
            
            return elections, info
            
        except Exception as e:
            logger.warning(f"Ошибка при загрузке существующих данных: {e}")
            return [], {}
    
    def _get_latest_election_date(self, elections: List[Dict[str, Any]]) -> Optional[datetime]:
        """
        Определение самой поздней даты выборов из списка
        
        Args:
            elections: Список выборов
            
        Returns:
            Самая поздняя дата или None если список пуст
        """
        if not elections:
            return None
        
        latest_date = None
        
        for election in elections:
            date_str = election.get('date')
            if not date_str:
                continue
            
            try:
                election_date = datetime.strptime(date_str, '%Y-%m-%d')
                if latest_date is None or election_date > latest_date:
                    latest_date = election_date
            except ValueError:
                continue
        
        return latest_date
    
    def _remove_past_elections(self, elections: List[Dict[str, Any]], cutoff_date: datetime) -> List[Dict[str, Any]]:
        """
        Удаление выборов раньше указанной даты
        
        Args:
            elections: Список выборов
            cutoff_date: Дата отсечки (выборы раньше этой даты будут удалены)
            
        Returns:
            Отфильтрованный список выборов
        """
        filtered = []
        removed_count = 0
        
        for election in elections:
            date_str = election.get('date')
            if not date_str:
                filtered.append(election)
                continue
            
            try:
                election_date = datetime.strptime(date_str, '%Y-%m-%d')
                if election_date >= cutoff_date:
                    filtered.append(election)
                else:
                    removed_count += 1
            except ValueError:
                filtered.append(election)
        
        if removed_count > 0:
            logger.info(f"Удалено {removed_count} прошедших выборов (до {cutoff_date.date()})")
        
        return filtered
    
    def _calculate_dates_to_parse(self, latest_date: Optional[datetime], months_ahead: int) -> List[datetime]:
        """
        Вычисление диапазона дат для парсинга
        
        Args:
            latest_date: Последняя дата в существующих данных (или None для полного парсинга)
            months_ahead: Количество месяцев вперед
            
        Returns:
            Список дат для парсинга
        """
        today = datetime.now().date()
        end_date = today + timedelta(days=months_ahead * 30)
        
        if latest_date is None:
            # Полный парсинг - от сегодня до end_date
            start_date = today
            logger.info(f"Полный парсинг: от {start_date} до {end_date}")
        else:
            # Инкрементальный парсинг - от latest_date+1 до end_date
            start_date = (latest_date + timedelta(days=1)).date()
            
            # Если latest_date уже покрывает нужный период, парсим только завтрашний день
            if start_date > end_date:
                end_date = start_date
            
            logger.info(f"Инкрементальное обновление: от {start_date} до {end_date}")
        
        # Генерируем список дат
        dates = []
        current = start_date
        while current <= end_date:
            dates.append(datetime.combine(current, datetime.min.time()))
            current += timedelta(days=1)
        
        return dates

    def update_elections_data(self) -> bool:
        """
        Обновление данных о выборах (инкрементальный парсинг)
        
        Логика:
        1. Загружает существующие данные
        2. Удаляет прошедшие выборы (вчерашние)
        3. Определяет, какие даты нужно спарсить (новые)
        4. Парсит только новые даты
        5. Объединяет с существующими данными
        
        Returns:
            True если успешно, False в случае ошибки
        """
        try:
            logger.info("Начало инкрементального обновления данных о выборах...")
            
            # 1. Загружаем существующие данные
            existing_elections, info_block = self._load_existing_elections()
            logger.info(f"Загружено {len(existing_elections)} существующих выборов")
            
            # 2. Удаляем прошедшие выборы (вчерашние и раньше)
            today = datetime.now().date()
            existing_elections = self._remove_past_elections(existing_elections, datetime.combine(today, datetime.min.time()))
            
            # 3. Определяем последнюю дату в существующих данных
            latest_date = self._get_latest_election_date(existing_elections)
            
            if latest_date:
                logger.info(f"Последняя дата в данных: {latest_date.date()}")
            else:
                logger.info("Существующих данных нет, будет выполнен полный парсинг")
            
            # 4. Вычисляем даты для парсинга
            dates_to_parse = self._calculate_dates_to_parse(latest_date, self.months_ahead)
            
            if not dates_to_parse:
                logger.info("Нет новых дат для парсинга, данные актуальны")
                return True
            
            logger.info(f"Будет спарсено {len(dates_to_parse)} дат")
            
            # 5. Парсим новые даты
            new_elections = []
            
            if self.use_selenium:
                if not self._init_selenium_driver():
                    logger.warning("Не удалось инициализировать Selenium, переключаемся на стандартный парсинг")
                    self.use_selenium = False
            
            try:
                for date_obj in dates_to_parse:
                    date_str = date_obj.strftime('%Y-%m-%d')
                    
                    if self.use_selenium:
                        soup = self._fetch_page_selenium(self.get_calendar_url(date_str, date_str))
                        if soup:
                            # Быстрая проверка: есть ли выборы на этой дате
                            elections_count = self._check_elections_count_on_page(soup)
                            if elections_count == 0:
                                logger.debug(f"⏭️  Пропуск {date_str} - нет выборов")
                                continue
                            
                            logger.info(f"📅 Парсинг {date_str} ({elections_count} выборов)")
                            daily_elections = self._parse_elections_from_selenium_html(soup, date_str)
                        else:
                            daily_elections = []
                    else:
                        soup = self.fetch_page(self.get_calendar_url(date_str, date_str))
                        if soup:
                            # Проверка для не-Selenium режима
                            elections_count = self._check_elections_count_on_page(soup)
                            if elections_count == 0:
                                logger.debug(f"⏭️  Пропуск {date_str} - нет выборов")
                                continue
                            
                            logger.info(f"📅 Парсинг {date_str} ({elections_count} выборов)")
                            daily_elections = self._parse_calendar_page(soup, date_str)
                        else:
                            daily_elections = []
                    
                    # Добавляем только уникальные выборы
                    for election in daily_elections:
                        election_key = (election['title'], election['date'], election['region'])
                        
                        # Проверяем, нет ли уже такого в new_elections
                        is_duplicate = any(
                            (e['title'], e['date'], e['region']) == election_key
                            for e in new_elections
                        )
                        
                        if not is_duplicate:
                            new_elections.append(election)
                            logger.info(f"✓ Найдены выборы: {election['title'][:70]}... на {date_str}")
                    
                    time.sleep(self.DELAY_BETWEEN_REQUESTS)
                
            finally:
                if self.use_selenium:
                    self._close_selenium_driver()
            
            logger.info(f"Спарсено {len(new_elections)} новых выборов")
            
            # 6. Объединяем с существующими данными
            all_elections = existing_elections + new_elections
            
            # Присваиваем ID
            for i, election in enumerate(all_elections, 1):
                election['id'] = i
            
            logger.info(f"Всего выборов после объединения: {len(all_elections)}")
            
            # 7. Сохраняем данные
            if not all_elections:
                logger.warning("Нет данных для сохранения. Создаем заглушку.")
                all_elections = [{
                    'id': 0,
                    'title': 'Информация о выборах загружается',
                    'date': '',
                    'date_formatted': 'Уточняется',
                    'type': 'Информация',
                    'status': 'info',
                    'description': 
                        'Идет обновление данных о выборах. Пожалуйста, подождите несколько минут.',
                    'region': '',
                    'municipality': None,
                    'election_url': 'http://www.izbirkom.ru',
                    'source_url': 'http://www.izbirkom.ru',
                    'voting_methods': {
                        'traditional': {
                            'available': True,
                            'description': 'Голосование на избирательных участках по месту регистрации'
                        },
                        'deg': {
                            'available': False,
                            'description': 'Информация о дистанционном электронном голосовании уточняется'
                        }
                    },
                    'voting_locations': 'Голосование проводится на избирательных участках. Найти свой участок можно на сайте ЦИК России или через бота.',
                    'documents_required': [
                        'Паспорт гражданина РФ',
                        'Временное удостоверение личности',
                        'Военный билет (для военнослужащих)'
                    ],
                    'additional_info':
                        'Для получения информации:\n'
                        '• Посетите сайт ЦИК России: http://www.izbirkom.ru\n'
                        '• Позвоните на горячую линию: 8-800-200-00-20\n'
                        '• Обратитесь в территориальную избирательную комиссию'
                }]
            
            success = self.save_elections_data(all_elections)
            
            if success:
                logger.info("Данные о выборах успешно обновлены")
            else:
                logger.error("Не удалось сохранить данные о выборах")
            
            return success
        
        except Exception as e:
            logger.error(f"Критическая ошибка при обновлении данных: {e}", exc_info=True)
            return False


def main():
    """
    Основная функция для тестирования парсера
    """
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    scraper = ElectionsScraper()
    success = scraper.update_elections_data()
    
    if success:
        print("✅ Данные о выборах успешно обновлены")
    else:
        print("❌ Не удалось обновить данные о выборах")


if __name__ == '__main__':
    main()

