import re
import aiohttp
import os
import hashlib
from pathlib import Path
from typing import Optional, Dict
from bs4 import BeautifulSoup


class TelegramGiftParser:
    """Парсер для ссылок на Telegram подарки"""
    
    # Паттерн для ссылок на подарки
    GIFT_LINK_PATTERN = r'https?://t\.me/nft/([A-Za-z0-9_-]+)'
    
    # Директория для хранения изображений
    IMAGES_DIR = Path('static/images/gifts')
    
    def __init__(self):
        self.session = None
        # Создаем директорию если её нет
        self.IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    
    async def __aenter__(self):
        """Создание aiohttp сессии"""
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Закрытие aiohttp сессии"""
        if self.session:
            await self.session.close()
    
    def is_gift_link(self, text: str) -> bool:
        """
        Проверяет, является ли текст ссылкой на подарок
        
        Args:
            text: Текст для проверки
            
        Returns:
            True если это ссылка на подарок
        """
        return bool(re.search(self.GIFT_LINK_PATTERN, text))
    
    def extract_gift_id(self, link: str) -> Optional[str]:
        """
        Извлекает ID подарка из ссылки
        
        Args:
            link: Ссылка на подарок
            
        Returns:
            ID подарка или None
        """
        match = re.search(self.GIFT_LINK_PATTERN, link)
        if match:
            return match.group(1)
        return None
    
    async def download_image(self, url: str, gift_id: str) -> Optional[str]:
        """
        Скачивает изображение по URL и сохраняет локально
        
        Args:
            url: URL изображения
            gift_id: ID подарка для формирования имени файла
            
        Returns:
            Относительный путь к сохраненному файлу или None при ошибке
        """
        if not self.session or not url:
            return None
        
        try:
            # Создаем уникальное имя файла на основе URL
            url_hash = hashlib.md5(url.encode()).hexdigest()[:8]
            
            # Определяем расширение файла
            ext = '.jpg'  # По умолчанию
            if '.' in url:
                url_ext = url.split('.')[-1].split('?')[0].lower()
                if url_ext in ['jpg', 'jpeg', 'png', 'gif', 'webp']:
                    ext = f'.{url_ext}'
            
            # Формируем имя файла
            filename = f"{gift_id}_{url_hash}{ext}"
            filepath = self.IMAGES_DIR / filename
            
            # Если файл уже существует, возвращаем путь
            if filepath.exists():
                return f"/static/images/gifts/{filename}"
            
            # Скачиваем изображение
            async with self.session.get(url, timeout=30) as response:
                if response.status != 200:
                    print(f"Failed to download image: HTTP {response.status}")
                    return None
                
                # Сохраняем файл
                content = await response.read()
                with open(filepath, 'wb') as f:
                    f.write(content)
                
                print(f"Image saved: {filepath}")
                return f"/static/images/gifts/{filename}"
                
        except Exception as e:
            print(f"Error downloading image: {e}")
            return None
    
    async def parse_gift_page(self, link: str) -> Optional[Dict]:
        """
        Парсит страницу подарка (если доступна)
        
        Args:
            link: Ссылка на подарок
            
        Returns:
            Словарь с данными подарка или None
        """
        if not self.session:
            return None
        
        try:
            async with self.session.get(link, timeout=10) as response:
                if response.status != 200:
                    return None
                
                html = await response.text()
                soup = BeautifulSoup(html, 'html.parser')
                
                # Попытка извлечь данные из meta-тегов
                gift_data = {}
                
                # Название
                title_tag = soup.find('meta', property='og:title')
                if title_tag:
                    gift_data['name'] = title_tag.get('content', '')
                
                # Описание
                desc_tag = soup.find('meta', property='og:description')
                if desc_tag:
                    gift_data['description'] = desc_tag.get('content', '')
                
                # Изображение
                image_tag = soup.find('meta', property='og:image')
                if image_tag:
                    gift_data['image_url'] = image_tag.get('content', '')
                
                return gift_data if gift_data else None
                
        except Exception as e:
            print(f"Error parsing gift page: {e}")
            return None
    
    async def parse_gift_link(self, link: str) -> Dict:
        """
        Парсит ссылку на подарок и возвращает структурированные данные
        
        Args:
            link: Ссылка на подарок (например, https://t.me/nft/JellyBunny-82856)
            
        Returns:
            Словарь с данными подарка
        """
        gift_id = self.extract_gift_id(link)
        
        if not gift_id:
            return {
                'success': False,
                'error': 'Invalid gift link'
            }
        
        # Парсим ID подарка
        parts = gift_id.split('-')
        gift_name = parts[0] if parts else gift_id
        serial_number = parts[1] if len(parts) > 1 else None
        
        # Базовые данные из ссылки
        gift_data = {
            'success': True,
            'type': 'unique' if serial_number else 'regular',
            'name': self._format_gift_name(gift_name),
            'collection': 'Telegram Collectibles',
            'image_url': self._get_default_image(gift_name),
            'category': 'art',
            'badge': 'Unique' if serial_number else 'Common',
            'rarity': self._determine_rarity(gift_name),
            'value': self._estimate_value(gift_name, serial_number),
            'description': f'Telegram gift: {gift_name}',
            'link': link,
            'serial_number': f'#{serial_number}' if serial_number else '',
            'is_transferable': True,
            'can_upgrade': False if serial_number else True,
            'metadata': {
                'gift_id': gift_id,
                'original_name': gift_name
            }
        }
        
        # Пытаемся получить дополнительные данные со страницы
        page_data = await self.parse_gift_page(link)
        if page_data:
            gift_data.update({k: v for k, v in page_data.items() if v})
        
        # Скачиваем изображение локально
        if gift_data.get('image_url'):
            local_image = await self.download_image(gift_data['image_url'], gift_id)
            if local_image:
                gift_data['local_image_path'] = local_image
        
        return gift_data
    
    def _format_gift_name(self, name: str) -> str:
        """Форматирует название подарка"""
        # Разбиваем CamelCase на слова
        formatted = re.sub(r'([A-Z])', r' \1', name).strip()
        return formatted if formatted else name
    
    def _determine_rarity(self, name: str) -> str:
        """Определяет редкость по названию"""
        rare_keywords = ['golden', 'diamond', 'crystal', 'delicious', 'premium']
        epic_keywords = ['jelly', 'rainbow', 'cosmic', 'legendary']
        
        name_lower = name.lower()
        
        for keyword in epic_keywords:
            if keyword in name_lower:
                return 'Epic'
        
        for keyword in rare_keywords:
            if keyword in name_lower:
                return 'Rare'
        
        return 'Common'
    
    def _estimate_value(self, name: str, serial_number: Optional[str]) -> str:
        """Оценивает стоимость подарка"""
        rarity = self._determine_rarity(name)
        
        base_value = 100
        
        if rarity == 'Epic':
            base_value = 2500
        elif rarity == 'Rare':
            base_value = 1000
        elif rarity == 'Common':
            base_value = 300
        
        # Уникальные подарки дороже
        if serial_number:
            base_value *= 2
        
        return f"{base_value} ⭐"
    
    def _get_default_image(self, name: str) -> str:
        """Возвращает дефолтное изображение-заглушку"""
        # Цвета для разных типов подарков
        colors = {
            'jelly': 'FF6B9D',
            'cake': 'FFD700',
            'star': '00C853',
            'heart': 'E91E63',
            'crown': 'FFC107',
            'rose': 'E91E63',
            'default': '667eea'
        }
        
        name_lower = name.lower()
        color = colors['default']
        
        for keyword, col in colors.items():
            if keyword in name_lower:
                color = col
                break
        
        return f"https://via.placeholder.com/300/{color}/ffffff?text={name.replace(' ', '+')}"


# Создаем глобальный экземпляр парсера
parser = TelegramGiftParser()
