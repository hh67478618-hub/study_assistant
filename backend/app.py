"""Flask 应用入口。

启动后自动建表，并托管前端静态文件（../frontend）。
运行：python app.py，浏览器访问 http://127.0.0.1:5000
"""

import os

from flask import Flask

from config import Config
import db

FRONTEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'frontend'))


def create_app():
    app = Flask(__name__, static_folder=FRONTEND_DIR, static_url_path='')
    app.config.from_object(Config)

    # 确保上传目录存在
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    db.init_app(app)
    db.init_db(app)

    from routes.documents import documents_bp
    from routes.chat import chat_bp
    from routes.quiz import quiz_bp
    from routes.progress import progress_bp
    from routes.reports import reports_bp
    from routes.review import review_bp
    from routes.daily import daily_bp
    from routes.settings import settings_bp

    app.register_blueprint(documents_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(quiz_bp)
    app.register_blueprint(progress_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(review_bp)
    app.register_blueprint(daily_bp)
    app.register_blueprint(settings_bp)

    @app.route('/')
    def index():
        return app.send_static_file('index.html')

    return app


app = create_app()


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=True)

