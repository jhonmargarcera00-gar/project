from flask import Blueprint, render_template, request, redirect, url_for # Importing necessary Flask components for routing and rendering templates
from werkzeug.utils import secure_filename      # Importing secure_filename for safely handling file uploads
from .models import db, Product, Order, Message, Categories # Importing database instance and models for Product, Order, Message, and Categories
from .admin_routes import admin_login_required  # decorator to protect admin routes
from datetime import datetime   # Importing datetime module for handling date and time operations
import os   # Importing os module for file system operations

product_routes = Blueprint("products", __name__, url_prefix="/admin")   # Creating a Blueprint for product-related routes with an admin URL prefix

UPLOAD_FOLDER = 'app/static/uploads'    # Directory to store uploaded product images
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}  # Allowed file extensions for uploads

if not os.path.exists(UPLOAD_FOLDER):   # Create the upload folder if it doesn't exist
    os.makedirs(UPLOAD_FOLDER)      # Making the upload directory

def allowed_file(filename):     # Function to check if the uploaded file has an allowed extension
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS # Checking file extension

def get_widget_data():      
    """Get analytics data for the admin widget"""
    today_orders = Order.query.filter(      # Filtering orders created today
        db.func.date(Order.order_date) == datetime.now().date()
    ).count() if hasattr(Order, 'order_date') else 0       # Safety check to ensure 'order_date' attribute exists
    total_messages = Message.query.count()  # Counting all messages
    total_products = Product.query.count()  # Counting all products
    return {
        'today_orders': today_orders,   # Counting all orders
        'total_messages': total_messages,   # Counting all messages
        'total_products': total_products    # Counting all products
    }

@product_routes.route("/products")  # Route for displaying all products
@admin_login_required
def products():                          # Products view function
    search_query = request.args.get('search', '').strip()
    if search_query:
        # search by id or name
        if search_query.isdigit():
            all_products = Product.query.filter((Product.id == int(search_query)) | (Product.name.ilike(f"%{search_query}%"))).all()
        else:
            all_products = Product.query.filter(Product.name.ilike(f"%{search_query}%")).all()
    else:
        all_products = Product.query.all()   # Retrieving all products from the database

    widget_data = get_widget_data()            # Getting widget data for analytics
    return render_template("admin/products.html", products=all_products, search_query=search_query, **widget_data) # Rendering the products template with the retrieved data

@product_routes.route("/product/add", methods=["GET", "POST"])  # Route for adding a new product
@admin_login_required
def add_product():     # Add product view function
    if request.method == "POST":    # Handling POST request for adding a product
        name = request.form.get("name")  # Getting the product name from the form
        description = request.form.get("description", "")  # Getting product description
        category_id = request.form.get("category")  # Getting product category ID
        
        # Get sizes and prices arrays
        sizes = request.form.getlist("sizes[]")
        prices = request.form.getlist("prices[]")
        
        image_file = request.files.get("image") # Getting the uploaded image file from the form
        image_filename = None   # Initializing image filename variable
        
        if image_file and allowed_file(image_file.filename):    # Checking if the file is allowed
            filename = secure_filename(image_file.filename)  # Securing the filename
            filename = f"{int(__import__('time').time())}_{filename}"   # Prepending timestamp to filename for uniqueness
            image_file.save(os.path.join(UPLOAD_FOLDER, filename))  # Saving the file to the upload folder
            image_filename = f"uploads/{filename}"  # Storing the relative path for database
        
        if name and sizes and prices:   # Ensuring name, sizes and prices are provided
            try:
                # Create variants from sizes and prices
                variants = []
                for size, price in zip(sizes, prices):
                    if price:  # Only add if price is provided
                        variants.append({
                            'size': size or 'Regular',
                            'price': float(price)
                        })
                
                new_product = Product(
                    name=name, 
                    price=float(prices[0]) if prices[0] else 0,  # Use first price as default
                    image=image_filename,
                    variants=variants,
                    category_id=int(category_id) if category_id else None  # Set category_id
                )  # Creating a new Product instance
                db.session.add(new_product) # Adding the new product to the database session
                db.session.commit() # Committing the session to save the new product
                return redirect(url_for("products.products"))   # Redirecting to the products list after adding
            except (ValueError, IndexError):  # Handling invalid input
                pass    # You might want to add error handling here
    
    categories = Categories.query.all()  # Get all categories
    widget_data = get_widget_data() # Getting widget data for analytics
    return render_template("admin/product-add.html", categories=categories, **widget_data) # Rendering the add product template with widget data

@product_routes.route("/product/edit/<int:id>", methods=["GET", "POST"])    # Route for editing an existing product
@admin_login_required
def edit_product(id):   # Edit product view function
    product = Product.query.get_or_404(id)  # Retrieving the product by ID or returning 404 if not found
    
    if request.method == "POST":    # Handling POST request for editing a product
        product.name = request.form.get("name", product.name)   # Updating the product name
        
        # Get sizes and prices arrays
        sizes = request.form.getlist("sizes[]")
        prices = request.form.getlist("prices[]")
        
        # Update variants
        if sizes and prices:
            variants = []
            for size, price in zip(sizes, prices):
                if price:  # Only add if price is provided
                    variants.append({
                        'size': size or 'Regular',
                        'price': float(price)
                    })
            product.variants = variants
            product.price = float(prices[0]) if prices[0] else product.price  # Update default price
        
        image_file = request.files.get("image") # Getting the uploaded image file from the form
        if image_file and allowed_file(image_file.filename):    # Checking if the file is allowed
            filename = secure_filename(image_file.filename) # Securing the filename
            filename = f"{int(__import__('time').time())}_{filename}"   # Prepending timestamp to filename for uniqueness
            image_file.save(os.path.join(UPLOAD_FOLDER, filename))  # Saving the file to the upload folder
            product.image = f"uploads/{filename}"   # Updating the product image path
        
        db.session.commit() # Committing the session to save changes
        return redirect(url_for("products.products"))   # Redirecting to the products list after editing
    
    widget_data = get_widget_data() # Getting widget data for analytics
    return render_template("admin/edit_product.html", product=product, **widget_data)   # Rendering the edit product template with the product data and widget data

@product_routes.route("/product/delete/<int:id>", methods=["POST"]) # Route for deleting a product
@admin_login_required
def delete_product(id):  # Delete product view function
    product = Product.query.get_or_404(id)  # Retrieving the product by ID or returning 404 if not found
    db.session.delete(product)  # Deleting the product from the database session
    db.session.commit() # Committing the session to save changes
    return redirect(url_for("products.products"))   # Redirecting to the products list after deletion

