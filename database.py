import sqlite3
import json
from typing import Optional, List, Dict


class Database:
    def __init__(self, db_path: str = "gifts.db"):
        self.db_path = db_path
        self.init_db()
    
    def get_connection(self):
        """Создает подключение к БД"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def init_db(self):
        """Инициализация базы данных"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Таблица для подарков
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS gifts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                gift_type TEXT NOT NULL,
                name TEXT NOT NULL,
                collection TEXT,
                image_url TEXT,
                local_image_path TEXT,
                category TEXT DEFAULT 'art',
                badge TEXT,
                rarity TEXT,
                value TEXT,
                description TEXT,
                link TEXT UNIQUE,
                serial_number TEXT,
                is_transferable BOOLEAN DEFAULT 0,
                can_upgrade BOOLEAN DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                metadata TEXT
            )
        ''')
        
        # Таблица для профилей пользователей
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_profiles (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                avatar_url TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Индексы для быстрого поиска
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_user_id ON gifts(user_id)
        ''')
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_link ON gifts(link)
        ''')
        
        conn.commit()
        conn.close()
    
    def add_gift(self, user_id: int, gift_data: Dict) -> Optional[int]:
        """
        Добавляет новый подарок в базу
        
        Args:
            user_id: ID пользователя Telegram
            gift_data: Словарь с данными подарка
            
        Returns:
            ID добавленного подарка или None при ошибке
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            # Проверяем, не существует ли уже такой подарок
            if gift_data.get('link'):
                cursor.execute('SELECT id FROM gifts WHERE link = ?', (gift_data['link'],))
                existing = cursor.fetchone()
                if existing:
                    # Обновляем user_id если подарок уже есть
                    cursor.execute('UPDATE gifts SET user_id = ? WHERE link = ?', 
                                 (user_id, gift_data['link']))
                    conn.commit()
                    return existing['id']
            
            cursor.execute('''
                INSERT INTO gifts (
                    user_id, gift_type, name, collection, image_url, local_image_path,
                    category, badge, rarity, value, description,
                    link, serial_number, is_transferable, can_upgrade, metadata
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                user_id,
                gift_data.get('type', 'regular'),
                gift_data.get('name', 'Unknown Gift'),
                gift_data.get('collection', 'Unknown Collection'),
                gift_data.get('image_url', ''),
                gift_data.get('local_image_path', ''),
                gift_data.get('category', 'art'),
                gift_data.get('badge', 'Common'),
                gift_data.get('rarity', 'Common'),
                gift_data.get('value', '0 ⭐'),
                gift_data.get('description', ''),
                gift_data.get('link', ''),
                gift_data.get('serial_number', ''),
                gift_data.get('is_transferable', False),
                gift_data.get('can_upgrade', False),
                json.dumps(gift_data.get('metadata', {}))
            ))
            
            conn.commit()
            gift_id = cursor.lastrowid
            return gift_id
            
        except sqlite3.IntegrityError as e:
            print(f"Database integrity error: {e}")
            return None
        except Exception as e:
            print(f"Database error: {e}")
            return None
        finally:
            conn.close()
    
    def get_user_gifts(self, user_id: int, category: Optional[str] = None) -> List[Dict]:
        """
        Получает все подарки пользователя
        
        Args:
            user_id: ID пользователя Telegram
            category: Фильтр по категории (опционально)
            
        Returns:
            Список подарков
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            query = 'SELECT * FROM gifts WHERE user_id = ?'
            params = [user_id]
            
            if category and category != 'all':
                query += ' AND category = ?'
                params.append(category)
            
            query += ' ORDER BY created_at DESC'
            
            cursor.execute(query, params)
            rows = cursor.fetchall()
            
            gifts = []
            for row in rows:
                gift = dict(row)
                # Парсим metadata обратно в словарь
                if gift.get('metadata'):
                    try:
                        gift['metadata'] = json.loads(gift['metadata'])
                    except Exception:
                        gift['metadata'] = {}
                
                # Преобразуем в формат для фронтенда
                gifts.append({
                    'id': gift['id'],
                    'type': gift['gift_type'],
                    'name': gift['name'],
                    'collection': gift['collection'],
                    'image': gift['local_image_path'] if gift.get('local_image_path') else gift['image_url'],
                    'category': gift['category'],
                    'badge': gift['badge'],
                    'rarity': gift['rarity'],
                    'value': gift['value'],
                    'description': gift['description'],
                    'link': gift['link'],
                    'serial_number': gift['serial_number'],
                    'is_transferable': bool(gift['is_transferable']),
                    'can_upgrade': bool(gift['can_upgrade']),
                    'created_at': gift['created_at']
                })
            
            return gifts
            
        except Exception as e:
            print(f"Error fetching gifts: {e}")
            return []
        finally:
            conn.close()
    
    def get_gift_by_link(self, link: str) -> Optional[Dict]:
        """Получает подарок по ссылке"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('SELECT * FROM gifts WHERE link = ?', (link,))
            row = cursor.fetchone()
            
            if row:
                return dict(row)
            return None
            
        except Exception as e:
            print(f"Error fetching gift: {e}")
            return None
        finally:
            conn.close()
    
    def get_user_stats(self, user_id: int) -> Dict:
        """Получает статистику подарков пользователя"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                SELECT 
                    COUNT(*) as total_count,
                    COUNT(DISTINCT collection) as collections,
                    SUM(CASE WHEN gift_type = 'unique' THEN 1 ELSE 0 END) as unique_count,
                    SUM(CASE WHEN gift_type = 'regular' THEN 1 ELSE 0 END) as regular_count
                FROM gifts 
                WHERE user_id = ?
            ''', (user_id,))
            
            row = cursor.fetchone()
            
            # Подсчет общей стоимости
            cursor.execute('SELECT value FROM gifts WHERE user_id = ?', (user_id,))
            values = cursor.fetchall()
            
            total_value = 0
            for v in values:
                try:
                    # Извлекаем число из строки вида "1000 ⭐"
                    value_str = v['value'].split()[0]
                    total_value += int(value_str)
                except Exception:
                    pass
            
            return {
                'total_count': row['total_count'] or 0,
                'collections': row['collections'] or 0,
                'unique_count': row['unique_count'] or 0,
                'regular_count': row['regular_count'] or 0,
                'total_value': total_value
            }
            
        except Exception as e:
            print(f"Error fetching stats: {e}")
            return {
                'total_count': 0,
                'collections': 0,
                'unique_count': 0,
                'regular_count': 0,
                'total_value': 0
            }
        finally:
            conn.close()
    
    def delete_gift(self, gift_id: int, user_id: int) -> bool:
        """Удаляет подарок"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute(
                'DELETE FROM gifts WHERE id = ? AND user_id = ?',
                (gift_id, user_id)
            )
            conn.commit()
            return cursor.rowcount > 0
            
        except Exception as e:
            print(f"Error deleting gift: {e}")
            return False
        finally:
            conn.close()
    
    def save_user_profile(self, user_id: int, username: Optional[str], 
                         first_name: Optional[str], avatar_url: Optional[str]) -> bool:
        """Сохраняет или обновляет профиль пользователя"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT INTO user_profiles (user_id, username, first_name, avatar_url, updated_at)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(user_id) DO UPDATE SET
                    username = excluded.username,
                    first_name = excluded.first_name,
                    avatar_url = excluded.avatar_url,
                    updated_at = CURRENT_TIMESTAMP
            ''', (user_id, username, first_name, avatar_url))
            
            conn.commit()
            return True
            
        except Exception as e:
            print(f"Error saving user profile: {e}")
            return False
        finally:
            conn.close()
    
    def get_user_profile(self, user_id: int) -> Optional[Dict]:
        """Получает профиль пользователя"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute(
                'SELECT * FROM user_profiles WHERE user_id = ?',
                (user_id,)
            )
            row = cursor.fetchone()
            
            if row:
                return {
                    'user_id': row['user_id'],
                    'username': row['username'],
                    'first_name': row['first_name'],
                    'avatar_url': row['avatar_url'],
                    'updated_at': row['updated_at']
                }
            return None
            
        except Exception as e:
            print(f"Error fetching user profile: {e}")
            return None
        finally:
            conn.close()


# Создаем глобальный экземпляр базы данных
db = Database()
