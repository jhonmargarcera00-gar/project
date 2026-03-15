from operator import add # Importing the add function from the operator module for potential use in data processing
from flask import Blueprint, render_template, request, redirect, url_for # Importing necessary Flask components for routing and rendering templates
from .models import db, Categories, Order, Message, Product # Importing database instance and models for Categories, Order, Message, and Product
from .admin_routes import admin_login_required  # ensure admin-only access
from datetime import datetime # Importing datetime module for handling date and time operations

categories_route = Blueprint("categories", __name__, url_prefix="/admin") # Creating a Blueprint for category-related routes with an admin URL prefix

def get_widget_data(): 
    """Get analytics data for the admin widget"""
    today_orders = Order.query.filter(
        db.func.date(Order.date_created) == datetime.now().date()   # Filtering orders created today
    ).count() if hasattr(Order, 'date_created') else 0             # Safety check to ensure 'date_created' attribute exists
    total_messages = Message.query.count()  # Counting all messages
    total_products = Product.query.count()  # Counting all products
    return {    
        'today_orders': today_orders,    # Counting all orders
        'total_messages': total_messages,   # Counting all messages
        'total_products': total_products   # Counting all products
    }

@categories_route.route("/categories") # Route for displaying all categories
@admin_login_required
def categories():                           # Categories view function
    all_categories = Categories.query.all()     # Retrieving all categories from the database
    widget_data = get_widget_data()             # Getting widget data for analytics
    return render_template("admin/categories.html", categories=all_categories, **widget_data) # Rendering the categories template with the retrieved data

@categories_route.route("/category/add", methods=["GET", "POST"])  # Route for adding a new category
@admin_login_required
def categories_add():       # Categories add view function
    if request.method == "POST":        # Handling POST request for adding a category
        name = request.form.get("name") # Getting the category name from the form
        description = request.form.get("description") # Getting the category description from the form
        
        if name:
            new_category = Categories(name=name, description=description) # Creating a new Categories instance
            db.session.add(new_category) # Adding the new category to the database session
            db.session.commit() # Committing the session to save the new category
            return redirect(url_for("categories.categories")) # Redirecting to the categories list after adding
    
    widget_data = get_widget_data() # Getting widget data for analytics
    return render_template("admin/categories-add.html", **widget_data) # Rendering the add category template with widget data

@categories_route.route("/category/edit/<int:id>", methods=["GET", "POST"]) # Route for editing an existing category
@admin_login_required
def edit_categories(id): # Categories edit view function
    category = Categories.query.get_or_404(id) # Retrieving the category by ID or returning 404 if not found
    
    if request.method == "POST": # Handling POST request for editing a category
        category.name = request.form.get("name", category.name) # Updating the category name
        category.description = request.form.get("description", category.description) # Updating the category description
        db.session.commit()     # Committing the session to save changes
        return redirect(url_for("categories.categories")) # Redirecting to the categories list after editing
    
    widget_data = get_widget_data() # Getting widget data for analytics
    return render_template("admin/categories-edit.html", category=category, **widget_data)  # Rendering the edit category template with the category data and widget data

@categories_route.route("/category/delete/<int:id>", methods=["POST"]) # Route for deleting a category
@admin_login_required
def delete_categories(id): # Categories delete view function
    category = Categories.query.get_or_404(id) # Retrieving the category by ID or returning 404 if not found
    db.session.delete(category) # Deleting the category from the database session
    db.session.commit() # Committing the session to save changes
    return redirect(url_for("categories.categories")) # Redirecting to the categories list after deletion


