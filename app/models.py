from flask_sqlalchemy import SQLAlchemy 

db = SQLAlchemy()  # Paglikha ng SQLAlchemy instance

class User(db.Model):  # Defining the User model class
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)  # Username field, unique and required
    email = db.Column(db.String(120), unique=True, nullable=False)  # Email field, unique and required
    password = db.Column(db.String(255), nullable=False)  # Password field for authentication
    profile_pic = db.Column(db.String(255), nullable=True, default=None)  # Profile picture file path
    created_at = db.Column(db.DateTime, default=db.func.now())  # Account creation date
    messages = db.relationship('Message', backref='sender_user_obj', foreign_keys='Message.sender_id')

class Admin(db.Model):  # Defining the Admin model class
    id = db.Column(db.Integer, primary_key=True)  # Primary key for the Admin model
    name = db.Column(db.String(80), unique=True, nullable=False)  # Name field, unique and required
    password = db.Column(db.String(255), nullable=False)  # Hashed password
    role = db.Column(db.String(50), nullable=False)  # Role field, required

    def check_password(self, raw_password):
        from werkzeug.security import check_password_hash
        return check_password_hash(self.password, raw_password)

class Product(db.Model):  # Defining the Product model class
    id = db.Column(db.Integer, primary_key=True)  # Primary key for the Product model
    name = db.Column(db.String(100), nullable=False)  # Name field, required
    price = db.Column(db.Float, nullable=False)  # Price field, required
    image = db.Column(db.String(255), nullable=True)  # Image field, optional
    variants = db.Column(db.JSON, nullable=True)  # Variants field for storing sizes and prices
    category_id = db.Column(db.Integer, db.ForeignKey('categories.id'), nullable=True)  # Foreign key to Categories table

class Categories(db.Model):  # Defining the Categories model class
    id = db.Column(db.Integer, primary_key = True)  # Primary key for the Categories model
    name = db.Column(db.String(100), nullable = False)  # Name field, required
    description = db.Column(db.String(255))  # Description field, optional

class Order(db.Model):  # Defining the Order model class
    id = db.Column(db.Integer, primary_key=True)
    customer_name = db.Column(db.String(100), nullable=False)  # Customer name field, required
    product_name = db.Column(db.String(100), nullable=False)  # Product name field, required
    quantity = db.Column(db.Integer, nullable=False)  # Quantity field, required
    total_price = db.Column(db.Float, nullable=False)  # Total price field, required
    order_date = db.Column(db.DateTime, default=db.func.now())  # Order date field, defaults to current time
    status = db.Column(db.String(50), default="Pending")  # Status field, defaults to "Pending"
    
class Message(db.Model):  # Defining the Message model class
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)  # User who sent the message
    recipient_id = db.Column(db.Integer, nullable=True)  # Recipient ID (user or admin)
    conversation_id = db.Column(db.String(100), nullable=False, default="default")  # Conversation ID field, required, defaults to "default"
    sender_name = db.Column(db.String(100), nullable=False)  # Sender name field, required
    sender_type = db.Column(db.String(20), default="customer")  # Sender type field, defaults to "customer" or "admin"
    content = db.Column(db.Text, nullable=False)  # Message content field, required
    message_content = db.Column(db.Text, nullable=True)  # Legacy field for compatibility
    created_at = db.Column(db.DateTime, default=db.func.now())  # Created at field, defaults to current time
    is_read = db.Column(db.Boolean, default=False)  # Is read field, defaults to False
    message_type = db.Column(db.String(20), default="text")  # Type of message (text, order_notification, etc.)

class Cart(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=db.func.now())
    items = db.relationship('CartItem', backref='cart', cascade='all, delete-orphan')

class CartItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    cart_id = db.Column(db.Integer, db.ForeignKey('cart.id'), nullable=False)
    product_id = db.Column(db.Integer, nullable=True)
    name = db.Column(db.String(200), nullable=False)
    size = db.Column(db.String(50), nullable=True)
    price = db.Column(db.Float, nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    # store image URL so we can preserve and transmit product pictures when
    # synchronizing the cart and during checkout
    image = db.Column(db.String(255), nullable=True)

