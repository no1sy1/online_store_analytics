from faker import Faker
from datetime import datetime, timedelta
import random
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import hashlib

from app.extensions import db
from app.models.user import User
from app.models.product import Product
from app.models.category import Category
from app.models.order import Order
from app.models.order_item import OrderItem


fake = Faker('ru_RU')

DATABASE_URL = "postgresql://admin:330387@localhost:5532/storedb"
engine = create_engine(DATABASE_URL) # Создание движка SQLAlchemy для подключения к БД
Session = sessionmaker(bind=engine) # Создание фабрики сессий SQLAlchemy
session = Session() # Создание активной сессии для работы с БД


def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

# функция очистки существующих данных
def clear_existing_data():
    try:
        session.query(OrderItem).delete()
        session.query(Order).delete()
        session.query(Product).delete()
        session.query(Category).delete()
        session.query(User).delete()
        session.commit()
    except Exception as e:
        session.rollback()
        print(f"Ошибка при очистке данных: {e}")

def create_users(count=100, admin_percentage=5):
    users = []
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=2*365)
    
    for i in range(count):
        try:
            user = User(
                email=fake.unique.email(),
                password_hash=hash_password("password123"),
                full_name=fake.name(),
                is_admin=(i < count * admin_percentage / 100),
                created_at=fake.date_time_between(start_date=start_date, end_date=end_date)
            )
            users.append(user)
        except Exception as e:
            print(f"Ошибка при создании пользователя {i}: {e}")
            continue
    
    session.add_all(users)
    session.commit()
    return users

def create_categories(count=15):
    categories = []
    
    end_date = datetime.now() - timedelta(days=365)
    start_date = end_date - timedelta(days=2*365)
    
    parent_categories = []
    parent_names = ["Электроника"]
    
    for name in parent_names:
        category = Category(
            name=name,
            description=fake.sentence(),
            parent_id=None,
            created_at=fake.date_time_between(start_date=start_date, end_date=end_date)
        )
        parent_categories.append(category)
        categories.append(category)
    
    session.add_all(parent_categories)
    session.commit()
    
    child_categories = []
    child_names = [
        "Смартфоны", "Ноутбуки", "Телевизоры", "Наушники"
    ]
    
    for name in child_names:
        category = Category(
            name=name,
            description=fake.sentence(),
            parent_id=random.choice([c.id for c in parent_categories]),
            created_at=fake.date_time_between(start_date=start_date, end_date=end_date)
        )
        child_categories.append(category)
        categories.append(category)
    
    session.add_all(child_categories)
    session.commit()
    return categories

def create_products(count=200, categories=None):
    products = []
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=365)
    
    brands = ["Samsung", "Apple", "Xiaomi", "Sony", "LG", "Philips", "Canon", "Nikon", "Asus", "Acer"]
    product_types = ["Смартфон", "Ноутбук", "Наушники", "Планшет", "Телевизор", "Фотокамера"]
    
    for i in range(count):
        try:
            product_name = f"{random.choice(brands)} {random.choice(product_types)} {random.randint(1, 15)}"
            
            product = Product(
                name=product_name,
                description=fake.text(max_nb_chars=200),
                price=round(random.uniform(100, 50000), 2),
                stock_quantity=random.randint(0, 150),
                category_id=random.choice(categories).id,
                is_active=random.random() > 0.1,
                created_at=fake.date_time_between(start_date=start_date, end_date=end_date)
            )
            products.append(product)
        except Exception as e:
            print(f"Ошибка при создании товара {i}: {e}")
            continue
    
    # Добавляем партиями по 50 товаров
    for i in range(0, len(products), 50):
        batch = products[i:i+50]
        session.add_all(batch)
        session.commit()
    
    return products

def create_orders(users, count=500):
    orders = []
    statuses = ['обработка', 'отправленный', 'доставлен', 'отмененный']
    status_weights = [0.2, 0.3, 0.35, 0.05]
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=180)
    
    for i in range(count):
        try:
            user = random.choice(users)
            order_date = fake.date_time_between(start_date=start_date, end_date=end_date)
            
            order = Order(
                user_id=user.id,
                status=random.choices(statuses, weights=status_weights)[0],
                total_amount=0, 
                shipping_address=fake.address(),
                created_at=order_date,
                updated_at=order_date
            )
            orders.append(order)
        except Exception as e:
            print(f"Ошибка при создании заказа {i}: {e}")
            continue
    
    for i in range(0, len(orders), 100):
        batch = orders[i:i+100]
        session.add_all(batch)
        session.commit()
    
    return orders

def create_order_items(orders, products):
    order_items_count = 0
    
    for i, order in enumerate(orders):
        try:
            total_amount = 0
            items_count = random.randint(1, 5)
            
            order_products = random.sample(products, min(items_count, len(products)))
            
            for product in order_products:
                quantity = random.randint(1, 3)
                price_variation = random.uniform(0.9, 1.1)
                price_at_time = round(float(product.price) * price_variation, 2)
                
                order_item = OrderItem(
                    order_id=order.id,
                    product_id=product.id,
                    quantity=quantity,
                    price_at_time=price_at_time,
                    created_at=order.created_at
                )
                total_amount += price_at_time * quantity
                session.add(order_item)
                order_items_count += 1

            order.total_amount = total_amount
            session.add(order)
            if i % 50 == 0:
                session.commit()
                
        except Exception as e:
            print(f"Ошибка при создании позиций для заказа {order.id}: {e}")
            session.rollback()
            continue
    
    session.commit()
    return order_items_count

def generate_sample_data():
    try:
        users = create_users(50, 3)
        categories = create_categories(10)
        products = create_products(100, categories)
        orders = create_orders(users, 200)
        order_items_count = create_order_items(orders, products)
        
        print(f"✓ Пользователей: {len(users)}")
        print(f"✓ Категорий: {len(categories)}")
        print(f"✓ Товаров: {len(products)}")
        print(f"✓ Заказов: {len(orders)}")
        print(f"✓ Позиций заказов: {order_items_count}")
        
    except Exception as e:
        session.rollback()
        print(f"Ошибка: {e}")
        import traceback
        traceback.print_exc()
    finally:
        session.close()

if __name__ == "__main__":
    generate_sample_data()