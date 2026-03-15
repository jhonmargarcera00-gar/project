from flask import Blueprint, render_template, request, redirect, url_for, session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from .models import db, User, Product, Order, Message, Cart, CartItem, Categories
from datetime import datetime
import os

# Normalize image path before storing or rendering in messages
def normalize_image_url(image_path):
    if not image_path:
        return None
    img = str(image_path).strip()
    # replace backslashes
    img = img.replace('\\\\', '/').replace('\\', '/')
    # trim surrounding quotes
    img = img.strip('"\'"')

    # if already absolute http(s) or already starts with /static, keep
    if img.startswith('http://') or img.startswith('https://'):
        return img
    if img.startswith('/static/'):
        return img
    if img.startswith('static/'):
        return '/' + img

    # If path looks like an absolute Windows path or contains drive letter, try to find the basename
    try:
        basename = os.path.basename(img)
        if not basename:
            return None
        # check uploads/products
        possible = os.path.join(os.path.dirname(__file__), 'static', 'uploads', 'products', basename)
        if os.path.exists(possible):
            return url_for('static', filename=f'uploads/products/{basename}')
        # check uploads/message_images
        possible2 = os.path.join(os.path.dirname(__file__), 'static', 'uploads', 'message_images', basename)
        if os.path.exists(possible2):
            return url_for('static', filename=f'uploads/message_images/{basename}')
        # otherwise, fallback to /static/uploads/<basename>
        return f"/static/uploads/{basename}"
    except Exception:
        return img

user_route = Blueprint("user", __name__)

# Configuration for file uploads
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'uploads', 'profile_pics')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

