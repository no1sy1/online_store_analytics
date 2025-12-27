from flask import Blueprint, render_template, jsonify, Response, request, redirect, url_for
from flask_login import login_required, current_user
from ..extensions import db
from ..models.user import User
from ..models.product import Product
from ..models.category import Category
from ..models.order import Order
from ..models.order_item import OrderItem
from sqlalchemy import func, extract, desc
from datetime import datetime, timedelta
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import io
import base64
import numpy as np
import csv

admin = Blueprint('admin', __name__, url_prefix='/admin')

# проверка прав администратора
def admin_required(f):
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect('/')
        
        if not current_user.is_admin:
            return redirect('/')
        
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function


# класс для анализа данных
class DashboardAnalyzer:
    def __init__(self):
        # создание DF
        self.df_orders = None
        self.df_users = None
        self.df_products = None
        
    # загрузка из бд в DF
    def load_data(self):
        try:
            # загрузка данных о заказах к таблице пользователей
            orders_data = db.session.query(
                Order.id,
                Order.user_id,
                Order.total_amount,
                Order.status,
                Order.created_at,
                User.full_name,
                User.email
            ).join(User, Order.user_id == User.id).all()
            
            # преоброзование в DF
            self.df_orders = pd.DataFrame([{
                'order_id': o.id,
                'user_id': o.user_id,
                'total_amount': float(o.total_amount) if o.total_amount else 0.0,
                'status': o.status or 'unknown',
                'created_at': o.created_at,
                'user_name': o.full_name,
                'user_email': o.email
            } for o in orders_data])
            
            # загрузка данных о пользователе
            users_data = User.query.all()
            
            if users_data:
                users_list = []
                for u in users_data:
                    user_dict = {
                        'user_id': u.id,
                        'email': u.email,
                        'full_name': u.full_name,
                        'created_at': u.created_at,
                        'is_admin': u.is_admin if hasattr(u, 'is_admin') else False
                    }
                    users_list.append(user_dict)
                
                self.df_users = pd.DataFrame(users_list)
            else:
                self.df_users = pd.DataFrame()
            
            # загрузка данных о товарах
            products_query = db.session.query(
                Product.id,
                Product.name,
                Product.price,
                Product.stock_quantity,
                Product.is_active,
                Category.name.label('category_name'),
                func.coalesce(func.sum(OrderItem.quantity), 0).label('total_sold'), # подсчет общего кол-во товаров
                func.coalesce(func.sum(OrderItem.quantity * OrderItem.price_at_time), 0).label('total_revenue') # подсчет выручки по товару
            ).join(Category, Product.category_id == Category.id
            ).outerjoin(OrderItem, Product.id == OrderItem.product_id
            ).group_by(Product.id, Product.name, Product.price, Product.stock_quantity, Product.is_active, Category.name)
            
            products_data = products_query.all()
            
            if products_data:
                products_list = []
                for p in products_data:
                    product_dict = {
                        'product_id': p.id,
                        'product_name': p.name,
                        'price': float(p.price) if p.price else 0,
                        'stock_quantity': p.stock_quantity,
                        'is_active': p.is_active,
                        'category': p.category_name,
                        'total_sold': p.total_sold or 0,
                        'total_revenue': float(p.total_revenue) if p.total_revenue else 0
                    }
                    products_list.append(product_dict)
                
                self.df_products = pd.DataFrame(products_list)
            else:
                self.df_products = pd.DataFrame()
            
            return True
            
        except Exception as e:
            print(f"Ошибка загрузки данных: {e}")
            return False
    
    # расчет ключевых метрик
    def get_key_metrics(self):
        if self.df_orders is None:
            self.load_data()
        
        revenue_statuses = ['отмененный', 'обработка', 'доставлен', 'отправленный']
        
        if self.df_orders is not None and not self.df_orders.empty:
            existing_statuses = self.df_orders['status'].unique()
            valid_revenue_statuses = [status for status in revenue_statuses 
                                    if status in existing_statuses]
            
            if not valid_revenue_statuses:
                cancel_statuses = ['отмененный']
                valid_revenue_statuses = [status for status in existing_statuses 
                                        if status not in cancel_statuses and status != 'unknown']
            
            if valid_revenue_statuses:
                revenue_orders = self.df_orders[self.df_orders['status'].isin(valid_revenue_statuses)]
                total_revenue = revenue_orders['total_amount'].sum()
                avg_order_value = revenue_orders['total_amount'].mean() if len(revenue_orders) > 0 else 0
            else:
                total_revenue = self.df_orders['total_amount'].sum()
                avg_order_value = self.df_orders['total_amount'].mean() if len(self.df_orders) > 0 else 0
        else:
            total_revenue = 0
            avg_order_value = 0
        
        total_users = len(self.df_users) if self.df_users is not None and not self.df_users.empty else 0
        total_products = len(self.df_products) if self.df_products is not None and not self.df_products.empty else 0
        total_orders = len(self.df_orders) if self.df_orders is not None and not self.df_orders.empty else 0
        
        metrics = {
            'total_users': total_users,
            'total_products': total_products,
            'total_orders': total_orders,
            'total_revenue': total_revenue,
            'avg_order_value': avg_order_value
        }
        
        return metrics

    # создание графика выручки по дням
    def create_revenue_chart(self):
        if self.df_orders is None:
            self.load_data()
        
        if self.df_orders is None or self.df_orders.empty:
            return self._create_empty_chart("Нет данных о продажах")
        
        # фильтрация статусов
        revenue_statuses = ['обработка', 'доставлен', 'отправленный']
        existing_statuses = self.df_orders['status'].unique()
        valid_revenue_statuses = [status for status in revenue_statuses 
                                if status in existing_statuses]
        
        if not valid_revenue_statuses:
            cancel_statuses = ['отмененный']
            valid_revenue_statuses = [status for status in existing_statuses 
                                    if status not in cancel_statuses and status != 'unknown']
        
        # фильтрация заказов
        if valid_revenue_statuses:
            revenue_orders = self.df_orders[self.df_orders['status'].isin(valid_revenue_statuses)]
        else:
            revenue_orders = self.df_orders
        
        if revenue_orders.empty:
            return self._create_empty_chart("Нет данных о выручке")
        
        # группировка по дате и расчет ежедневного выручки
        revenue_orders = revenue_orders.copy()
        revenue_orders['date'] = pd.to_datetime(revenue_orders['created_at']).dt.date
        daily_revenue = revenue_orders.groupby('date')['total_amount'].sum()
        
        if daily_revenue.empty:
            return self._create_empty_chart("Нет данных о выручке по дням")
        
        # создание графика
        plt.figure(figsize=(10, 6))
        plt.plot(daily_revenue.index, daily_revenue.values, marker='o', linewidth=2, color='#3498db')
        plt.title('Выручка по дням', fontsize=16, fontweight='bold', pad=20)
        plt.xlabel('Дата')
        plt.ylabel('Выручка (руб)')
        plt.xticks(rotation=45)
        plt.grid(True, alpha=0.3)
        plt.tight_layout()
        
        return self._plot_to_base64()

    # содание графика топ-10 товаров
    def create_top_products_chart(self):
        if self.df_products is None:
            self.load_data()
        
        # фильтрация проданных товаров
        if self.df_products is None or self.df_products.empty:
            return self._create_empty_chart("Нет данных о товарах")
        
        sold_products = self.df_products[self.df_products['total_sold'] > 0]
        
        if sold_products.empty:
            return self._create_empty_chart("Нет данных о продажах товаров")
        
        # выбор топ 10 товаров
        top_products = sold_products.nlargest(10, 'total_sold')
        
        # создание диаграммы
        plt.figure(figsize=(10, 6))
        colors = plt.cm.viridis(np.linspace(0, 1, len(top_products)))
        bars = plt.barh(range(len(top_products)), top_products['total_sold'], color=colors)
        
        plt.yticks(range(len(top_products)), top_products['product_name'])
        plt.xlabel('Количество продаж')
        plt.title('Топ 10 товаров по продажам', fontsize=16, fontweight='bold', pad=20)
        plt.gca().invert_yaxis()
        
        # добавление значений на столбцы
        for bar, value in zip(bars, top_products['total_sold']):
            plt.text(bar.get_width() + 0.1, bar.get_y() + bar.get_height()/2, 
                    f'{int(value)}', ha='left', va='center')
        
        plt.tight_layout()
        return self._plot_to_base64()

    # создание графика регистрации пользователей по месяцам
    def create_user_metrics_chart(self):
        if self.df_users is None:
            self.load_data()
        
        if self.df_users is None or self.df_users.empty:
            return self._create_empty_chart("Нет данных о пользователях")
        
        # группировка пользователей по месяцу
        self.df_users['join_month'] = pd.to_datetime(self.df_users['created_at']).dt.to_period('M')
        monthly_users = self.df_users.groupby('join_month').size()
        
        # создание диаграммы
        plt.figure(figsize=(10, 6))
        monthly_users.plot(kind='bar', color='#2ecc71')
        plt.title('Новые пользователи по месяцам', fontsize=16, fontweight='bold', pad=20)
        plt.xlabel('Месяц')
        plt.ylabel('Количество пользователей')
        plt.xticks(rotation=45)
        plt.tight_layout()
        
        return self._plot_to_base64()
    
    # cоздание круговой диаграммы
    def create_order_status_chart(self):
        if self.df_orders is None:
            self.load_data()
        
        if self.df_orders is None or self.df_orders.empty:
            return self._create_empty_chart("Нет данных о заказах")
        
        # подсчет кол-ва заказов по статусам
        status_counts = self.df_orders['status'].value_counts()
        
        # создание диаграммы
        plt.figure(figsize=(8, 8))
        colors = ['#2ecc71', '#f39c12', '#e74c3c', '#3498db']
        plt.pie(status_counts.values, labels=status_counts.index, autopct='%1.1f%%', 
                colors=colors[:len(status_counts)], startangle=90)
        plt.title('Статусы заказов', fontsize=16, fontweight='bold', pad=20)
        
        return self._plot_to_base64()

    # получение послених заказов
    def get_recent_orders(self, limit=10):
        if self.df_orders is None:
            self.load_data()
        
        if self.df_orders is None or self.df_orders.empty:
            return []
        
        # сортировка по дате
        recent_orders = self.df_orders.nlargest(limit, 'created_at')
        return recent_orders.to_dict('records')

    # получение аналитики по пользователям
    def get_users_analytics(self):
        if self.df_users is None or self.df_orders is None:
            self.load_data()
        
        thirty_days_ago = datetime.now() - timedelta(days=30)
        
        # новые пользователи за последние 30 дней
        new_users_count = db.session.query(func.count(User.id)).filter(
            User.created_at >= thirty_days_ago
        ).scalar() or 0
        
        user_metrics = {
            'total': len(self.df_users) if self.df_users is not None and not self.df_users.empty else 0,
            'with_orders': len(self.df_orders['user_id'].unique()) if self.df_orders is not None and not self.df_orders.empty else 0,
            'new_this_month': new_users_count,
            'admins': len(self.df_users[self.df_users['is_admin'] == True]) if self.df_users is not None and not self.df_users.empty else 0
        }
        
        # создание графика регистрации
        registration_chart = self.create_registration_chart()
        
        return user_metrics, registration_chart

    # аналитика по товарам
    def get_products_analytics(self):
        if self.df_products is None:
            self.load_data()
        
        if self.df_products is not None and not self.df_products.empty:
            product_metrics = {
                'total': len(self.df_products),
                'active': len(self.df_products[self.df_products['is_active'] == True]),
                'out_of_stock': len(self.df_products[self.df_products['stock_quantity'] == 0]),
                'low_stock': len(self.df_products[self.df_products['stock_quantity'] < 10])
            }
            
            # получение топ 5 самых продоваемых товаров
            top_selling_products = self.df_products.nlargest(5, 'total_sold').to_dict('records')
        else:
            product_metrics = {'total': 0, 'active': 0, 'out_of_stock': 0, 'low_stock': 0}
            top_selling_products = []
        
        # создание графиков
        top_products_chart = self.create_top_products_chart()
        categories_chart = self.create_categories_chart()
        
        return product_metrics, top_selling_products, top_products_chart, categories_chart

    # создание графика регистрации пользователей
    def create_registration_chart(self):
        if self.df_users is None:
            self.load_data()
        
        if self.df_users is None or self.df_users.empty:
            return self._create_empty_chart("Нет данных о пользователях")
        
        # группировака по месяцам
        self.df_users['join_month'] = pd.to_datetime(self.df_users['created_at']).dt.to_period('M')
        monthly_registrations = self.df_users.groupby('join_month').size()
        
        plt.figure(figsize=(10, 6))
        monthly_registrations.plot(kind='bar', color='#3498db')
        plt.title('Регистрации пользователей по месяцам', fontsize=14, fontweight='bold')
        plt.xlabel('Месяц')
        plt.ylabel('Количество регистраций')
        plt.xticks(rotation=45)
        plt.tight_layout()
        
        return self._plot_to_base64()

    # преобразование графика в base64
    def _plot_to_base64(self):
        img = io.BytesIO()
        plt.savefig(img, format='png', dpi=100, bbox_inches='tight', facecolor='white')
        img.seek(0)
        chart_url = base64.b64encode(img.getvalue()).decode()
        plt.close()
        return f"data:image/png;base64,{chart_url}"

