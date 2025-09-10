
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
from flask_sqlalchemy import SQLAlchemy
import time, os

app = Flask(__name__)
app.secret_key = "verysecret_minikasse_sqlite_final"
basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'data.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    display_name = db.Column(db.String(120), nullable=True)

class Item(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    price = db.Column(db.Float, nullable=False, default=0.0)
    stock = db.Column(db.Integer, nullable=False, default=0)
    sold = db.Column(db.Integer, nullable=False, default=0)

class Sale(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey('item.id'), nullable=False)
    qty = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Float, nullable=False)
    time = db.Column(db.Float, nullable=False)
    cashier = db.Column(db.String(80), nullable=False)

class Setting(db.Model):
    key = db.Column(db.String(80), primary_key=True)
    value = db.Column(db.String(200), nullable=True)

def get_profit():
    s = Setting.query.get('total_profit')
    try:
        return float(s.value)
    except:
        return 0.0

def set_profit(val):
    s = Setting.query.get('total_profit')
    if s:
        s.value = str(float(val))
        db.session.commit()

@app.route('/', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username','').strip()
        password = request.form.get('password','').strip()
        user = User.query.filter_by(username=username).first()
        if user and user.password == password:
            session['user'] = user.username
            session['role'] = user.role
            flash('Logget ind','success')
            return redirect(url_for('dashboard'))
        flash('Forkert brugernavn eller kode','danger')
        return redirect(url_for('login'))
    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))
    user = User.query.filter_by(username=session['user']).first()
    display = user.display_name if user and user.display_name else session['user']
    return render_template('dashboard.html', role=session.get('role'), display=display)

@app.route('/cashier', methods=['GET','POST'])
def cashier():
    if 'user' not in session or session.get('role') != 'cashier':
        return redirect(url_for('login'))
    message = None
    items = Item.query.all()
    recent = Sale.query.filter_by(cashier=session['user']).order_by(Sale.id.desc()).limit(5).all()
    if request.method == 'POST':
        item_name = request.form.get('item')
        qty = int(request.form.get('qty','1'))
        item = Item.query.filter_by(name=item_name).first()
        if not item:
            message = 'Varen findes ikke'
        elif item.stock < qty:
            message = 'Ikke nok på lager'
        else:
            item.stock -= qty
            item.sold += qty
            total_price = item.price * qty
            sale = Sale(item_id=item.id, qty=qty, price=total_price, time=time.time(), cashier=session['user'])
            db.session.add(sale)
            current = get_profit()
            set_profit(current + total_price)
            db.session.commit()
            message = f'Solgt {qty} x {item.name} = {total_price} kr'
            recent = Sale.query.filter_by(cashier=session['user']).order_by(Sale.id.desc()).limit(5).all()
    return render_template('cashier.html', inventory=items, message=message, recent_sales=recent)

@app.route('/undo', methods=['POST'])
def undo():
    if 'user' not in session or session.get('role') != 'cashier':
        return redirect(url_for('login'))
    last = Sale.query.filter_by(cashier=session['user']).order_by(Sale.id.desc()).first()
    if not last:
        flash('Ingen salg at fortryde','danger')
        return redirect(url_for('cashier'))
    import time as _time
    if _time.time() - last.time <= 30:
        item = Item.query.get(last.item_id)
        item.stock += last.qty
        item.sold = max(0, item.sold - last.qty)
        set_profit(get_profit() - last.price)
        db.session.delete(last)
        db.session.commit()
        flash('Sidste salg annulleret','success')
    else:
        flash('Tiden til at fortryde er udløbet','danger')
    return redirect(url_for('cashier'))

@app.route('/controller')
def controller():
    if 'user' not in session or session.get('role') != 'controller':
        return redirect(url_for('login'))
    items = Item.query.all()
    sales = Sale.query.order_by(Sale.id.desc()).all()
    return render_template('controller.html', inventory=items, sales=sales)

@app.route('/leader', methods=['GET','POST'])
def leader():
    if 'user' not in session or session.get('role') != 'leader':
        return redirect(url_for('login'))
    message = None
    items = Item.query.all()
    users = User.query.all()
    profit = get_profit()
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'add_stock':
            name = request.form.get('item_name','').strip()
            qty = int(request.form.get('qty','0'))
            price = float(request.form.get('price','0'))
            item = Item.query.filter_by(name=name).first()
            if item:
                item.stock += qty
            else:
                item = Item(name=name, price=price, stock=qty, sold=0)
                db.session.add(item)
            db.session.commit()
            message = f'Tilføjet {qty} stk af {name}'
        elif action == 'restore_stock':
            name = request.form.get('restore_item','').strip()
            qty = int(request.form.get('restore_qty','0'))
            item = Item.query.filter_by(name=name).first()
            if item:
                item.stock += qty
                item.sold = max(0, item.sold - qty)
                db.session.commit()
                message = f'Gendannet {qty} stk til {name}'
        elif action == 'set_profit':
            try:
                newp = float(request.form.get('new_profit','0'))
                set_profit(newp)
                message = f'Total profit sat til {newp} kr'
            except:
                message = 'Ugyldigt beløb'
        elif action == 'edit_user':
            old = request.form.get('old_username','').strip()
            new = request.form.get('new_username','').strip()
            new_display = request.form.get('new_display','').strip()
            new_pass = request.form.get('new_password','').strip()
            new_role = request.form.get('new_role','').strip()
            user = User.query.filter_by(username=old).first()
            if user:
                if new and new != old:
                    if User.query.filter_by(username=new).first():
                        message = 'Nyt brugernavn findes allerede'
                    else:
                        user.username = new
                        if session.get('user') == old:
                            session['user'] = new
                if new_display:
                    user.display_name = new_display
                if new_pass:
                    user.password = new_pass
                if new_role:
                    user.role = new_role
                db.session.commit()
                if not message:
                    message = f'Bruger {old} opdateret'
            else:
                message = 'Bruger ikke fundet'
        elif action == 'delete_user':
            uname = request.form.get('delete_username','').strip()
            user = User.query.filter_by(username=uname).first()
            if user and user.username != session.get('user'):
                db.session.delete(user)
                db.session.commit()
                message = f'Bruger {uname} slettet'
            else:
                message = 'Kan ikke slette denne bruger'
    return render_template('leader.html', inventory=items, users=users, profit=profit, message=message)

@app.route('/profit_data')
def profit_data():
    if 'user' not in session or session.get('role') != 'leader':
        return jsonify({}), 403
    items = Item.query.all()
    chart = []
    for it in items:
        chart.append({'item': it.name, 'revenue': it.sold * it.price})
    return jsonify({'profit': get_profit(), 'chart': chart})

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(host='0.0.0.0', port=5000, debug=True)