# Create upload folder if it doesn't exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Folder for message images
MESSAGE_UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'uploads', 'message_images')
os.makedirs(MESSAGE_UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Route for home/index page
@user_route.route("/")
def index():
    all_products = Product.query.all()
    return render_template("templates/Index.html", products=all_products)

# Route for menu/products page
@user_route.route("/menu")
def menu(): 
    all_products = Product.query.all()
    all_categories = Categories.query.all()
    return render_template("templates/Menu.html", products=all_products, categories=all_categories)


# Route used by the "Shop Now" button - require login before showing full menu
@user_route.route("/shop")
def shop():
    if 'user_id' not in session:
        return redirect(url_for("user.login"))
    return redirect(url_for("user.menu"))

# Route for viewing cart
@user_route.route("/cart")
def cart(): 
    return render_template("templates/Add to cart.html")

# Route for checkout
@user_route.route("/checkout", methods=["GET", "POST"])
def checkout():
    if request.method == "POST":
        import json
        full_name = request.form.get("fullName")
        contact_number = request.form.get("contactNumber")
        delivery_address = request.form.get("deliveryAddress")
        payment_method = request.form.get("paymentMethod")
        cart_data = request.form.get("cart_data")
        
        if not all([full_name, contact_number, delivery_address, payment_method]):
            return render_template("templates/Check out.html", error="Please fill out all required fields")

        try:
            cart = json.loads(cart_data) if cart_data else []
            if not cart:
                return render_template("templates/Check out.html", error="Cart is empty")

            # Determine customer identifier (use logged-in username if available)
            customer_identifier = session.get('username') if 'user_id' in session else full_name

            # Create individual Order records for each cart item
            # keep a list of images to include in messages
            messages_to_add = []
            for item in cart:
                name = item.get('name', 'Unknown')
                size = item.get('size')
                quantity = int(item.get('quantity', 1))
                price = float(item.get('price', 0))
                image = item.get('image')
                product_name = f"{name} ({size})" if size else name
                total_price = price * quantity

                new_order = Order(
                    customer_name=customer_identifier,
                    product_name=product_name,
                    quantity=quantity,
                    total_price=total_price,
                    status="Pending"
                )
                db.session.add(new_order)

                # queue up data for message creation after orders are committed
                messages_to_add.append((product_name, quantity, total_price, image))

            db.session.commit()

            # create messages for the checkout items (non-AJAX flow)
            if 'user_id' in session:
                user = User.query.get(session['user_id'])
                conversation_id = f"user_{user.id}"
                for product_name, quantity, total_price, image in messages_to_add:
                    norm_image = normalize_image_url(image)
                    msg_content = f"Checkout order: {product_name} x{quantity} - ₱{total_price:.2f}"
                    if norm_image:
                        msg_content += f"\nProduct Image: {norm_image}"
                    user_msg = Message(
                        conversation_id=conversation_id,
                        sender_id=user.id,
                        sender_name=user.username,
                        sender_type="user",
                        content=msg_content,
                        message_type="order",
                        created_at=datetime.now(),
                        is_read=False
                    )
                    db.session.add(user_msg)
                    # send notification to admin; include image link if available
                    admin_content = f"New checkout order from {user.username}: {product_name} x{quantity} - ₱{total_price:.2f}"
                    if norm_image:
                        admin_content += f"\nProduct Image: {norm_image}"
                    admin_message = Message(
                        conversation_id=conversation_id,
                        sender_name="CiTea Support",
                        sender_type="admin",
                        content=admin_content,
                        message_type="order_notification",
                        created_at=datetime.now(),
                        is_read=False
                    )
                    db.session.add(admin_message)
                    # No separate image message for user; text message already includes URL
                db.session.commit()

            # clear server-side cart for user (if any)
            if 'user_id' in session:
                cart_obj = Cart.query.filter_by(user_id=session['user_id']).first()
                if cart_obj:
                    CartItem.query.filter_by(cart_id=cart_obj.id).delete()
                    db.session.commit()

            return redirect(url_for("user.order_success"))
        except Exception as e:
            return render_template("templates/Check out.html", error=str(e))
    
    return render_template("templates/Check out.html")

# Route for order success page
@user_route.route("/order-success")
def order_success():
    # The dedicated order success template was removed in favor of
    # directing users to their profile (which shows recent orders).
    return redirect(url_for("user.profile"))


@user_route.route('/api/checkout', methods=['POST'])
def api_checkout():
    if 'user_id' not in session:
        return jsonify({'error': 'User not logged in'}), 401

    data = request.get_json() or {}

    try:
        user = User.query.get(session['user_id'])
        cart_items = data.get('items', [])

        if not cart_items:
            return jsonify({'error': 'Cart is empty'}), 400

        conversation_id = f"user_{user.id}"

        for item in cart_items:
            name = item.get('name', 'Unknown')
            size = item.get('size')
            quantity = int(item.get('quantity', 1))
            price = float(item.get('price', 0))
            image = item.get('image')

            norm_image = normalize_image_url(image)

            product_name = f"{name} ({size})" if size else name
            total_price = price * quantity

            # Create Order
            new_order = Order(
                customer_name=user.username,
                product_name=product_name,
                quantity=quantity,
                total_price=total_price,
                status='Pending'
            )
            db.session.add(new_order)

            message_content = f"Checkout order: {product_name} x{quantity} - ₱{total_price:.2f}"

            user_message = Message(
                conversation_id=conversation_id,
                sender_id=user.id,
                sender_name=user.username,
                sender_type="user",
                content=message_content,
                message_type="order",
                created_at=datetime.now(),
                is_read=False
            )
            db.session.add(user_message)

            if norm_image:
                img_message = Message(
                    conversation_id=conversation_id,
                    sender_id=user.id,
                    sender_name=user.username,
                    sender_type="user",
                    content=norm_image,
                    message_type="image",
                    created_at=datetime.now(),
                    is_read=False
                )
                db.session.add(img_message)

            # Admin notification (text only)
            admin_message = Message(
                conversation_id=conversation_id,
                sender_name="CiTea Support",
                sender_type="admin",
                content=f"New checkout order from {user.username}: {product_name} x{quantity} - ₱{total_price:.2f}",
                message_type="order_notification",
                created_at=datetime.now(),
                is_read=False
            )
            db.session.add(admin_message)

        db.session.commit()

        # Clear server cart
        cart_obj = Cart.query.filter_by(user_id=user.id).first()
        if cart_obj:
            CartItem.query.filter_by(cart_id=cart_obj.id).delete()
            db.session.commit()

        return jsonify({'success': True, 'conversation_id': conversation_id})

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

# Route for login
@user_route.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            session['user_id'] = user.id
            session['username'] = user.username
            return redirect(url_for("user.index"))
        else:
            return render_template("templates/Login.html", error="Invalid credentials")
    
    return render_template("templates/Login.html")

# Route for registration
@user_route.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        email = request.form.get("email")
        password = request.form.get("password")
        confirm_password = request.form.get("confirm_password")
        
        if password != confirm_password:
            return render_template("templates/Register.html", error="Passwords don't match")
        
        if User.query.filter_by(username=username).first():
            return render_template("templates/Register.html", error="Username already exists")
        
        if User.query.filter_by(email=email).first():
            return render_template("templates/Register.html", error="Email already exists")
        
        try:
            new_user = User(
                username=username,
                email=email,
                password=generate_password_hash(password)
            )
            db.session.add(new_user)
            db.session.commit()
            return redirect(url_for("user.login"))
        except Exception as e:
            return render_template("templates/Register.html", error=str(e))
    
    return render_template("templates/Register.html")


# user logout route
@user_route.route('/logout')
def logout():
    # clear session and send user to the login page so they must authenticate again
    session.pop('user_id', None)
    session.pop('username', None)
    return redirect(url_for('user.login'))

# Route for user profile
@user_route.route("/profile")
def profile():
    if 'user_id' not in session:
        return redirect(url_for("user.login"))
    
    user = User.query.get(session['user_id'])
    # compute simple stats from orders (customer_name stored on orders)
    orders = Order.query.filter_by(customer_name=user.username).all()
    total_orders = len(orders)
    total_spent = sum((o.total_price or 0) for o in orders)
    pending_count = sum(1 for o in orders if o.status == 'Pending')
    last_purchase = max((o.order_date for o in orders), default=None)
    unread_messages = Message.query.filter_by(conversation_id=f"user_{user.id}", sender_type='admin', is_read=False).count()

    return render_template("templates/Profile.html", user=user, total_orders=total_orders, total_spent=total_spent, pending_count=pending_count, last_purchase=last_purchase, unread_messages=unread_messages)

# Route for uploading profile picture
@user_route.route("/upload-profile-pic", methods=["POST"])
def upload_profile_pic():
    if 'user_id' not in session:
        return jsonify({"error": "User not logged in"}), 401
    
    user = User.query.get(session['user_id'])
    
    if 'profile_pic' not in request.files:
        return jsonify({"error": "No file provided"}), 400
    
    file = request.files['profile_pic']
    
    if file.filename == '':
        return jsonify({"error": "No file selected"}), 400
    
    if file and allowed_file(file.filename):
        try:
            # Delete old profile picture if it exists
            if user.profile_pic and os.path.exists(user.profile_pic):
                os.remove(user.profile_pic)
            
            # Create new filename
            filename = secure_filename(f"user_{user.id}_{datetime.now().timestamp()}.{file.filename.rsplit('.', 1)[1].lower()}")
            filepath = os.path.join(UPLOAD_FOLDER, filename)
            
            # Save the file
            file.save(filepath)
            
            # Update user profile picture path
            user.profile_pic = f"/static/uploads/profile_pics/{filename}"
            db.session.commit()
            
            return jsonify({"success": True, "profile_pic": user.profile_pic})
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    else:
        return jsonify({"error": "Invalid file type. Allowed: png, jpg, jpeg, gif"}), 400


@user_route.route('/api/upload-message-image', methods=['POST'])
def upload_message_image():
    if 'user_id' not in session:
        return jsonify({"error": "User not logged in"}), 401

    if 'image' not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files['image']
    if file.filename == '':
        return jsonify({"error": "No file selected"}), 400

    if file and allowed_file(file.filename):
        try:
            user = User.query.get(session['user_id'])
            filename = secure_filename(f"msg_{user.id}_{datetime.now().timestamp()}.{file.filename.rsplit('.', 1)[1].lower()}")
            filepath = os.path.join(MESSAGE_UPLOAD_FOLDER, filename)
            file.save(filepath)

            image_url = f"/static/uploads/message_images/{filename}"

            conversation_id = f"user_{user.id}"
            new_message = Message(
                conversation_id=conversation_id,
                sender_id=user.id,
                sender_name=user.username,
                sender_type="user",
                content=image_url,
                message_type="image",
                created_at=datetime.now(),
                is_read=False
            )
            db.session.add(new_message)
            db.session.commit()

            return jsonify({"success": True, "image_url": image_url, "message_id": new_message.id})
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    else:
        return jsonify({"error": "Invalid file type. Allowed: png, jpg, jpeg, gif"}), 400

# Route for chat/messaging
@user_route.route("/chat") 
def chat():
    if 'user_id' not in session:
        return redirect(url_for("user.login"))
    # Chat is now provided via the chat widget on profile/menu/index pages.
    # Redirect users to their profile where the widget is available.
    return redirect(url_for("user.profile"))

# API route to send a message
@user_route.route("/api/send-message", methods=["POST"])
def send_message():
    if 'user_id' not in session:
        return jsonify({"error": "User not logged in"}), 401
    data = request.get_json()
    message_text = (data or {}).get("message", "").strip()
    message_type = (data or {}).get("message_type", "text")
    
    if not message_text:
        return jsonify({"error": "Empty message"}), 400
    try:
        user = User.query.get(session['user_id'])
        conversation_id = f"user_{user.id}"
        new_message = Message(
            conversation_id=conversation_id,
            sender_id=user.id,
            sender_name=user.username,
            sender_type="user",
            content=message_text,
            message_type=message_type,
            created_at=datetime.now(),
            is_read=False
        )
        db.session.add(new_message)
        db.session.commit()
        print(f"[send_message] user={user.username} id={user.id} message_id={new_message.id}")
        return jsonify({"success": True, "message_id": new_message.id, "conversation_id": conversation_id})
    except Exception as e:
        print(f"[send_message] ERROR: {e}")
        return jsonify({"error": str(e)}), 500

# API route to get all messages for current user
@user_route.route("/api/messages", methods=["GET"])
def get_messages():
    if 'user_id' not in session:
        return jsonify({"error": "User not logged in"}), 401
    try:
        user = User.query.get(session['user_id'])
        conversation_id = f"user_{user.id}"
        messages = Message.query.filter_by(conversation_id=conversation_id).order_by(Message.created_at).all()

        # mark admin messages as read when user fetches them
        unread_admin_msgs = Message.query.filter_by(conversation_id=conversation_id, sender_type='admin', is_read=False).all()
        for msg in unread_admin_msgs:
            msg.is_read = True
        if unread_admin_msgs:
            db.session.commit()

        messages_data = []
        for msg in messages:
            sender_user = User.query.get(msg.sender_id) if msg.sender_id else None
            profile_pic_url = None
            if sender_user and sender_user.profile_pic:
                profile_pic_url = url_for('static', filename=sender_user.profile_pic, _external=False)
            
            messages_data.append({
                "id": msg.id,
                "content": msg.content if msg.content else (msg.message_content or ""),
                "sender_name": msg.sender_name,
                "sender_id": msg.sender_id,
                "sender_type": msg.sender_type,
                "sender_profile_pic": profile_pic_url,
                "created_at": msg.created_at.isoformat() if msg.created_at else "",
                "is_read": msg.is_read,
                "message_type": msg.message_type
            })
        return jsonify(messages_data)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# API route to get unread message count
@user_route.route("/api/unread-count", methods=["GET"])
def get_unread_count():
    if 'user_id' not in session:
        return jsonify({"error": "User not logged in"}), 401
    try:
        user = User.query.get(session['user_id'])
        conversation_id = f"user_{user.id}"
        unread_count = Message.query.filter_by(conversation_id=conversation_id, sender_type='admin', is_read=False).count()
        return jsonify({"unread_count": unread_count})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# API route to get current user info
@user_route.route("/api/user-info", methods=["GET"])
def get_user_info():
    if 'user_id' not in session:
        return jsonify({"error": "User not logged in"}), 401
    try:
        user = User.query.get(session['user_id'])
        return jsonify({
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "profile_pic": user.profile_pic
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# API route to send order status notification
@user_route.route("/api/notify-order-status/<int:order_id>/<status>", methods=["POST"])
def notify_order_status(order_id, status):
    """
    Admin endpoint to notify customer about order status.
    Usage: POST /api/notify-order-status/1/completed
    """
    try:
        order = Order.query.get(order_id)
        if not order:
            return jsonify({"error": "Order not found"}), 404
        
        # Find the user
        user = User.query.filter_by(username=order.customer_name).first()
        if not user:
            return jsonify({"error": "User not found"}), 404
        
        conversation_id = f"user_{user.id}"
        
        # Status messages
        status_messages = {
            "completed": f"✅ Your order has been completed! Order #{order.id} is ready for delivery.",
            "shipped": f"🚚 Your order #{order.id} has been shipped! It will arrive soon.",
            "confirmed": f"✔️ Your order #{order.id} has been confirmed and is being prepared.",
            "cancelled": f"❌ Your order #{order.id} has been cancelled."
        }
        
        message_text = status_messages.get(status, f"Order status updated to: {status}")
        
        new_message = Message(
            conversation_id=conversation_id,
            sender_name="CiTea Support",
            sender_type="admin",
            content=message_text,
            message_type="order_notification",
            created_at=datetime.now(),
            is_read=False
        )
        
        db.session.add(new_message)
        db.session.commit()
        
        return jsonify({"success": True, "message": message_text})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@user_route.route('/api/cart', methods=['GET', 'POST', 'DELETE'])
def api_cart():
    if 'user_id' not in session:
        return jsonify({'error': 'User not logged in'}), 401
    user = User.query.get(session['user_id'])

    if request.method == 'GET':
        cart = Cart.query.filter_by(user_id=user.id).first()
        items = []
        if cart:
            for it in cart.items:
                items.append({
                    'id': it.product_id,
                    'name': it.name,
                    'size': it.size,
                    'price': it.price,
                    'quantity': it.quantity,
                    'image': it.image  # include saved image URL so front-end can
                                     # continue to display/send it
                })
        return jsonify(items)

    if request.method == 'POST':
        data = request.get_json() or []
        cart = Cart.query.filter_by(user_id=user.id).first()
        if not cart:
            cart = Cart(user_id=user.id)
            db.session.add(cart)
            db.session.commit()
        # clear existing items
        CartItem.query.filter_by(cart_id=cart.id).delete()
        for item in data:
            ci = CartItem(
                cart_id=cart.id,
                product_id=item.get('id'),
                name=item.get('name') or 'Unknown',
                size=item.get('size'),
                price=float(item.get('price') or 0),
                quantity=int(item.get('quantity') or 1),
                image=item.get('image')  # store image from client so it's
                                         # available during checkout
            )
            db.session.add(ci)
        db.session.commit()
        return jsonify({'success': True})

    if request.method == 'DELETE':
        cart = Cart.query.filter_by(user_id=user.id).first()
        if cart:
            CartItem.query.filter_by(cart_id=cart.id).delete()
            db.session.commit()
        return jsonify({'success': True})


@user_route.route('/api/buynow', methods=['POST'])
def api_buynow():
    if 'user_id' not in session:
        return jsonify({'error': 'User not logged in'}), 401
    data = request.get_json() or {}
    try:
        user = User.query.get(session['user_id'])
        # Accept single item
        item_id = data.get('id')
        name = data.get('name') or 'Unknown'
        size = data.get('size')
        quantity = int(data.get('quantity') or 1)
        price = float(data.get('price') or 0)
        image = data.get('image')  # product image URL

        product_name = f"{name} ({size})" if size else name
        total_price = price * quantity

        new_order = Order(
            customer_name=user.username,
            product_name=product_name,
            quantity=quantity,
            total_price=total_price,
            status='Pending'
        )
        db.session.add(new_order)

        conversation_id = f"user_{user.id}"
        
        # Normalize image and create user message with product image if available
        norm_image = normalize_image_url(image)
        message_content = f"Buy Now order: {product_name} x{quantity} - ₱{total_price:.2f}"
        
        user_message = Message(
            conversation_id=conversation_id,
            sender_id=user.id,
            sender_name=user.username,
            sender_type="user",
            content=message_content,
            message_type="order",
            created_at=datetime.now(),
            is_read=False
        )
        db.session.add(user_message)

        # If we have an image URL, also create a dedicated image message so UIs that
        # render image messages will consistently display the product image.
        if norm_image:
            image_msg = Message(
                conversation_id=conversation_id,
                sender_id=user.id,
                sender_name=user.username,
                sender_type="user",
                content=norm_image,
                message_type="image",
                created_at=datetime.now(),
                is_read=False
            )
            db.session.add(image_msg)

        admin_message = Message(
            conversation_id=conversation_id,
            sender_name="CiTea Support",
            sender_type="admin",
            content=f"New Buy Now order from {user.username}: {product_name} x{quantity} - ₱{total_price:.2f}",
            message_type="order_notification",
            created_at=datetime.now(),
            is_read=False
        )
        db.session.add(admin_message)

        db.session.commit()

        return jsonify({'success': True, 'order_id': new_order.id, 'message_id': user_message.id, 'conversation_id': conversation_id})
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500