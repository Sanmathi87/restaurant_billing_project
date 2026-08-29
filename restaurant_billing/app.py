from flask import Flask, render_template, request, redirect, session
from database import init_db, get_db
from datetime import date
from datetime import datetime
import pytz
import json

app = Flask(__name__)
app.secret_key = 'gurubhavan123'

# Initialize database
init_db()

# ─────────────────────────────
# HOME
# ─────────────────────────────
@app.route('/')
def home():
    if 'user_id' in session:
        return redirect('/dashboard')
    return redirect('/login')

# ─────────────────────────────
# LOGIN
# ─────────────────────────────
@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        db = get_db()
        user = db.execute(
            'SELECT * FROM users WHERE username = ? AND password = ?',
            (username, password)
        ).fetchone()
        db.close()
        if user:
            session['user_id']  = user['id']
            session['username'] = user['username']
            session['role']     = user['role']
            return redirect('/dashboard')
        else:
            error = 'Invalid username or password!'
    return render_template('login.html', error=error)

# ─────────────────────────────
# DASHBOARD
# ─────────────────────────────
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect('/login')

    db = get_db()
    today = date.today().strftime('%d-%m-%Y')

    today_revenue = db.execute(
        "SELECT COALESCE(SUM(total), 0) as total FROM bills WHERE created_at LIKE ?",
        (f'%{today}%',)
    ).fetchone()['total']

    today_bills = db.execute(
        "SELECT COUNT(*) as count FROM bills WHERE created_at LIKE ?",
        (f'%{today}%',)
    ).fetchone()['count']

    total_revenue = db.execute(
        "SELECT COALESCE(SUM(total), 0) as total FROM bills"
    ).fetchone()['total']

    total_bills = db.execute(
        "SELECT COUNT(*) as count FROM bills"
    ).fetchone()['count']

    recent_bills = db.execute(
        "SELECT * FROM bills ORDER BY created_at DESC LIMIT 5"
    ).fetchall()

    db.close()

    return render_template('dashboard.html',
        today_revenue = round(today_revenue, 2),
        today_bills   = today_bills,
        total_revenue = round(total_revenue, 2),
        total_bills   = total_bills,
        recent_bills  = recent_bills,
        today_date    = date.today().strftime("%A, %d %B %Y")
    )

# ─────────────────────────────
# NEW BILL PAGE
# ─────────────────────────────
@app.route('/new_bill')
def new_bill():
    if 'user_id' not in session:
        return redirect('/login')
    db = get_db()
    menu_items = db.execute(
        'SELECT * FROM menu_items WHERE available = 1'
    ).fetchall()
    db.close()
    return render_template('new_bill.html', menu_items=menu_items)

# ─────────────────────────────
# GENERATE BILL — Save to DB
# ─────────────────────────────
@app.route('/generate_bill', methods=['POST'])
def generate_bill():
    if 'user_id' not in session:
        return redirect('/login')

    # Get form data
    items       = json.loads(request.form['items'])
    total       = float(request.form['total'])
    gst_enabled = int(request.form['gst_enabled'])
    payment     = request.form['payment_method']

    db = get_db()

    # ── Auto Bill Number Generator ──
    last_bill = db.execute(
        "SELECT bill_number FROM bills ORDER BY id DESC LIMIT 1"
    ).fetchone()

    if last_bill:
        last_num = int(last_bill['bill_number'].replace('GBH-', ''))
        new_num  = last_num + 1
    else:
        new_num = 1

    bill_number = f"GBH-{new_num:04d}"
    # Indian Time
    ist = pytz.timezone('Asia/Kolkata')
    now = datetime.now(ist).strftime('%d-%m-%Y %I:%M %p')

    # ── Save Bill ──
    db.execute(
        '''INSERT INTO bills
               (bill_number, user_id, total, gst_enabled, payment_method, created_at)
           VALUES (?, ?, ?, ?, ?, ?)''',
        (bill_number, session['user_id'], total, gst_enabled, payment, now)
    )
    db.commit()

    # ── Get Bill ID ──
    bill_id = db.execute(
        "SELECT id FROM bills WHERE bill_number = ?",
        (bill_number,)
    ).fetchone()['id']

    # ── Save Bill Items ──
    for item in items:
        menu_item = db.execute(
            "SELECT * FROM menu_items WHERE id = ?",
            (item['id'],)
        ).fetchone()

        subtotal = item['price'] * item['qty']

        db.execute(
            '''INSERT INTO bill_items
               (bill_id, menu_item_id, price, quantity, subtotal)
               VALUES (?, ?, ?, ?, ?)''',
            (bill_id, item['id'], item['price'], item['qty'], subtotal)
        )

    db.commit()
    db.close()

    return redirect(f'/receipt/{bill_id}')

