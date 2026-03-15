from flask import Flask     # Kinukuha ang Flask para makagawa ng web application.
from .models import db      # magha-handle ng tables, magco-connect sa database
import os  # Importing the os module for operating system interactions

def create_app():           # Gumagawa tayo ng factory function
    template_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'templates'))
    app = Flask(__name__, template_folder=template_dir)   # ina-instantiate ang flash application
    # Security: secret key required for session handling. Prefer setting via environment variable in production.
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev_secret_key')
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///site.db'  # Database configuration
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False  # Disabling SQLAlchemy track modifications for performance
    # Ensure central upload directories exist so uploaded images are persisted
    uploads_base = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
    profile_folder = os.path.join(uploads_base, 'profile_pics')
    message_folder = os.path.join(uploads_base, 'message_images')
    product_folder = os.path.join(uploads_base, 'products')
    for p in (uploads_base, profile_folder, message_folder, product_folder):
        os.makedirs(p, exist_ok=True)

    app.config['UPLOADS_BASE'] = uploads_base
    app.config['PROFILE_PICS_FOLDER'] = profile_folder
    app.config['MESSAGE_UPLOAD_FOLDER'] = message_folder
    app.config['PRODUCT_UPLOAD_FOLDER'] = product_folder
               
    db.init_app(app)        # I-initialize ang database sa application context

    from .admin_routes import admin_route # Inaangkat ang admin routes blueprint
    from .user_routes import user_route   # Inaangkat ang user routes blueprint
    from .categories_routes import categories_route # Inaangkat ang categories routes blueprint
    from .product_routes import product_routes # Inaangkat ang product routes blueprint

    app.register_blueprint(admin_route) # nire-register ang admin blueprint sa application
    app.register_blueprint(user_route)  # nire-register ang user blueprint sa application
    app.register_blueprint(categories_route)  # nire-register ang categories blueprint sa application
    app.register_blueprint(product_routes)  # nire-register ang product blueprint sa application

    return app              # ibabalik ang application instance






