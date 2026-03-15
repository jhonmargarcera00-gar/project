from flask import Blueprint, render_template, redirect, url_for, request, jsonify, session
from datetime import datetime  # Para sa pag-handle ng petsa at oras sa analytics.
from werkzeug.utils import secure_filename
import os
from .models import db, Order, Message, Product, User, Admin # Inaangkat ang database at mga modelo ng Order, Message, Product, User, at Admin

admin_route = Blueprint("admin", __name__, url_prefix="/admin") # Gumagawa ng admin blueprint

from werkzeug.security import generate_password_hash, check_password_hash

# helper decorator used to protect admin-only pages
from functools import wraps

def admin_login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'admin_id' not in session:
            return redirect(url_for('admin.admin_login', next=request.url))
        # require online status except for the ready/online routes
        if not session.get('admin_online') and request.endpoint not in ('admin.admin_ready','admin.admin_go_online','admin.admin_logout'):
            return redirect(url_for('admin.admin_ready'))
        return f(*args, **kwargs)
    return decorated

# small utility used when creating new admin accounts
MAX_ADMINS = 3

# Folder for admin/uploaded message images
MESSAGE_UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'uploads', 'message_images')
os.makedirs(MESSAGE_UPLOAD_FOLDER, exist_ok=True)
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

def allowed_file_admin(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_widget_data(): 
    """Get analytics data for the admin widget""" 
    today_orders = Order.query.filter( 
        db.func.date(Order.date_created) == datetime.now().date() 
    ).count() if hasattr(Order, 'date_created') else 0                 # for the safety check
    total_messages = Message.query.count()
    total_products = Product.query.count()
    return {
        'today_orders': today_orders,       # Binibilang lahat ng messages
        'total_messages': total_messages,   # Binibilang lahat ng products
        'total_products': total_products    # Ibabalik ang analytics data
    }

@admin_route.route("/login", methods=["GET", "POST"])
def admin_login():
    error = None
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        admin = Admin.query.filter_by(name=username).first()
        if admin and admin.check_password(password):
            session['admin_id'] = admin.id
            session['admin_online'] = False  # must explicitly go online
            return redirect(url_for('admin.admin_ready'))
        else:
            error = 'Invalid admin credentials'
    return render_template('admin/login.html', error=error)


@admin_route.route('/ready')
def admin_ready():
    # simple page shown after login to allow admin to go online
    return render_template('admin/ready.html')

@admin_route.route('/go-online')
def admin_go_online():
    session['admin_online'] = True
    return redirect(url_for('admin.admin_dashboard'))

@admin_route.route('/logout')        # Admin logout route
@admin_login_required
@admin_login_required
def admin_dashboard():                      # Admin dashboard view function
    total_orders = Order.query.count()      # Binibilang lahat ng orders
    widget_data = get_widget_data()         # Kumuha ng widget data
    return render_template("admin/dashboard.html",  
                         total_orders=total_orders,
                         **widget_data)     # I-render ang dashboard template kasama ang data


@admin_route.route("/order")            # Admin order route
@admin_login_required
def admin_order():           # Admin order view function
    search_query = request.args.get('search', '').strip()  # Kumuha ng search query
    
    if search_query:
        # Search by customer name, product name, order id, or status
        orders = Order.query.filter(
            (Order.customer_name.ilike(f'%{search_query}%')) |
            (Order.product_name.ilike(f'%{search_query}%')) |
            (Order.status.ilike(f'%{search_query}%')) |
            (Order.id == int(search_query) if search_query.isdigit() else False)
        ).all()
    else:
        orders = Order.query.all()      # Kumuha ng lahat ng orders
    
    widget_data = get_widget_data()     # Kumuha ng widget data
    return render_template("admin/order.html", orders=orders, search_query=search_query, **widget_data)
@admin_route.route("/order/update/<int:order_id>", methods=["POST"]) # Admin update order status route
@admin_login_required
def update_order_status(order_id):        # Admin update order status function  
    new_status = request.form.get("status")         # Kumuha ng bagong status mula sa form  
    order = Order.query.get_or_404(order_id)        # Kumuha ng order gamit ang order_id o mag-return ng 404 kung hindi makita

    if new_status in ["Completed", "Cancelled"]:    # Tiyakin na ang bagong status ay valid
        order.status = new_status                   # I-update ang status ng order
        db.session.commit()                         # I-save ang pagbabago sa database

    return redirect(url_for("admin.admin_order"))   # I-redirect pabalik sa admin order page


@admin_route.route("/order/view/<int:id>")          # Admin view order route
def admin_view_order(id):                           # Admin view order function
    return "admin view order" # render_template("admin_view_order.html", order_id=id)


# route for administrators to change their own password
@admin_route.route('/change-password', methods=['GET','POST'])
@admin_login_required
def admin_change_password():
    admin = Admin.query.get(session.get('admin_id'))
    if request.method == 'POST':
        current = request.form.get('current')
        newpw = request.form.get('new')
        confirm = request.form.get('confirm')
        if not admin.check_password(current):
            error = 'Current password is incorrect'
            return render_template('admin/change_password.html', error=error)
        if newpw != confirm or len(newpw) < 6:
            error = 'New password mismatch or too short'
            return render_template('admin/change_password.html', error=error)
        admin.password = generate_password_hash(newpw)
        db.session.commit()
        return redirect(url_for('admin.admin_dashboard'))
    return render_template('admin/change_password.html')

@admin_route.route("/messages")         # Admin messages route
@admin_login_required
def admin_messages():       # Admin messages view function
    # Get the latest message for each conversation
    from sqlalchemy import func, desc
    
    # Subquery to get the max created_at for each conversation
    latest_msgs = db.session.query(
        Message.conversation_id,
        func.max(Message.created_at).label('max_date')
    ).group_by(Message.conversation_id).subquery()
    
    # Join to get the actual latest messages
    conversations_query = db.session.query(Message).join(
        latest_msgs,
        (Message.conversation_id == latest_msgs.c.conversation_id) &
        (Message.created_at == latest_msgs.c.max_date)
    ).order_by(desc(Message.created_at)).all()
    
    conversations = {}
    for msg in conversations_query:
        conversations[msg.conversation_id] = msg
        # Attach sender_user object for template access
        if msg.sender_id:
            msg.sender_user = User.query.get(msg.sender_id)
        else:
            msg.sender_user = None
    
    widget_data = get_widget_data()     # Kumuha ng widget data
    return render_template("admin/message.html", conversations=conversations, **widget_data)    # I-render ang messages template kasama ang data

@admin_route.route("/message/view/<conversation_id>", methods=["GET", "POST"])  # Admin view message route
def admin_view_message(conversation_id):            # Admin view message function
    if request.method == "POST":
        # Handle text reply
        reply_text = request.form.get("reply")

        # Handle attached image
        image_file = None
        if 'reply_image' in request.files:
            image_file = request.files['reply_image']

        if image_file and image_file.filename != '' and allowed_file_admin(image_file.filename):
            try:
                filename = secure_filename(f"admin_msg_{datetime.now().timestamp()}_{image_file.filename.rsplit('.',1)[1].lower()}")
                filepath = os.path.join(MESSAGE_UPLOAD_FOLDER, filename)
                image_file.save(filepath)
                image_url = f"/static/uploads/message_images/{filename}"

                new_reply = Message(
                    conversation_id=conversation_id,
                    sender_name="Admin",
                    sender_type="admin",
                    content=image_url,
                    message_type="image",
                    is_read=False,
                    created_at=datetime.now()
                )
                db.session.add(new_reply)
                db.session.commit()
                return redirect(url_for("admin.admin_view_message", conversation_id=conversation_id))
            except Exception as e:
                return str(e), 500

        if reply_text:
            new_reply = Message(
                conversation_id=conversation_id,
                sender_name="Admin",
                sender_type="admin",
                content=reply_text,
                message_type="text",
                is_read=False,
                created_at=datetime.now()
            )
            db.session.add(new_reply)
            db.session.commit()
            return redirect(url_for("admin.admin_view_message", conversation_id=conversation_id))

    # mark incoming user messages as read for this conversation
    unread_user_msgs = Message.query.filter_by(conversation_id=conversation_id, sender_type='user', is_read=False).all()
    for msg in unread_user_msgs:
        msg.is_read = True
    if unread_user_msgs:
        db.session.commit()

    # load conversation and render
    conversation = Message.query.filter_by(conversation_id=conversation_id).order_by(Message.created_at).all()
    
    # Attach User objects to messages so template can access profile pics
    for msg in conversation:
        if msg.sender_id:
            msg.sender_user = User.query.get(msg.sender_id)
        else:
            msg.sender_user = None
    
    widget_data = get_widget_data()
    return render_template("admin/message-detail.html", conversation=conversation, conversation_id=conversation_id, **widget_data)


@admin_route.route('/user/<int:user_id>')
@admin_login_required
def admin_view_user(user_id):
    """Let an admin see another user's profile stats."""
    # basic existence check; in a real app you might verify admin session
    user = User.query.get(user_id)
    if not user:
        return redirect(url_for('admin.admin_dashboard'))

    # compute the same stats as in user_routes.profile but for this user
    orders = Order.query.filter_by(customer_name=user.username).all()
    total_orders = len(orders)
    total_spent = sum((o.total_price or 0) for o in orders)
    pending_count = sum(1 for o in orders if o.status == 'Pending')
    last_purchase = max((o.order_date for o in orders), default=None)
    unread_messages = Message.query.filter_by(conversation_id=f"user_{user.id}", sender_type='admin', is_read=False).count()

    # render the standard profile template with a flag so it doesn't show edit UI
    return render_template("templates/Profile.html",
                           user=user,
                           total_orders=total_orders,
                           total_spent=total_spent,
                           pending_count=pending_count,
                           last_purchase=last_purchase,
                           unread_messages=unread_messages,
                           admin_view=True)

# optional: allow creation of admins up to configured limit
@admin_route.route('/register', methods=['GET','POST'])
def admin_register():
    # only allow if fewer than MAX_ADMINS exist or if already logged in
    count = Admin.query.count()
    if count >= MAX_ADMINS:
        return "Admin user limit reached", 403

    error = None
    if request.method == 'POST':
        name = request.form.get('name')
        pwd = request.form.get('password')
        if not name or not pwd or len(pwd) < 6:
            error = 'Invalid data'
        else:
            if Admin.query.filter_by(name=name).first():
                error = 'Admin name already exists'
            else:
                new_admin = Admin(name=name,
                                  password=generate_password_hash(pwd),
                                  role='admin')
                db.session.add(new_admin)
                db.session.commit()
                return redirect(url_for('admin.admin_login'))
    return render_template('admin/register.html', error=error)

@admin_route.route("/api/search-orders", methods=["GET"])
def search_orders():
    """Search orders by customer name, product, status, or ID"""
    query = request.args.get('q', '').strip()
    
    if not query or len(query) < 1:
        return jsonify([])
    
    orders = Order.query.filter(
        (Order.customer_name.ilike(f'%{query}%')) |
        (Order.product_name.ilike(f'%{query}%')) |
        (Order.status.ilike(f'%{query}%')) |
        (Order.id == int(query) if query.isdigit() else False)
    ).all()
    
    results = []
    for order in orders:
        results.append({
            'id': order.id,
            'customer_name': order.customer_name,
            'product_name': order.product_name,
            'quantity': order.quantity,
            'total_price': order.total_price,
            'status': order.status,
            'order_date': order.order_date.isoformat() if order.order_date else None
        })
    
    return jsonify(results)

@admin_route.route("/logout")        # Admin logout route
@admin_login_required
def logout():                     # Admin logout function
    session.pop('admin_id', None)
    session.pop('admin_online', None)
    return redirect(url_for("admin.admin_login"))   # redirect to login after logging out

@admin_route.route("/api/notifications")  # API endpoint for notifications
@admin_route.route("/api/admin/notifications")  # backward compatible alias used by admin JS
def get_notifications():
    """Get notifications for new orders and messages"""
    notifications = []
    
    # Get unread/recent orders (last 24 hours)
    recent_orders = Order.query.filter(
        Order.order_date >= datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    ).all()
    
    for order in recent_orders[-3:]:  # Show last 3 orders
        notifications.append({
            'type': 'order',
            'title': '📦 New Order',
            'message': f'Order #{order.id} from {order.customer_name}',
            'created_at': order.order_date.isoformat(),
            'link': f'/admin/order'
        })
    
    # Get unread messages from any non-admin sender (user/customer)
    unread_messages = Message.query.filter(Message.is_read == False, Message.sender_type != 'admin').all()

    for message in unread_messages[-3:]:  # Show last 3 messages
        notifications.append({
            'type': 'message',
            'title': '💬 New Message',
            'message': f'From {message.sender_name}: {message.content[:40]}...',
            'created_at': message.created_at.isoformat(),
            'link': f'/admin/messages'
        })
    
    # Sort by created_at descending
    notifications.sort(key=lambda x: x['created_at'], reverse=True)
    
    return jsonify(notifications)

