"""
Скрапер для поиска избирательных участков через официальный сайт ЦИК РФ
Использует Selenium для автоматизации браузера
URL: http://www.cikrf.ru/digital-services/nayti-svoy-izbiratelnyy-uchastok/
"""
import logging
import time
import re
from typing import Optional
from dataclasses import dataclass
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager
from webdriver_manager.core.os_manager import ChromeType
from selenium.webdriver.chrome.service import Service

logger = logging.getLogger(__name__)


@dataclass
class PollingStationInfo:
    """Информация об избирательном участке"""
    uik_number: str
    region: str
    address: str
    phone: Optional[str] = None
    working_hours: Optional[str] = None
    commission_address: Optional[str] = None
    commission_phone: Optional[str] = None


class PollingStationScraper:
    """Скрапер для поиска избирательных участков через браузер"""
    
    SEARCH_URL = "http://www.cikrf.ru/digital-services/nayti-svoy-izbiratelnyy-uchastok/"
    
    def __init__(self):
        """Инициализация скрапера"""
        self.driver = None
    
    def _init_driver(self):
        """Инициализация веб-драйвера"""
        chrome_options = Options()
        chrome_options.add_argument('--headless=new')  # Запуск в фоновом режиме (новый режим)
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--disable-blink-features=AutomationControlled')
        chrome_options.add_argument('--window-size=1920,1080')
        chrome_options.add_argument('--user-agent=Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36')
        chrome_options.binary_location = '/usr/bin/google-chrome-stable'  # Указываем путь к Google Chrome
        
        try:
            service = Service(ChromeDriverManager(chrome_type=ChromeType.GOOGLE).install())
            self.driver = webdriver.Chrome(service=service, options=chrome_options)
            self.driver.set_page_load_timeout(30)
            logger.info("WebDriver инициализирован успешно")
        except Exception as e:
            logger.error(f"Ошибка инициализации WebDriver: {e}")
            raise
    
    def _close_driver(self):
        """Закрытие веб-драйвера"""
        if self.driver:
            try:
                self.driver.quit()
                logger.info("WebDriver закрыт")
            except Exception as e:
                logger.error(f"Ошибка при закрытии WebDriver: {e}")
    
    def find_polling_station(self, address: str) -> Optional[PollingStationInfo]:
        """
        Поиск избирательного участка по адресу через браузер
        
        Args:
            address: Адрес для поиска
            
        Returns:
            Информация об избирательном участке или None
        """
        try:
            # Инициализируем драйвер
            self._init_driver()
            
            # Переходим на страницу поиска
            logger.info(f"Переход на страницу поиска: {self.SEARCH_URL}")
            self.driver.get(self.SEARCH_URL)
            
            # Ждем загрузки страницы и iframe
            wait = WebDriverWait(self.driver, 15)
            time.sleep(2)
            
            # Пытаемся закрыть модальное окно с согласием о персональных данных
            try:
                accept_button = wait.until(
                    EC.element_to_be_clickable((By.XPATH, '//button[contains(text(), "С информацией ознакомлен")]'))
                )
                accept_button.click()
                logger.info("Модальное окно согласия закрыто")
                time.sleep(1)
            except (TimeoutException, NoSuchElementException):
                logger.info("Модальное окно не найдено, возможно уже закрыто")
            
            # Теперь ждем iframe
            iframe = wait.until(
                EC.presence_of_element_located((By.CSS_SELECTOR, 'iframe[title="find-polling-station"]'))
            )
            logger.info("Iframe найден")
            
            # Переключаемся на iframe
            self.driver.switch_to.frame(iframe)
            time.sleep(2)
            
            # Находим поле ввода адреса
            address_input = wait.until(
                EC.presence_of_element_located((By.CSS_SELECTOR, 'input[placeholder="Введите адрес"]'))
            )
            logger.info(f"Ввод адреса: {address}")
            address_input.clear()
            address_input.send_keys(address)
            
            # Ждем появления выпадающего списка с подсказками
            time.sleep(3)
            
            # Пытаемся кликнуть на первый вариант из списка
            try:
                dropdown = wait.until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, '.dropdown'))
                )
                first_option = dropdown.find_element(By.CSS_SELECTOR, 'div')
                first_option.click()
                logger.info("Выбран первый вариант адреса из списка")
                time.sleep(1)
            except (TimeoutException, NoSuchElementException):
                logger.warning("Выпадающий список не найден, продолжаем с введенным адресом")
            
            # Находим и нажимаем кнопку "Найти"
            search_button = wait.until(
                EC.element_to_be_clickable((By.XPATH, '//button[contains(text(), "Найти")]'))
            )
            search_button.click()
            logger.info("Кнопка 'Найти' нажата")
            
            # Ждем загрузки результатов
            time.sleep(5)
            
            # Извлекаем информацию об УИК
            try:
                # Номер УИК
                uik_element = wait.until(
                    EC.presence_of_element_located((By.XPATH, '//*[contains(text(), "Участковая избирательная комиссия №")]'))
                )
                uik_text = uik_element.text
                uik_match = re.search(r'№(\d+)', uik_text)
                uik_number = uik_match.group(1) if uik_match else "Не указан"
                logger.info(f"Найден УИК №{uik_number}")
                
                # Ищем секцию "Избирательная комиссия"
                commission_header = self.driver.find_element(By.XPATH, '//h2[contains(text(), "Избирательная комиссия")]')
                commission_section = commission_header.find_element(By.XPATH, '..')
                
                # Адрес комиссии
                commission_paragraphs = commission_section.find_elements(By.TAG_NAME, 'p')
                commission_address = ""
                commission_phone = ""
                
                for p in commission_paragraphs:
                    text = p.text
                    if "Адрес:" in text:
                        commission_address = text.replace('Адрес:', '').strip().strip('"')
                    elif "Телефон:" in text:
                        commission_phone = text.replace('Телефон:', '').strip().strip('"')
                
                # Ищем секцию "Помещение для голосования"
                voting_header = self.driver.find_element(By.XPATH, '//h2[contains(text(), "Помещение для голосования")]')
                voting_section = voting_header.find_element(By.XPATH, '..')
                
                # Адрес помещения для голосования
                voting_paragraphs = voting_section.find_elements(By.TAG_NAME, 'p')
                voting_address = ""
                voting_phone = ""
                
                for p in voting_paragraphs:
                    text = p.text
                    if "Адрес:" in text:
                        voting_address = text.replace('Адрес:', '').strip().strip('"')
                    elif "Телефон:" in text:
                        voting_phone = text.replace('Телефон:', '').strip().strip('"')
                
                # Определяем регион из адреса
                region = "Не указан"
                full_address = commission_address or voting_address
                
                if "Москва" in full_address:
                    region = "Москва"
                elif "Санкт-Петербург" in full_address:
                    region = "Санкт-Петербург"
                else:
                    # Пытаемся извлечь регион из адреса
                    region_match = re.search(r'([А-Яа-яЁё\s]+(?:область|край|республика|Республика))', full_address)
                    if region_match:
                        region = region_match.group(1).strip()
                    else:
                        # Пытаемся найти название города
                        city_match = re.search(r'(?:город|г\.|г) ([А-Яа-яЁё\s-]+?)(?:,|$)', full_address)
                        if city_match:
                            region = city_match.group(1).strip()
                
                station_info = PollingStationInfo(
                    uik_number=uik_number,
                    region=region,
                    address=voting_address or commission_address,
                    phone=voting_phone or commission_phone,
                    commission_address=commission_address,
                    commission_phone=commission_phone,
                )
                
                logger.info(f"✅ Успешно найден УИК №{uik_number}")
                self._close_driver()
                return station_info
                
            except (TimeoutException, NoSuchElementException) as e:
                logger.error(f"Не удалось найти информацию об избирательном участке: {e}")
                self._close_driver()
                return None
                
        except Exception as e:
            logger.error(f"Ошибка при поиске избирательного участка: {e}")
            self._close_driver()
            return None


