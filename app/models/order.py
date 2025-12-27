from ..extensions import db
from datetime import datetime

class Order(db.Model):
    __tablename__ = 'orders'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    status = db.Column(db.String(50), default='pending')
    total_amount = db.Column(db.Numeric(10, 2), nullable=False)
    shipping_address = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    items = db.relationship('OrderItem', backref='order', lazy=True)

    # класс для получения стастистики за определенный период
    @classmethod
    def get_sales_by_period(cls, days=30):
        from datetime import datetime, timedelta
        start_date = datetime.utcnow() - timedelta(days=days)
        
        # запрос к бд
        return db.session.query(
            func.date(cls.created_at).label('date'), # дата
            func.sum(cls.total_amount).label('total') # сумма продаж за дату
        ).filter(
            cls.created_at >= start_date, # с указанной датой
            cls.status == 'completed' # только завершенный заказы
        ).group_by(func.date(cls.created_at)).order_by('date').all() 

    # получение сводной статистики выручки
    @classmethod
    def get_revenue_stats(cls):
        return {
            'daily': cls.get_sales_by_period(1), # за последний день
            'weekly': cls.get_sales_by_period(7), # за последние 7 день
            'monthly': cls.get_sales_by_period(30) # за последние 30 день
        }