from flask import Flask

from config import Config
from app.extensions import db, migrate


def create_app(config_class=Config):
    app = Flask(__name__)

    app.config.from_object(config_class)

    # Инициализация расширений
    db.init_app(app)
    migrate.init_app(app, db)

    # Импорт моделей
    from app import models

    # Регистрация маршрутов
    from app.routes.home import home_bp
    from app.routes.facilities import facilities_bp
    from app.routes.admin import admin_bp

    app.register_blueprint(home_bp)
    app.register_blueprint(facilities_bp)
    app.register_blueprint(admin_bp)

    return app
