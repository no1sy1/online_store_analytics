from flask import Flask
from flask_login import LoginManager
from .extensions import db, migrate
from .config import Config

from .routes.admin_dashboard import admin
from .routes.main import main
from .routes.auth import auth

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)


    login_manager = LoginManager()
    login_manager.login_view = 'main.index' # маршрут, если пользователь не авторизован
    login_manager.init_app(app) 

    @login_manager.user_loader
    def load_user(user_id):
        from .models.user import User
        return User.query.get(int(user_id)) # загрузка пользователя из бд по ID


    # регистрация blueprint
    app.register_blueprint(main)
    app.register_blueprint(admin)
    app.register_blueprint(auth)

    db.init_app(app)
    migrate.init_app(app, db)

    with app.app_context():
        db.create_all()

    return app