analyzer = DashboardAnalyzer()

# главная страница админ панели
@admin.route('/')
@admin.route('/dashboard')
@admin_required
def dashboard():
    analyzer.load_data() # загрузка данныз
    
    metrics = analyzer.get_key_metrics() # получение метрик
    
    # создание всех графиков для дашборда
    revenue_chart = analyzer.create_revenue_chart()
    top_products_chart = analyzer.create_top_products_chart()
    user_metrics_chart = analyzer.create_user_metrics_chart()
    order_status_chart = analyzer.create_order_status_chart()
    
    recent_orders = analyzer.get_recent_orders() # получение последних заказов
    
    return render_template('admin_dashboard/index.html',
                         metrics=metrics,
                         revenue_chart=revenue_chart,
                         top_products_chart=top_products_chart,
                         user_metrics_chart=user_metrics_chart,
                         order_status_chart=order_status_chart,
                         recent_orders=recent_orders)

# страница информация о пользователях 
@admin.route('/users')
@admin_required
def users_analytics():
    analyzer.load_data()
    user_metrics, registration_chart = analyzer.get_users_analytics()
    
    users_list = User.query.order_by(User.created_at.desc()).all() # информация о пользователях
    
    # добавление кол-во заказов к каждому пользователю
    for user in users_list:
        user.order_count = Order.query.filter_by(user_id=user.id).count()
    
    return render_template('admin_dashboard/users.html',
                         user_metrics=user_metrics,
                         users_list=users_list,
                         registration_chart=registration_chart)

