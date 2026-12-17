from flask import Flask, render_template, request
from flask_wtf.csrf import CSRFError

from config import Config
from app.extensions import csrf, db, migrate


def create_app(config_class=Config):
    app = Flask(__name__)

    app.config.from_object(config_class)

    # Инициализация расширений
    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)

    @app.errorhandler(CSRFError)
    def csrf_error(error):
        message = ("Не удалось проверить форму. Скопируйте введённые данные, "
                   "обновите страницу и повторите действие.")
        if (request.blueprint == "facilities" or request.args.get("fragment") == "1"
                or request.args.get("related") == "1"):
            return {"message": message}, 400
        return render_template("csrf_error.html", message=message), 400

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