# ─────────────────────────────
# RECEIPT PAGE
# ─────────────────────────────
@app.route('/receipt/<int:bill_id>')
def receipt(bill_id):
    if 'user_id' not in session:
        return redirect('/login')

    db = get_db()

    bill = db.execute(
        "SELECT * FROM bills WHERE id = ?",
        (bill_id,)
    ).fetchone()

    bill_items = db.execute(
        '''SELECT bi.*, m.name
           FROM bill_items bi
           JOIN menu_items m ON bi.menu_item_id = m.id
           WHERE bi.bill_id = ?''',
        (bill_id,)
    ).fetchall()

    db.close()

    subtotal = sum(item['subtotal'] for item in bill_items)
    gst_amount = round(subtotal * 0.05, 2) if bill['gst_enabled'] else 0

    return render_template('bill_receipt.html',
        bill       = bill,
        bill_items = bill_items,
        subtotal   = round(subtotal, 2),
        gst_amount = gst_amount
    )

# ─────────────────────────────
# MENU MANAGEMENT
# ─────────────────────────────
@app.route('/menu')
def menu():
    if 'user_id' not in session:
        return redirect('/login')
    db = get_db()
    menu_items = db.execute(
        'SELECT * FROM menu_items ORDER BY category, name'
    ).fetchall()
    db.close()
    return render_template('menu.html',
        menu_items   = menu_items,
        message      = None,
        message_type = None
    )

@app.route('/menu/add', methods=['POST'])
def menu_add():
    if 'user_id' not in session or session['role'] != 'admin':
        return redirect('/dashboard')
    name     = request.form['name']
    price    = float(request.form['price'])
    category = request.form['category']
    db = get_db()
    db.execute(
        'INSERT INTO menu_items (name, price, category) VALUES (?, ?, ?)',
        (name, price, category)
    )
    db.commit()
    db.close()
    return redirect('/menu')

@app.route('/menu/edit', methods=['POST'])
def menu_edit():
    if 'user_id' not in session or session['role'] != 'admin':
        return redirect('/dashboard')
    item_id  = request.form['item_id']
    name     = request.form['name']
    price    = float(request.form['price'])
    category = request.form['category']
    db = get_db()
    db.execute(
        'UPDATE menu_items SET name=?, price=?, category=? WHERE id=?',
        (name, price, category, item_id)
    )
    db.commit()
    db.close()
    return redirect('/menu')

@app.route('/menu/delete/<int:item_id>')
def menu_delete(item_id):
    if 'user_id' not in session or session['role'] != 'admin':
        return redirect('/dashboard')
    db = get_db()
    db.execute('DELETE FROM menu_items WHERE id = ?', (item_id,))
    db.commit()
    db.close()
    return redirect('/menu')

