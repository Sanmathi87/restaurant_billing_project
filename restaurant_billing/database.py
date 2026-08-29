import sqlite3

def get_db():
    conn = sqlite3.connect('restaurant.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()

    # ── TABLE 1: users ──
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'cashier'
        )
    ''')

    # ── TABLE 2: menu_items ──
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS menu_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            price REAL NOT NULL,
            category TEXT NOT NULL,
            available INTEGER DEFAULT 1
        )
    ''')

    # ── TABLE 3: bills ──
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS bills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            bill_number TEXT NOT NULL UNIQUE,
            user_id INTEGER NOT NULL,
            total REAL NOT NULL,
            gst_enabled INTEGER DEFAULT 0,
            payment_method TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')

    # ── TABLE 4: bill_items ──
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS bill_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            bill_id INTEGER NOT NULL,
            menu_item_id INTEGER NOT NULL,
            price REAL NOT NULL,
            quantity INTEGER NOT NULL,
            subtotal REAL NOT NULL,
            FOREIGN KEY (bill_id) REFERENCES bills(id),
            FOREIGN KEY (menu_item_id) REFERENCES menu_items(id)
        )
    ''')

    # ── ADD DEFAULT ADMIN USER ──
    cursor.execute('''
        INSERT OR IGNORE INTO users (username, password, role)
        VALUES ('admin', 'admin123', 'admin')
    ''')

    # ── ADD DEFAULT CASHIER USER ──
    cursor.execute('''
        INSERT OR IGNORE INTO users (username, password, role)
        VALUES ('cashier', 'cash123', 'cashier')
    ''')

    # ── ADD SAMPLE MENU ITEMS ──
    menu_items = [
        # Starters (6 items)
        ('Veg Soup', 50.00, 'Starters'),
        ('Tomato Soup', 60.00, 'Starters'),
        ('Paneer Tikka', 150.00, 'Starters'),
        ('Chicken Tikka', 180.00, 'Starters'),
        ('Veg Spring Rolls', 90.00, 'Starters'),
        ('Fish Fry', 200.00, 'Starters'),

        # Main Course (8 items)
        ('Butter Chicken', 220.00, 'Main Course'),
        ('Dal Makhani', 180.00, 'Main Course'),
        ('Veg Biryani', 160.00, 'Main Course'),
        ('Chicken Biryani', 200.00, 'Main Course'),
        ('Mutton Biryani', 250.00, 'Main Course'),
        ('Paneer Butter Masala', 200.00, 'Main Course'),
        ('Egg Fried Rice', 140.00, 'Main Course'),
        ('Veg Fried Rice', 130.00, 'Main Course'),

        # Breads (4 items)
        ('Chapati', 15.00, 'Breads'),
        ('Butter Naan', 30.00, 'Breads'),
        ('Garlic Naan', 40.00, 'Breads'),
        ('Parotta', 20.00, 'Breads'),

        # Drinks (4 items)
        ('Lassi', 60.00, 'Drinks'),
        ('Coca Cola', 40.00, 'Drinks'),
        ('Water Bottle', 20.00, 'Drinks'),
        ('Fresh Lime Juice', 50.00, 'Drinks'),

        # Desserts (3 items)
        ('Gulab Jamun', 70.00, 'Desserts'),
        ('Ice Cream', 90.00, 'Desserts'),
        ('Kheer', 60.00, 'Desserts'),
    ]

    # Only add items if table is empty
    count = cursor.execute(
        "SELECT COUNT(*) FROM menu_items"
    ).fetchone()[0]

    if count == 0:
        cursor.executemany('''
                           INSERT INTO menu_items (name, price, category)
                           VALUES (?, ?, ?)
                           ''', menu_items)

    conn.commit()
    conn.close()
    print("✅ Database created successfully!")

if __name__ == '__main__':
    init_db()