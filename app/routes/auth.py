from flask import Blueprint, request, flash, redirect, url_for
from flask_login import login_user, logout_user, login_required, current_user
from ..extensions import db
from ..models.user import User

auth = Blueprint('auth', __name__)

@auth.route('/login', methods=['POST'])
def login():
    # получение данных из формы
    email = request.form.get('email')
    password = request.form.get('password')
    remember = request.form.get('remember') == 'on'

    # поиск пользователя в бд
    user = User.query.filter_by(email=email).first()
    
    if user:
        if user.check_password(password): # проверка пароля из модели user
            try:
                login_user(user, remember=remember)
                if user.is_admin:
                    return redirect('/admin/dashboard')
                else:
                    return redirect('/')
                    
            except Exception as e:
                flash(f'Ошибка при входе: {str(e)}', 'danger')
        else:
            flash('Неверный пароль', 'danger')
    else:
        flash('Пользователь не найден', 'danger')
    
    return redirect('/')

# маршрут для регистрации пользователя
@auth.route('/register', methods=['POST'])
def register():
    flash('Регистрация временно отключена', 'info')
    return redirect('/')

# маршрут для выхода из системы
@auth.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Вы успешно вышли из системы', 'info')
    return redirect('/')