# ─────────────────────────────
# REPORTS PAGE
# ─────────────────────────────
@app.route('/reports')
def reports():
    if 'user_id' not in session:
        return redirect('/login')

    db = get_db()
    today = date.today().strftime('%d-%m-%Y')

    # ── Report type ──
    report_type  = request.args.get('type', 'daily')
    search_query = request.args.get('search', '').strip()
    date_filter_raw = request.args.get('date', '').strip()

    # Convert date format yyyy-mm-dd → dd-mm-yyyy
    if date_filter_raw:
        date_filter = datetime.strptime(
            date_filter_raw, '%Y-%m-%d'
        ).strftime('%d-%m-%Y')
    else:
        date_filter = ''

    # ── Date range based on report type ──
    from datetime import timedelta

    if report_type == 'daily':
        report_title = "📅 Daily Report — " + date.today().strftime('%d %B %Y')
        if date_filter:
            filter_date = date_filter
        else:
            filter_date = today
        base_query = f"created_at LIKE '%{filter_date}%'"

    elif report_type == 'weekly':
        report_title = "📆 Weekly Report — Last 7 Days"
        week_dates = [
            (date.today() - timedelta(days=i)).strftime('%d-%m-%Y')
            for i in range(7)
        ]
        base_query = "(" + " OR ".join(
            [f"created_at LIKE '%{d}%'" for d in week_dates]
        ) + ")"

    elif report_type == 'monthly':
        report_title = "🗓️ Monthly Report — " + date.today().strftime('%B %Y')
        month_str = date.today().strftime('%m-%Y')
        base_query = f"created_at LIKE '%-{month_str}%'"

    else:
        base_query = "1=1"
        report_title = "All Bills"

    # ── Search filters ──
    if search_query and date_filter:
        all_bills = db.execute(
            f'''SELECT * FROM bills
               WHERE bill_number LIKE ?
               AND created_at LIKE ?
               ORDER BY created_at DESC''',
            (f'%{search_query}%', f'%{date_filter}%')
        ).fetchall()
    elif search_query:
        all_bills = db.execute(
            f'''SELECT * FROM bills
               WHERE {base_query}
               AND bill_number LIKE ?
               ORDER BY created_at DESC''',
            (f'%{search_query}%',)
        ).fetchall()
    elif date_filter and report_type == 'daily':
        all_bills = db.execute(
            f'''SELECT * FROM bills
               WHERE created_at LIKE ?
               ORDER BY created_at DESC''',
            (f'%{date_filter}%',)
        ).fetchall()
    else:
        all_bills = db.execute(
            f'SELECT * FROM bills WHERE {base_query} ORDER BY created_at DESC'
        ).fetchall()

    # ── Period revenue & bills ──
    period_revenue = sum(b['total'] for b in all_bills)
    period_bills   = len(all_bills)

    # ── Today stats ──
    today_revenue = db.execute(
        "SELECT COALESCE(SUM(total), 0) as total FROM bills WHERE created_at LIKE ?",
        (f'%{today}%',)
    ).fetchone()['total']

    today_bills_count = db.execute(
        "SELECT COUNT(*) as count FROM bills WHERE created_at LIKE ?",
        (f'%{today}%',)
    ).fetchone()['count']

    # ── Total stats ──
    total_revenue = db.execute(
        "SELECT COALESCE(SUM(total), 0) as total FROM bills"
    ).fetchone()['total']

    total_bills = db.execute(
        "SELECT COUNT(*) as count FROM bills"
    ).fetchone()['count']

    # ── Weekly chart (last 7 days) ──
    weekly_labels = []
    weekly_data   = []

    for i in range(6, -1, -1):
        day     = date.today() - timedelta(days=i)
        day_str = day.strftime('%d %b')
        day_db  = day.strftime('%d-%m-%Y')
        weekly_labels.append(day_str)
        revenue = db.execute(
            "SELECT COALESCE(SUM(total), 0) as total FROM bills WHERE created_at LIKE ?",
            (f'%{day_db}%',)
        ).fetchone()['total']
        weekly_data.append(round(revenue, 2))

    # ── Payment breakdown ──
    payment_rows = db.execute(
        f'''SELECT payment_method, COUNT(*) as count
           FROM bills WHERE {base_query}
           GROUP BY payment_method'''
    ).fetchall()

    payment_labels = [row['payment_method'] for row in payment_rows]
    payment_data   = [row['count'] for row in payment_rows]

    db.close()

    return render_template('reports.html',
        all_bills      = all_bills,
        today_revenue  = round(today_revenue, 2),
        today_bills    = today_bills_count,
        total_revenue  = round(total_revenue, 2),
        total_bills    = total_bills,
        period_revenue = round(period_revenue, 2),
        period_bills   = period_bills,
        weekly_labels  = weekly_labels,
        weekly_data    = weekly_data,
        payment_labels = payment_labels,
        payment_data   = payment_data,
        search_query   = search_query,
        date_filter    = date_filter_raw,
        report_type    = report_type,
        report_title   = report_title
    )
# ─────────────────────────────
# DELETE BILL — Admin only
# ─────────────────────────────
@app.route('/delete_bill/<int:bill_id>')
def delete_bill(bill_id):
    if 'user_id' not in session:
        return redirect('/login')
    if session['role'] != 'admin':
        return redirect('/dashboard')
    db = get_db()
    # Delete bill items first
    db.execute('DELETE FROM bill_items WHERE bill_id = ?', (bill_id,))
    # Delete bill
    db.execute('DELETE FROM bills WHERE id = ?', (bill_id,))
    db.commit()
    db.close()
    return redirect('/reports')
# ─────────────────────────────
# LOGOUT
# ─────────────────────────────
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

if __name__ == '__main__':
    from pyngrok import ngrok, conf
    # Kill any existing tunnels first
    ngrok.kill()
    public_url = ngrok.connect(5000)
    print("=" * 50)
    print(f"✅ Public URL: {public_url}")
    print("=" * 50)
    app.run(debug=False, host='0.0.0.0', port=5000)