def search_polling_station(address: str) -> Optional[PollingStationInfo]:
    """
    Удобная функция для поиска избирательного участка
    
    Args:
        address: Адрес для поиска
        
    Returns:
        Информация об избирательном участке или None
    """
    scraper = PollingStationScraper()
    return scraper.find_polling_station(address)


# Тестирование
def main():
    """Тестирование скрапера"""
    test_addresses = [
        "Москва, Тверская улица, 10",
        "Санкт-Петербург, Невский проспект, 50",
        "Казань, улица Баумана, 15",
    ]
    
    for address in test_addresses:
        print(f"\n{'='*60}")
        print(f"Поиск для адреса: {address}")
        print('='*60)
        
        result = search_polling_station(address)
        
        if result:
            print(f"✅ Найден избирательный участок:")
            print(f"   УИК №: {result.uik_number}")
            print(f"   Регион: {result.region}")
            print(f"   Адрес: {result.address}")
            if result.phone:
                print(f"   Телефон: {result.phone}")
            if result.working_hours:
                print(f"   Часы работы: {result.working_hours}")
            if result.commission_address:
                print(f"   Адрес комиссии: {result.commission_address}")
            if result.commission_phone:
                print(f"   Телефон комиссии: {result.commission_phone}")
        else:
            print(f"❌ Избирательный участок не найден")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    main()

