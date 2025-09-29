from app import create_app
from models import db, Word, User
from werkzeug.security import generate_password_hash

W = [
    'APPLE','BREAD','CRANE','DRIVE','EPOCH',
    'FLAME','GHOST','HONEY','INPUT','JUMBO',
    'KNIFE','LIGHT','MONEY','NIMBL','OCEAN',
    'PRIDE','QUART','ROBOT','SHINE','TRUST'
]

app = create_app()
with app.app_context():
    db.create_all()
    for w in W:
        if not Word.query.filter_by(text=w).first():
            db.session.add(Word(text=w))
    if not User.query.filter_by(username='AdminUser').first():
        admin = User(username='AdminUser', password_hash=generate_password_hash('Admin@123'))
        admin.is_admin = True
        db.session.add(admin)
    db.session.commit()
    print('DB initialized and seeded')