# импорт в csv 
@admin.route('/users/export-csv')
@admin_required
def export_users_csv():
    try:
        # запрос данных пользователей
        users_data = db.session.query(
            User.id,
            User.email,
            User.full_name,
            User.created_at,
            User.is_admin,
            func.count(Order.id).label('order_count'),
            func.coalesce(func.sum(Order.total_amount), 0).label('total_spent')
        ).outerjoin(Order, User.id == Order.user_id
        ).group_by(User.id, User.email, User.full_name, User.created_at, User.is_admin).all()
        
        #создание csv
        output = io.StringIO()
        writer = csv.writer(output)
        
        # запись данных
        writer.writerow([
            'ID', 'Email', 'Имя', 'Дата регистрации', 
            'Статус', 'Количество заказов', 'Общая сумма заказов (руб)'
        ])
        
        for user in users_data:
            status = 'Администратор' if user.is_admin else 'Пользователь'
            writer.writerow([
                user.id,
                user.email,
                user.full_name or 'Не указано',
                user.created_at.strftime('%Y-%m-%d %H:%M:%S') if user.created_at else 'N/A',
                status,
                user.order_count,
                f"{float(user.total_spent):.2f}"
            ])
        # создание http ответа c csv файлом
        response = Response(
            output.getvalue(),
            mimetype="text/csv",
            headers={
                "Content-Disposition": f"attachment;filename=users_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            }
        )
        
        return response
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500