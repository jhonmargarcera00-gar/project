import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from app import create_app
from app.models import db, User, Message
from werkzeug.security import generate_password_hash

app = create_app()
with app.app_context():
    db.create_all()
    u = User.query.filter_by(username='testuser').first()
    if not u:
        u = User(username='testuser', email='test@example.com', password=generate_password_hash('password'))
        db.session.add(u)
        db.session.commit()

    client = app.test_client()
    # login
    r_login = client.post('/login', data={'username':'testuser', 'password':'password'}, follow_redirects=True)
    print('login status', r_login.status_code)

    # send message
    r_send = client.post('/api/send-message', json={'message':'hello admin from test'}, follow_redirects=True)
    print('/api/send-message', r_send.status_code, r_send.get_data(as_text=True))

    # get messages
    r_get = client.get('/api/messages')
    print('/api/messages', r_get.status_code, r_get.get_data(as_text=True))

    # check DB
    msgs = Message.query.filter_by(sender_name='testuser').all()
    print('db msgs', len(msgs))

    # check admin notifications endpoint alias
    r_notif_old = client.get('/api/admin/notifications')
    print('/api/admin/notifications', r_notif_old.status_code)
    r_notif = client.get('/admin/api/notifications')
    print('/admin/api/notifications', r_notif.status_code, r_notif.get_data(as_text=True))

    # Simulate checkout while logged in
    import json
    cart = [{'name':'Test Drink','size':'Medium','price':120.0,'quantity':2}]
    r_checkout = client.post('/checkout', data={'fullName':'Test User','contactNumber':'0917','deliveryAddress':'Home','paymentMethod':'Cash','cart_data': json.dumps(cart)}, follow_redirects=True)
    print('/checkout', r_checkout.status_code, 'final url:', r_checkout.request.path)
    # print body if error
    if 'Cart is empty' in r_checkout.get_data(as_text=True) or 'error' in r_checkout.get_data(as_text=True).lower():
        print('checkout page returned body snippet:', r_checkout.get_data(as_text=True)[:300])

    # Verify orders for the username appear in profile stats
    r_profile = client.get('/profile')
    print('/profile status', r_profile.status_code)
    # crude check: verify the Orders table has an order with customer_name == 'testuser'
    from app.models import Order
    o = Order.query.filter_by(customer_name='testuser').all()
    print('orders with customer_name testuser:', len(o))
