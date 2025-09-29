import re
from datetime import date, datetime
from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from models import db, User, Word, Game, Guess
from werkzeug.security import generate_password_hash, check_password_hash

# Username: allow letters, digits, and @._- but must contain at least 5 letters
# This satisfies the requirement "should have at least 5 letters" while permitting
# common username characters as seen in the screenshot (e.g., logicMage@123).
USERNAME_RE = re.compile(r'^(?=(?:.*[A-Za-z]){5,})[A-Za-z0-9@._-]+$')
# Require at least one letter, one digit, and one of $ % * @, length >=5
PASSWORD_RE = re.compile(r'^(?=.*[A-Za-z])(?=.*\d)(?=.*[$%*@]).{5,}$')

def create_app(test_config: dict | None = None):
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///app.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['SECRET_KEY'] = 'dev-secret-change-me'
    if test_config:
        app.config.update(test_config)
    db.init_app(app)

    # Ensure tables exist and seed initial words
    with app.app_context():
        db.create_all()
        seed_words = [
            'APPLE','BREAD','CRANE','DRIVE','EPOCH',
            'FLAME','GHOST','HONEY','INPUT','JUMBO',
            'KNIFE','LIGHT','MONEY','NINJA','OCEAN',
            'PRIDE','QUART','ROBOT','SHINE','TRUST'
        ]
        for w in seed_words:
            if not Word.query.filter_by(text=w).first():
                db.session.add(Word(text=w))
        db.session.commit()

    @app.route('/')
    def index():
        user = None
        if 'user_id' in session:
            user = User.query.get(session['user_id'])
        return render_template('index.html', user=user)

    @app.route('/register', methods=['POST'])
    def register():
        username = request.form.get('username','').strip()
        password = request.form.get('password','')
        is_admin = request.form.get('is_admin') == 'on'

        if not USERNAME_RE.match(username):
            return "Username must have ≥5 letters and may include digits and @ . _ -", 400
        if not PASSWORD_RE.match(password):
            return "Password must be min 5 chars, include letter, digit and one of $ % * @", 400
        if User.query.filter_by(username=username).first():
            return "Username already exists", 400

        user = User(username=username, password_hash=generate_password_hash(password), is_admin=is_admin)
        db.session.add(user)
        db.session.commit()
        return redirect(url_for('index'))

    @app.route('/login', methods=['POST'])
    def login():
        username = request.form.get('username','').strip()
        password = request.form.get('password','')
        user = User.query.filter_by(username=username).first()
        if not user or not check_password_hash(user.password_hash, password):
            return "Invalid credentials", 400
        session['user_id'] = user.id
        return redirect(url_for('dashboard'))

    @app.route('/logout')
    def logout():
        session.clear()
        return redirect(url_for('index'))

    @app.route('/dashboard')
    def dashboard():
        if 'user_id' not in session:
            return redirect(url_for('index'))
        user = User.query.get(session['user_id'])
        recent = Game.query.filter_by(user_id=user.id).order_by(Game.started_at.desc()).limit(10).all()
        return render_template('dashboard.html', user=user, recent=recent)

    def count_distinct_words_today(user_id):
        today = date.today()
        return db.session.query(Game.word_id).filter(Game.user_id==user_id, Game.date==today).distinct().count()

    @app.route('/start_game')
    def start_game():
        if 'user_id' not in session:
            return redirect(url_for('index'))
        user = User.query.get(session['user_id'])
        if count_distinct_words_today(user.id) >= 3:
            return render_template(
                'message.html',
                user=user,
                title='Daily limit reached',
                message='You have reached the 3-word limit for today.',
                action_url=url_for('dashboard'),
                action_text='Back to dashboard'
            )
        word = Word.query.order_by(db.func.random()).first()
        game = Game(user_id=user.id, word_id=word.id)
        db.session.add(game)
        db.session.commit()
        return redirect(url_for('game', game_id=game.id))

    @app.route('/game/<int:game_id>')
    def game(game_id):
        if 'user_id' not in session:
            return redirect(url_for('index'))
        game = Game.query.get_or_404(game_id)
        if game.user_id != session['user_id']:
            return "Not authorized", 403
        user = User.query.get(session['user_id'])
        return render_template('game.html', game=game, user=user)

    def score_guess(answer: str, guess: str):
        res = ['X']*5
        ans_list = list(answer)
        for i in range(5):
            if guess[i] == ans_list[i]:
                res[i] = 'G'
                ans_list[i] = None
        for i in range(5):
            if res[i] == 'G':
                continue
            if guess[i] in ans_list:
                res[i] = 'O'
                ind = ans_list.index(guess[i])
                ans_list[ind] = None
        return ''.join(res)

    @app.route('/api/guess', methods=['POST'])
    def api_guess():
        if 'user_id' not in session:
            return jsonify({'error':'not_logged_in'}), 403
        game_id = int(request.json.get('game_id'))
        guess_word = request.json.get('guess','').strip().upper()
        if len(guess_word) != 5 or not guess_word.isalpha() or guess_word != guess_word.upper():
            return jsonify({'error':'Guess must be 5 uppercase letters'}), 400
        game = Game.query.get_or_404(game_id)
        if game.finished:
            return jsonify({'error':'Game already finished'}), 400
        attempt_no = len(game.guesses) + 1
        if attempt_no > 5:
            return jsonify({'error':'No more attempts'}), 400
        answer = game.word.text
        result = score_guess(answer, guess_word)
        g = Guess(game_id=game.id, guess_word=guess_word, result=result, attempt_no=attempt_no)
        db.session.add(g)
        if guess_word == answer:
            game.finished = True
            game.won = True
        elif attempt_no >= 5:
            game.finished = True
        db.session.commit()
        return jsonify({'result':result, 'won':game.won, 'attempt_no':attempt_no})

    @app.route('/admin')
    def admin():
        if 'user_id' not in session:
            return redirect(url_for('index'))
        user = User.query.get(session['user_id'])
        if not user.is_admin:
            return "Admin only", 403
        return render_template('admin.html', user=user)

    @app.route('/admin/report/day')
    def admin_report_day():
        if 'user_id' not in session:
            return jsonify({'error':'not_logged_in'}), 403
        user = User.query.get(session['user_id'])
        if not user.is_admin:
            return jsonify({'error':'admin_only'}), 403
        date_str = request.args.get('date')
        if not date_str:
            return jsonify({'error':'date required (YYYY-MM-DD)'}), 400
        d = datetime.strptime(date_str, '%Y-%m-%d').date()
        users_count = db.session.query(Game.user_id).filter(Game.date==d).distinct().count()
        wins = Game.query.filter(Game.date==d, Game.won==True).count()
        return jsonify({'date':date_str, 'users':users_count, 'wins':wins})

    @app.route('/admin/report/user')
    def admin_report_user():
        if 'user_id' not in session:
            return jsonify({'error':'not_logged_in'}), 403
        user = User.query.get(session['user_id'])
        if not user.is_admin:
            return jsonify({'error':'admin_only'}), 403
        username = request.args.get('username')
        if not username:
            return jsonify({'error':'username required'}), 400
        u = User.query.filter_by(username=username).first()
        if not u:
            return jsonify({'error':'user_not_found'}), 404
        from sqlalchemy import func, case
        rows = db.session.query(Game.date, func.count(Game.id).label('games'), func.sum(case([(Game.won==True,1)], else_=0)).label('wins'))\
            .filter(Game.user_id==u.id)\
            .group_by(Game.date).all()
        out = [{'date':str(r[0]), 'games':int(r[1]), 'wins':int(r[2] or 0)} for r in rows]
        return jsonify({'user':username, 'report':out})

    return app

if __name__ == '__main__':
    app = create_app()
    app.run(debug=True)
