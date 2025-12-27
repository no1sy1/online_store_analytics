from ..extensions import db
from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

class User(db.Model, UserMixin):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(255))
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    orders = db.relationship('Order', backref='user', lazy=True)

    #  генерация хэша пароля с использованием pbfdf2
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    # проверка пароля
    def check_password(self, password):
        if self.password_hash.startswith('pbkdf2:'):
            result = check_password_hash(self.password_hash, password)
            return result
        else:
            result = self.password_hash == password
            return result

    # получение id пользователя в виде строки, нужен для работы с сессиями Flask-Login
    def get_id(self):
        return str(self.id)