from flask import Flask
from app.config import Config

def create_app(config_class=Config):
    app = Flask(__name__, 
                static_url_path='', 
                static_folder='../templates/static', 
                template_folder='../templates')
                
    app.config.from_object(config_class)

    from app.routes import main
    app.register_blueprint(main)

    return app
