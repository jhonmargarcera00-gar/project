import os
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from app import create_app
from app.models import db, Message

app = create_app()
with app.app_context():
    msgs = Message.query.order_by(Message.created_at.desc()).limit(200).all()
    for m in msgs:
        content = m.content or ''
        legacy = m.message_content or ''
        if 'Product Image:' in content or 'Product Image:' in legacy:
            print('ID:', m.id)
            print('Sender:', m.sender_name, 'Type:', m.sender_type, 'MsgType:', m.message_type)
            print('Content:', repr(content))
            print('Message_content:', repr(legacy))
            print('---')
