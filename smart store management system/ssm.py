"""
╔══════════════════════════════════════════════════════════════╗
║         SMART BAKERY POS — ULTRA EDITION v3.0               ║
║  Features: SQLite DB · Image Upload · Tax Engine · Returns  ║
║           Bulk Edit · Coupons · Discounts · Full Reports     ║
╚══════════════════════════════════════════════════════════════╝
Install: pip install pillow
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
import sqlite3, os, uuid, json, shutil
from datetime import datetime, date
from decimal import Decimal
import hashlib

# ── Optional PIL ──────────────────────────────────────────────
try:
    from PIL import Image, ImageTk, ImageDraw, ImageOps
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

# ══════════════════════════════════════════════════════════════
#  CONSTANTS & THEME
# ══════════════════════════════════════════════════════════════
DB_FILE    = "bakery_ultra.db"
IMG_DIR    = "product_images"
os.makedirs(IMG_DIR, exist_ok=True)

TAX_RATE   = 0.08   # 8% default tax

C = {
    "bg":      "#0d0d1a",
    "sidebar": "#111120",
    "card":    "#181828",



     
    "card2":   "#21213a",
    "card3":   "#2a2a45",
    "accent":  "#c084fc",  # violet
    "accent2": "#38bdf8",  # sky
    "green":   "#4ade80",
    "red":     "#f87171",
    "yellow":  "#fbbf24",
    "orange":  "#fb923c",
    "pink":    "#f472b6",
    "teal":    "#2dd4bf",
    "text":    "#f1f5f9",
    "sub":     "#64748b",
    "border":  "#2a2a45",
    "white":   "#ffffff",
    "hot":     "#ff6b6b",
}
FH  = ("Segoe UI", 18, "bold")
FT  = ("Segoe UI", 14, "bold")
FM  = ("Segoe UI", 11, "bold")
FB  = ("Segoe UI", 10, "bold")
FL  = ("Segoe UI", 10)
FS  = ("Segoe UI", 9)
FXS = ("Segoe UI", 8)
FMO = ("Consolas", 10)

PRODUCT_ICONS = {
    "bread":"🍞","loaf":"🍞","baguette":"🥖","roll":"🥐",
    "croissant":"🥐","muffin":"🧁","cupcake":"🧁","cake":"🎂",
    "cookie":"🍪","donut":"🍩","doughnut":"🍩","waffle":"🧇",
    "pancake":"🥞","toast":"🍞","bagel":"🥯","pretzel":"🥨",
    "pie":"🥧","tart":"🥧","egg":"🥚","eggs":"🥚","milk":"🥛",
    "butter":"🧈","cheese":"🧀","cream":"🍦","yogurt":"🥛",
    "coffee":"☕","tea":"🍵","juice":"🧃","water":"💧",
    "lemonade":"🍋","shake":"🥤","cocoa":"☕","chocolate":"🍫",
    "vanilla":"🍦","caramel":"🍮","jam":"🍯","honey":"🍯",
    "sandwich":"🥪","wrap":"🌯","pizza":"🍕","sugar":"🧂",
    "flour":"🌾","nut":"🥜","almond":"🥜","ice cream":"🍦",
}

def get_emoji(name, category=""):
    n = name.lower()
    for k, v in PRODUCT_ICONS.items():
        if k in n: return v
    c = category.lower()
    cats = {"bread":"🍞","pastry":"🥐","cake":"🎂","dairy":"🥛",
            "drink":"☕","snack":"🍪","dessert":"🍰","frozen":"🧊"}
    for k, v in cats.items():
        if k in c: return v
    return "🛍️"


# ══════════════════════════════════════════════════════════════
#  DATABASE LAYER
# ══════════════════════════════════════════════════════════════
class DB:
    def __init__(self):
        self.conn = sqlite3.connect(DB_FILE, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._migrate()
        self._seed()

    def _migrate(self):
        c = self.conn
        c.execute("""CREATE TABLE IF NOT EXISTS products (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            price REAL NOT NULL,
            cost  REAL DEFAULT 0,
            stock INTEGER NOT NULL DEFAULT 0,
            category TEXT DEFAULT '',
            image_path TEXT DEFAULT '',
            barcode TEXT DEFAULT '',
            tax_rate REAL DEFAULT 0.08,
            active INTEGER DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS transactions (
            id TEXT PRIMARY KEY,
            cashier TEXT DEFAULT '',
            subtotal REAL,
            discount_pct REAL DEFAULT 0,
            discount_amt REAL DEFAULT 0,
            coupon_code TEXT DEFAULT '',
            tax_amt REAL DEFAULT 0,
            total REAL,
            payment_method TEXT DEFAULT 'cash',
            amount_paid REAL DEFAULT 0,
            change_due REAL DEFAULT 0,
            note TEXT DEFAULT '',
            status TEXT DEFAULT 'complete',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS tx_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tx_id TEXT,
            product_id TEXT,
            product_name TEXT,
            qty INTEGER,
            unit_price REAL,
            tax_rate REAL DEFAULT 0.08,
            subtotal REAL,
            FOREIGN KEY(tx_id) REFERENCES transactions(id)
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS coupons (
            code TEXT PRIMARY KEY,
            description TEXT DEFAULT '',
            type TEXT DEFAULT 'percent',  -- percent | fixed
            value REAL NOT NULL,
            min_order REAL DEFAULT 0,
            max_uses INTEGER DEFAULT 0,
            used_count INTEGER DEFAULT 0,
            expiry TEXT DEFAULT '',
            active INTEGER DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS returns (
            id TEXT PRIMARY KEY,
            tx_id TEXT,
            product_id TEXT,
            product_name TEXT,
            qty INTEGER,
            unit_price REAL,
            refund_amt REAL,
            reason TEXT DEFAULT '',
            cashier TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password_hash TEXT,
            role TEXT DEFAULT 'cashier',
            active INTEGER DEFAULT 1
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS categories (
            name TEXT PRIMARY KEY,
            icon TEXT DEFAULT '📦',
            color TEXT DEFAULT '#a78bfa'
        )""")
        self.conn.commit()

    def _seed(self):
        # Default users
        for u, pw, role in [("admin","admin123","admin"),
                              ("cashier","cash123","cashier")]:
            h = hashlib.sha256(pw.encode()).hexdigest()
            self.conn.execute(
                "INSERT OR IGNORE INTO users VALUES(?,?,?,1)",(u,h,role))
        # Default categories
        for nm, ic, col in [
            ("Bread","🍞",C["yellow"]),("Pastry","🥐",C["orange"]),
            ("Cake","🎂",C["pink"]),("Dairy","🥛",C["accent2"]),
            ("Drinks","☕",C["teal"]),("Snack","🍪",C["green"]),
            ("Frozen","🧊",C["accent"]),("Other","📦",C["sub"]),
        ]:
            self.conn.execute(
                "INSERT OR IGNORE INTO categories VALUES(?,?,?)",(nm,ic,col))
        # Demo products
        demos = [
            ("Sourdough Bread",3.50,1.20,40,"Bread"),
            ("Croissant",2.25,0.80,60,"Pastry"),
            ("Chocolate Cake",18.00,6.00,10,"Cake"),
            ("Blueberry Muffin",2.75,0.90,45,"Pastry"),
            ("Fresh Eggs 6pk",4.00,2.50,30,"Dairy"),
            ("Whole Milk 1L",1.80,0.90,50,"Dairy"),
            ("Vanilla Ice Cream",5.50,2.00,20,"Frozen"),
            ("Cookie Pack",3.00,1.00,35,"Snack"),
            ("Bagel",1.50,0.60,55,"Bread"),
            ("Honey Jar",6.00,2.50,25,"Other"),
            ("Cappuccino",3.80,0.80,99,"Drinks"),
            ("Butter 250g",2.20,1.10,40,"Dairy"),
        ]
        for nm,pr,co,st,cat in demos:
            pid = hashlib.md5(nm.encode()).hexdigest()[:8]
            self.conn.execute(
                "INSERT OR IGNORE INTO products"
                "(id,name,price,cost,stock,category,tax_rate,active)"
                " VALUES(?,?,?,?,?,?,0.08,1)",
                (pid,nm,pr,co,st,cat))
        # Demo coupons
        for code,desc,typ,val,mn in [
            ("WELCOME10","Welcome 10% off","percent",10,0),
            ("FLAT5","$5 flat off","fixed",5,20),
            ("VIP20","VIP 20% discount","percent",20,50),
        ]:
            self.conn.execute(
                "INSERT OR IGNORE INTO coupons"
                "(code,description,type,value,min_order,active)"
                " VALUES(?,?,?,?,?,1)",
                (code,desc,typ,val,mn))
        self.conn.commit()

    # ── Products ──────────────────────────────────────────
    def get_products(self, active_only=True):
        q = "SELECT * FROM products"
        if active_only: q += " WHERE active=1"
        q += " ORDER BY category, name"
        return self.conn.execute(q).fetchall()

    def get_product(self, pid):
        return self.conn.execute(
            "SELECT * FROM products WHERE id=?",(pid,)).fetchone()

    def upsert_product(self, p):
        self.conn.execute("""INSERT INTO products
            (id,name,price,cost,stock,category,image_path,
             barcode,tax_rate,active)
            VALUES(:id,:name,:price,:cost,:stock,:category,
                   :image_path,:barcode,:tax_rate,:active)
            ON CONFLICT(id) DO UPDATE SET
            name=excluded.name, price=excluded.price,
            cost=excluded.cost, stock=excluded.stock,
            category=excluded.category,
            image_path=excluded.image_path,
            barcode=excluded.barcode,
            tax_rate=excluded.tax_rate,
            active=excluded.active""", p)
        self.conn.commit()

    def bulk_update_price(self, ids, pct_change):
        for pid in ids:
            self.conn.execute(
                "UPDATE products SET price=ROUND(price*(1+?/100.0),2)"
                " WHERE id=?",(pct_change,pid))
        self.conn.commit()

    def bulk_update_stock(self, ids, qty_add):
        for pid in ids:
            self.conn.execute(
                "UPDATE products SET stock=MAX(0,stock+?) WHERE id=?",
                (qty_add,pid))
        self.conn.commit()

    def delete_product(self, pid):
        self.conn.execute(
            "UPDATE products SET active=0 WHERE id=?",(pid,))
        self.conn.commit()

    # ── Transactions ──────────────────────────────────────
    def save_transaction(self, tx_dict, items):
        self.conn.execute("""INSERT INTO transactions
            (id,cashier,subtotal,discount_pct,discount_amt,
             coupon_code,tax_amt,total,payment_method,
             amount_paid,change_due,note,status)
            VALUES(:id,:cashier,:subtotal,:discount_pct,:discount_amt,
                   :coupon_code,:tax_amt,:total,:payment_method,
                   :amount_paid,:change_due,:note,:status)""", tx_dict)
        for it in items:
            self.conn.execute("""INSERT INTO tx_items
                (tx_id,product_id,product_name,qty,unit_price,
                 tax_rate,subtotal)
                VALUES(?,?,?,?,?,?,?)""",
                (tx_dict["id"],it["pid"],it["name"],
                 it["qty"],it["price"],it["tax"],it["sub"]))
        self.conn.commit()

    def get_transactions(self, limit=200):
        return self.conn.execute(
            "SELECT * FROM transactions ORDER BY created_at DESC"
            f" LIMIT {limit}").fetchall()

    def get_tx_items(self, tx_id):
        return self.conn.execute(
            "SELECT * FROM tx_items WHERE tx_id=?",(tx_id,)).fetchall()

    def get_transaction(self, tx_id):
        return self.conn.execute(
            "SELECT * FROM transactions WHERE id=?",(tx_id,)).fetchone()

    # ── Coupons ───────────────────────────────────────────
    def get_coupon(self, code):
        return self.conn.execute(
            "SELECT * FROM coupons WHERE code=? AND active=1",
            (code.upper(),)).fetchone()

    def use_coupon(self, code):
        self.conn.execute(
            "UPDATE coupons SET used_count=used_count+1 WHERE code=?",
            (code.upper(),))
        self.conn.commit()

    def get_coupons(self):
        return self.conn.execute(
            "SELECT * FROM coupons ORDER BY created_at DESC").fetchall()

    def upsert_coupon(self, c):
        self.conn.execute("""INSERT INTO coupons
            (code,description,type,value,min_order,max_uses,expiry,active)
            VALUES(:code,:description,:type,:value,:min_order,
                   :max_uses,:expiry,:active)
            ON CONFLICT(code) DO UPDATE SET
            description=excluded.description, type=excluded.type,
            value=excluded.value, min_order=excluded.min_order,
            max_uses=excluded.max_uses, expiry=excluded.expiry,
            active=excluded.active""", c)
        self.conn.commit()

    def delete_coupon(self, code):
        self.conn.execute("DELETE FROM coupons WHERE code=?",(code,))
        self.conn.commit()

    # ── Returns ───────────────────────────────────────────
    def save_return(self, r):
        self.conn.execute("""INSERT INTO returns
            (id,tx_id,product_id,product_name,qty,unit_price,
             refund_amt,reason,cashier)
            VALUES(:id,:tx_id,:product_id,:product_name,:qty,
                   :unit_price,:refund_amt,:reason,:cashier)""", r)
        self.conn.execute(
            "UPDATE products SET stock=stock+? WHERE id=?",
            (r["qty"],r["product_id"]))
        self.conn.commit()

    def get_returns(self):
        return self.conn.execute(
            "SELECT * FROM returns ORDER BY created_at DESC").fetchall()

    # ── Users ─────────────────────────────────────────────
    def verify_user(self, username, password):
        h = hashlib.sha256(password.encode()).hexdigest()
        row = self.conn.execute(
            "SELECT * FROM users WHERE username=? AND password_hash=?"
            " AND active=1",(username,h)).fetchone()
        return row

    # ── Analytics ─────────────────────────────────────────
    def daily_revenue(self, days=30):
        return self.conn.execute("""
            SELECT DATE(created_at) as day, SUM(total) as rev,
                   COUNT(*) as cnt
            FROM transactions WHERE status='complete'
            AND created_at >= DATE('now',?)
            GROUP BY day ORDER BY day""",
            (f"-{days} days",)).fetchall()

    def top_products(self, limit=10):
        return self.conn.execute("""
            SELECT product_name, SUM(qty) as sold,
                   SUM(subtotal) as revenue
            FROM tx_items GROUP BY product_name
            ORDER BY sold DESC LIMIT ?""",(limit,)).fetchall()

    def category_revenue(self):
        return self.conn.execute("""
            SELECT p.category, SUM(ti.subtotal) as rev,
                   SUM(ti.qty) as sold
            FROM tx_items ti
            LEFT JOIN products p ON p.id=ti.product_id
            GROUP BY p.category ORDER BY rev DESC""").fetchall()


# ══════════════════════════════════════════════════════════════
#  IMAGE HELPERS
# ══════════════════════════════════════════════════════════════
_img_cache = {}

def load_img(path, size=(72,72)):
    if not PIL_AVAILABLE or not path or not os.path.exists(path):
        return None
    key = f"{path}_{size}"
    if key in _img_cache:
        return _img_cache[key]
    try:
        img = Image.open(path).convert("RGBA")
        img = ImageOps.fit(img, size, Image.LANCZOS)
        tk_img = ImageTk.PhotoImage(img)
        _img_cache[key] = tk_img
        return tk_img
    except Exception:
        return None

def copy_image(src):
    """Copy image to managed directory, return new path."""
    if not src or not os.path.exists(src):
        return ""
    ext = os.path.splitext(src)[1].lower()
    fname = f"{uuid.uuid4().hex[:12]}{ext}"
    dst = os.path.join(IMG_DIR, fname)
    shutil.copy2(src, dst)
    return dst


# ══════════════════════════════════════════════════════════════
#  UI UTILITIES
# ══════════════════════════════════════════════════════════════
def btn(parent, text, cmd, bg=None, fg=None, w=14, pad=7, font=None, **kw):
    return tk.Button(parent, text=text, command=cmd,
                     bg=bg or C["accent"], fg=fg or C["bg"],
                     font=font or FB, relief="flat",
                     activebackground=C["card3"],
                     activeforeground=C["text"],
                     width=w, cursor="hand2", pady=pad, **kw)

def entry(parent, w=22, show=None, var=None):
    kw = dict(bg=C["card2"], fg=C["text"], font=FL, relief="flat",
              insertbackground=C["accent"], width=w,
              highlightthickness=1,
              highlightbackground=C["border"],
              highlightcolor=C["accent"])
    if show: kw["show"] = show
    if var:  kw["textvariable"] = var
    return tk.Entry(parent, **kw)

def lbl(parent, text, font=None, fg=None, bg=None, **kw):
    return tk.Label(parent, text=text,
                    bg=bg or C["bg"],
                    fg=fg or C["text"],
                    font=font or FL, **kw)

def hsep(parent, color=None):
    return tk.Frame(parent, bg=color or C["border"], height=1)

def card_frame(parent, **kw):
    return tk.Frame(parent, bg=C["card"],
                    highlightthickness=1,
                    highlightbackground=C["border"], **kw)

def tag_lbl(parent, text, color):
    f = tk.Frame(parent, bg=color, padx=6, pady=2)
    tk.Label(f, text=text, bg=color, fg=C["bg"],
             font=FXS).pack()
    return f

def apply_tree_style(name="T"):
    s = ttk.Style()
    s.theme_use("clam")
    s.configure(f"{name}.Treeview",
                background=C["card2"], foreground=C["text"],
                fieldbackground=C["card2"], rowheight=30,
                font=FL, borderwidth=0)
    s.configure(f"{name}.Treeview.Heading",
                background=C["sidebar"], foreground=C["accent"],
                font=FB, relief="flat", padding=6)
    s.map(f"{name}.Treeview",
          background=[("selected", C["accent"])],
          foreground=[("selected", C["bg"])])

def make_tree(parent, cols, heights=12, style_name="T"):
    apply_tree_style(style_name)
    f = tk.Frame(parent, bg=C["bg"])
    f.pack(fill="both", expand=True, padx=16, pady=4)
    t = ttk.Treeview(f, columns=cols, show="headings",
                     style=f"{style_name}.Treeview", height=heights)
    for c in cols:
        t.heading(c, text=c)
        t.column(c, anchor="center", width=100)
    sb = ttk.Scrollbar(f, orient="vertical", command=t.yview)
    t.configure(yscrollcommand=sb.set)
    t.pack(side="left", fill="both", expand=True)
    sb.pack(side="right", fill="y")
    return t

def scrollable_frame(parent):
    """Return (outer_frame, inner_frame) with mousewheel scroll."""
    outer = tk.Frame(parent, bg=C["bg"])
    canvas = tk.Canvas(outer, bg=C["bg"], highlightthickness=0)
    vsb = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
    canvas.configure(yscrollcommand=vsb.set)
    vsb.pack(side="right", fill="y")
    canvas.pack(side="left", fill="both", expand=True)
    inner = tk.Frame(canvas, bg=C["bg"])
    win = canvas.create_window((0,0), window=inner, anchor="nw")
    canvas.bind("<Configure>",
                lambda e: canvas.itemconfig(win, width=e.width))
    inner.bind("<Configure>",
               lambda e: canvas.configure(
                   scrollregion=canvas.bbox("all")))
    def _scroll(e):
        canvas.yview_scroll(-1*(e.delta//120), "units")
    canvas.bind_all("<MouseWheel>", _scroll)
    return outer, inner


# ══════════════════════════════════════════════════════════════
#  LOGIN WINDOW
# ══════════════════════════════════════════════════════════════
class LoginWindow:
    FLOATERS = ["🥐","🍞","🧁","🍩","🥛","🥚","🎂","🍪",
                "🥖","🍦","☕","🧇","🍫","🧈","🥧","🥯"]

    def __init__(self, root, db, on_login):
        self.root     = root
        self.db       = db
        self.on_login = on_login
        self._anim    = []
        self._build()

    def _build(self):
        self.root.configure(bg=C["bg"])
        self.canvas = tk.Canvas(self.root, bg=C["bg"],
                                highlightthickness=0)
        self.canvas.place(relwidth=1, relheight=1)
        self.root.update_idletasks()
        self._floaters()

        # Left branding
        left = tk.Frame(self.root, bg=C["bg"])
        left.place(relx=0.03, rely=0.5, relwidth=0.44, anchor="w")
        lbl(left, "🥐", font=("Segoe UI", 90),
            bg=C["bg"]).pack()
        lbl(left, "SMART BAKERY", font=("Segoe UI", 32, "bold"),
            fg=C["accent"], bg=C["bg"]).pack(pady=(2,0))
        lbl(left, "Ultra POS — Point of Sale System",
            font=("Segoe UI", 11), fg=C["sub"],
            bg=C["bg"]).pack(pady=(4,20))
        strip = tk.Frame(left, bg=C["bg"])
        strip.pack(pady=(0,10))
        for em in ["🍞","🥚","🥛","🍩","🍦","🧁","☕","🧈","🍪","🥐"]:
            tk.Label(strip, text=em, font=("Segoe UI",20),
                     bg=C["card2"], width=3, relief="flat"
                     ).pack(side="left", padx=2, pady=4,
                            ipadx=2, ipady=3)
        for feat in ["✅ SQLite Database","✅ Image Upload",
                     "✅ Tax Engine","✅ Coupon Codes",
                     "✅ Bulk Editing","✅ Returns & Refunds"]:
            tk.Label(left, text=feat, font=FS,
                     fg=C["green"], bg=C["bg"],
                     anchor="w").pack(fill="x", pady=1)

        # Divider
        tk.Frame(self.root, bg=C["border"],
                 width=1).place(relx=0.5, rely=0.06, relheight=0.88)

        # Right login form
        right = tk.Frame(self.root, bg=C["bg"])
        right.place(relx=0.54, rely=0.5,
                    relwidth=0.43, anchor="w")
        form = tk.Frame(right, bg=C["card"], padx=44, pady=42)
        form.pack()

        lbl(form, "👋  Welcome Back",
            font=("Segoe UI", 22, "bold"),
            fg=C["white"], bg=C["card"]).pack(pady=(0,4))
        lbl(form, "Sign in to manage your bakery",
            fg=C["sub"], bg=C["card"]).pack(pady=(0,28))

        # Username
        uf = tk.Frame(form, bg=C["card"]); uf.pack(fill="x", pady=(0,14))
        lbl(uf, "👤  Username", fg=C["sub"],
            bg=C["card"], font=FS).pack(anchor="w", pady=(0,5))
        self.uvar = tk.StringVar()
        ue = entry(uf, 32, var=self.uvar)
        ue.pack(fill="x", ipady=9); ue.focus()

        # Password
        pf = tk.Frame(form, bg=C["card"]); pf.pack(fill="x", pady=(0,24))
        lbl(pf, "🔒  Password", fg=C["sub"],
            bg=C["card"], font=FS).pack(anchor="w", pady=(0,5))
        self.pvar = tk.StringVar()
        pe = entry(pf, 32, show="*", var=self.pvar)
        pe.pack(fill="x", ipady=9)
        pe.bind("<Return>", lambda e: self._login())

        tk.Button(form, text="🚀   Sign In",
                  command=self._login,
                  bg=C["accent"], fg=C["bg"],
                  font=("Segoe UI",14,"bold"),
                  relief="flat", cursor="hand2",
                  pady=12, width=28,
                  activebackground=C["accent2"],
                  activeforeground=C["bg"]).pack()

        hsep(form).pack(fill="x", pady=(20,12))
        lbl(form, "Quick Login:", fg=C["sub"],
            bg=C["card"], font=FS).pack(anchor="w", pady=(0,6))
        qrow = tk.Frame(form, bg=C["card"]); qrow.pack(fill="x")

        def quick(u, p):
            self.uvar.set(u); self.pvar.set(p); self._login()

        for u, p, icon, col in [
            ("admin","admin123","👑  Admin",C["yellow"]),
            ("cashier","cash123","💼  Cashier",C["accent2"]),
        ]:
            tk.Button(qrow, text=icon,
                      command=lambda _u=u, _p=p: quick(_u, _p),
                      bg=C["card2"], fg=col,
                      font=FB, relief="flat",
                      cursor="hand2", padx=14, pady=8,
                      activebackground=C["border"],
                      activeforeground=col
                      ).pack(side="left", padx=(0,8))

        self.err_lbl = lbl(form, "", fg=C["red"],
                            bg=C["card"], font=FS)
        self.err_lbl.pack(pady=(12,0))

    def _floaters(self):
        import random
        w = max(self.root.winfo_width(), 1280)
        h = max(self.root.winfo_height(), 780)
        for em in self.FLOATERS:
            x  = random.randint(20, w-40)
            y  = random.randint(20, h-40)
            dx = random.choice([-1,1]) * random.uniform(0.2,0.6)
            dy = random.choice([-1,1]) * random.uniform(0.1,0.4)
            sz = random.randint(12,24)
            shade = random.choice(["#1a1a2e","#1e1e30",
                                    "#252540","#2a2a45"])
            cid = self.canvas.create_text(
                x, y, text=em, font=("Segoe UI",sz), fill=shade)
            self._animate(cid, dx, dy)

    def _animate(self, cid, dx, dy):
        try:
            self.canvas.move(cid, dx, dy)
            x, y = self.canvas.coords(cid)
            w = max(self.root.winfo_width(), 1280)
            h = max(self.root.winfo_height(), 780)
            if x < 0 or x > w: dx = -dx
            if y < 0 or y > h: dy = -dy
            aid = self.root.after(30, self._animate, cid, dx, dy)
            self._anim.append(aid)
        except Exception: pass

    def _stop_anim(self):
        for a in self._anim:
            try: self.root.after_cancel(a)
            except: pass

    def _login(self):
        u = self.uvar.get().strip()
        p = self.pvar.get().strip()
        row = self.db.verify_user(u, p)
        if row:
            self._stop_anim()
            self.on_login(dict(row))
        else:
            self.err_lbl.config(text="⚠️  Invalid credentials")


# ══════════════════════════════════════════════════════════════
#  PRODUCT FORM (Add / Edit with image support)
# ══════════════════════════════════════════════════════════════
class ProductForm(tk.Toplevel):
    def __init__(self, parent, db, product=None, on_save=None):
        super().__init__(parent)
        self.db        = db
        self.product   = product
        self.on_save   = on_save
        self.img_path  = (product["image_path"] or "") if product else ""
        self._img_ref  = None
        editing = product is not None

        self.title("✏️ Edit Product" if editing else "➕ Add Product")
        self.configure(bg=C["bg"])
        self.geometry("600x780")
        self.minsize(540, 600)
        self.grab_set()
        self._build(editing)

    def _build(self, editing):
        # ── Fixed header ──────────────────────────────────
        hf = tk.Frame(self, bg=C["card2"])
        hf.pack(fill="x", side="top")
        lbl(hf, "✏️  Edit Product" if editing else "➕  New Product",
            font=FT, fg=C["accent"], bg=C["card2"],
            padx=20, pady=14).pack(anchor="w")
        hsep(self).pack(fill="x", side="top")

        # ── Fixed footer (save button always visible) ─────
        footer = tk.Frame(self, bg=C["card2"])
        footer.pack(fill="x", side="bottom")
        hsep(footer).pack(fill="x")
        btn(footer, "💾  Save Product", self._save,
            w=24, pad=12,
            font=("Segoe UI",11,"bold")).pack(padx=20, pady=12)

        # ── Scrollable body ───────────────────────────────
        canvas = tk.Canvas(self, bg=C["bg"], highlightthickness=0)
        vsb = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        body = tk.Frame(canvas, bg=C["bg"])
        win  = canvas.create_window((0, 0), window=body, anchor="nw")

        canvas.bind("<Configure>",
                    lambda e: canvas.itemconfig(win, width=e.width))
        body.bind("<Configure>",
                  lambda e: canvas.configure(
                      scrollregion=canvas.bbox("all")))
        canvas.bind_all("<MouseWheel>",
                        lambda e: canvas.yview_scroll(
                            -1*(e.delta//120), "units"))

        pad = tk.Frame(body, bg=C["bg"])
        pad.pack(fill="both", expand=True, padx=24, pady=16)

        # ── Fields ────────────────────────────────────────
        p = self.product or {}
        self.vars = {}

        fields = [
            ("name",     "🏷️  Product Name",        p.get("name",""),              "str"),
            ("price",    "💰  Selling Price ($)",    str(p.get("price","")) if p.get("price","") != "" else "", "num"),
            ("cost",     "📉  Cost / COGS ($)",      str(p.get("cost",""))  if p.get("cost","")  != "" else "", "num"),
            ("stock",    "📦  Stock Qty",             str(p.get("stock","")) if p.get("stock","") != "" else "", "int"),
            ("category", "🗂️  Category",              p.get("category",""),          "str"),
            ("barcode",  "🔖  Barcode / SKU",        p.get("barcode",""),            "str"),
            ("tax_rate", "🧾  Tax Rate (0.08 = 8%)", str(p.get("tax_rate", 0.08)),  "num"),
        ]

        for key, disp, val, _ in fields:
            rf = tk.Frame(pad, bg=C["bg"]); rf.pack(fill="x", pady=(0,10))
            lbl(rf, disp, fg=C["sub"], bg=C["bg"], font=FS
                ).pack(anchor="w", pady=(0,4))
            v = tk.StringVar(value=val)
            self.vars[key] = v
            e = entry(rf, 44, var=v)
            e.pack(fill="x", ipady=8)

        # ── Image section ──────────────────────────────────
        hsep(pad, C["border"]).pack(fill="x", pady=(8, 12))

        lbl(pad, "🖼️  Product Image", fg=C["accent"],
            bg=C["bg"], font=FM).pack(anchor="w", pady=(0,8))

        # Big preview box
        preview_outer = tk.Frame(pad, bg=C["card2"],
                                  width=120, height=120)
        preview_outer.pack(anchor="w", pady=(0,10))
        preview_outer.pack_propagate(False)

        self.img_lbl = tk.Label(preview_outer, bg=C["card2"],
                                 font=("Segoe UI", 48))
        self.img_lbl.place(relx=0.5, rely=0.5, anchor="center")

        # Current path label
        self.path_var = tk.StringVar(
            value=os.path.basename(self.img_path) if self.img_path else "No image selected")
        path_lbl = tk.Label(pad, textvariable=self.path_var,
                             bg=C["bg"], fg=C["sub"],
                             font=FXS, wraplength=460, justify="left")
        path_lbl.pack(anchor="w", pady=(0,8))

        # Buttons row
        ibf = tk.Frame(pad, bg=C["bg"]); ibf.pack(anchor="w", pady=(0,4))
        tk.Button(ibf, text="📂  Browse Image",
                  command=self._pick_image,
                  bg=C["accent"], fg=C["bg"],
                  font=FB, relief="flat", cursor="hand2",
                  padx=14, pady=8,
                  activebackground=C["accent2"],
                  activeforeground=C["bg"]
                  ).pack(side="left", padx=(0,8))
        tk.Button(ibf, text="🗑️  Remove Image",
                  command=self._clear_image,
                  bg=C["card2"], fg=C["red"],
                  font=FB, relief="flat", cursor="hand2",
                  padx=14, pady=8,
                  activebackground=C["card3"],
                  activeforeground=C["red"]
                  ).pack(side="left")

        # Status label (shows after pick)
        self.img_status = tk.Label(pad, text="", bg=C["bg"],
                                    fg=C["green"], font=FS)
        self.img_status.pack(anchor="w", pady=(4,0))

        # Draw initial preview AFTER all widgets exist
        self._refresh_preview()

        # Update emoji live as name/category change
        self.vars["name"].trace_add("write",
            lambda *_: self._refresh_preview() if not self.img_path else None)
        self.vars["category"].trace_add("write",
            lambda *_: self._refresh_preview() if not self.img_path else None)

    # ── Image helpers ─────────────────────────────────────
    def _refresh_preview(self):
        """Update the 120×120 preview tile."""
        if self.img_path and os.path.exists(self.img_path):
            im = load_img(self.img_path, (110, 110))
            if im:
                self._img_ref = im          # keep reference alive
                self.img_lbl.config(image=im, text="",
                                    width=110, height=110)
                return
        # Fall back to emoji
        name = self.vars["name"].get() if "name" in self.vars else ""
        cat  = self.vars["category"].get() if "category" in self.vars else ""
        em   = get_emoji(name, cat) or "🛍️"
        self.img_lbl.config(image="", text=em,
                             width=None, height=None)

    def _pick_image(self):
        src = filedialog.askopenfilename(
            title="Select Product Image",
            filetypes=[("Image files",
                        "*.png *.jpg *.jpeg *.gif *.bmp *.webp *.tiff")])
        if not src:
            return
        try:
            dst = copy_image(src)           # copies into IMG_DIR
            self.img_path = dst
            _img_cache.clear()              # bust cache so new img loads
            self._img_ref = None
            self._refresh_preview()
            fname = os.path.basename(dst)
            self.path_var.set(fname)
            self.img_status.config(
                text=f"✅  Image saved: {fname}", fg=C["green"])
        except Exception as ex:
            self.img_status.config(
                text=f"❌  Failed to load image: {ex}", fg=C["red"])

    def _clear_image(self):
        self.img_path = ""
        self._img_ref = None
        _img_cache.clear()
        self.path_var.set("No image selected")
        self.img_status.config(text="🗑️  Image removed", fg=C["yellow"])
        self._refresh_preview()

    # ── Save ──────────────────────────────────────────────
    def _save(self):
        try:
            name  = self.vars["name"].get().strip()
            if not name:
                raise ValueError("Product name cannot be empty")
            price_s = self.vars["price"].get().strip()
            stock_s = self.vars["stock"].get().strip()
            cost_s  = self.vars["cost"].get().strip()
            tax_s   = self.vars["tax_rate"].get().strip()

            price = float(price_s) if price_s else 0.0
            cost  = float(cost_s)  if cost_s  else 0.0
            stock = int(stock_s)   if stock_s else 0
            cat   = self.vars["category"].get().strip()
            bar   = self.vars["barcode"].get().strip()
            tax   = float(tax_s)   if tax_s   else 0.08

            pid = (self.product["id"] if self.product
                   else uuid.uuid4().hex[:8])
            self.db.upsert_product({
                "id":         pid,
                "name":       name,
                "price":      price,
                "cost":       cost,
                "stock":      stock,
                "category":   cat,
                "image_path": self.img_path,
                "barcode":    bar,
                "tax_rate":   tax,
                "active":     1,
            })
            if self.on_save:
                self.on_save()
            self.destroy()
        except ValueError as ex:
            messagebox.showerror("Invalid Input", str(ex), parent=self)


# ══════════════════════════════════════════════════════════════
#  COUPON MANAGER DIALOG
# ══════════════════════════════════════════════════════════════
class CouponManager(tk.Toplevel):
    def __init__(self, parent, db):
        super().__init__(parent)
        self.db = db
        self.title("🏷️ Coupon Manager")
        self.configure(bg=C["bg"])
        self.geometry("820x580")
        self.grab_set()
        self._build()

    def _build(self):
        hf = tk.Frame(self, bg=C["card2"]); hf.pack(fill="x")
        lbl(hf, "🏷️  Coupon Manager", font=FT, fg=C["accent"],
            bg=C["card2"], padx=20, pady=14).pack(side="left")
        btn(hf, "➕  New Coupon", self._new_coupon,
            C["green"], w=14
            ).pack(side="right", padx=14, pady=8)
        hsep(self).pack(fill="x")

        self.tree = make_tree(self,
            ("Code","Description","Type","Value","Min Order",
             "Uses","Expiry","Active"), heights=14)
        self.tree.column("Code", width=110)
        self.tree.column("Description", width=160)
        self._load()

        bf = tk.Frame(self, bg=C["bg"]); bf.pack(fill="x", padx=16, pady=8)
        btn(bf, "✏️  Edit Selected", self._edit_sel,
            C["yellow"], fg=C["bg"], w=16).pack(side="left", padx=(0,8))
        btn(bf, "🗑️  Delete Selected", self._del_sel,
            C["red"], w=16).pack(side="left")

    def _load(self):
        self.tree.delete(*self.tree.get_children())
        for c in self.db.get_coupons():
            typ  = "%" if c["type"] == "percent" else "$"
            val  = f"{c['value']}{typ}"
            exp  = c["expiry"] or "Never"
            act  = "✅" if c["active"] else "❌"
            self.tree.insert("", "end", values=(
                c["code"], c["description"], c["type"],
                val, f"${c['min_order']:.0f}",
                c["used_count"], exp, act), iid=c["code"])

    def _form_dialog(self, data=None):
        d = tk.Toplevel(self)
        d.title("Coupon Form"); d.configure(bg=C["bg"])
        d.geometry("440x480"); d.grab_set()

        body = tk.Frame(d, bg=C["bg"]); body.pack(padx=24, pady=20)
        vs = {}

        for k, label, val in [
            ("code","Code",       data["code"] if data else ""),
            ("description","Description", data["description"] if data else ""),
            ("value","Value (number)", str(data["value"]) if data else ""),
            ("min_order","Min Order ($)", str(data["min_order"]) if data else "0"),
            ("max_uses","Max Uses (0=∞)", str(data["max_uses"]) if data else "0"),
            ("expiry","Expiry (YYYY-MM-DD or blank)", data["expiry"] if data else ""),
        ]:
            f = tk.Frame(body, bg=C["bg"]); f.pack(fill="x", pady=(0,10))
            lbl(f, label, fg=C["sub"], bg=C["bg"], font=FS
                ).pack(anchor="w", pady=(0,3))
            v = tk.StringVar(value=val); vs[k] = v
            entry(f, 32, var=v).pack(fill="x", ipady=6)

        # Type toggle
        tf = tk.Frame(body, bg=C["bg"]); tf.pack(fill="x", pady=(0,10))
        lbl(tf, "Type", fg=C["sub"], bg=C["bg"], font=FS
            ).pack(anchor="w", pady=(0,3))
        type_var = tk.StringVar(value=data["type"] if data else "percent")
        for t, label in [("percent","Percent %"),("fixed","Fixed $")]:
            tk.Radiobutton(tf, text=label, variable=type_var, value=t,
                           bg=C["bg"], fg=C["text"],
                           selectcolor=C["card2"],
                           activebackground=C["bg"],
                           font=FS).pack(side="left", padx=(0,14))

        # Active
        act_var = tk.BooleanVar(value=bool(data["active"]) if data else True)
        tk.Checkbutton(body, text="  Active",
                       variable=act_var, bg=C["bg"], fg=C["text"],
                       selectcolor=C["card2"],
                       font=FB).pack(anchor="w", pady=(0,10))

        def save():
            try:
                code = vs["code"].get().strip().upper()
                if not code: raise ValueError("Code required")
                self.db.upsert_coupon({
                    "code": code,
                    "description": vs["description"].get().strip(),
                    "type": type_var.get(),
                    "value": float(vs["value"].get()),
                    "min_order": float(vs["min_order"].get() or 0),
                    "max_uses": int(vs["max_uses"].get() or 0),
                    "expiry": vs["expiry"].get().strip(),
                    "active": int(act_var.get()),
                })
                self._load(); d.destroy()
            except ValueError as ex:
                messagebox.showerror("Error", str(ex), parent=d)

        btn(body, "💾  Save", save, w=16).pack(anchor="w", pady=8)

    def _new_coupon(self): self._form_dialog()

    def _edit_sel(self):
        sel = self.tree.selection()
        if not sel: return
        code = sel[0]
        c = self.db.get_coupon(code)
        if not c:
            # Try without active filter
            c = self.db.conn.execute(
                "SELECT * FROM coupons WHERE code=?",(code,)).fetchone()
        if c: self._form_dialog(dict(c))

    def _del_sel(self):
        sel = self.tree.selection()
        if not sel: return
        if messagebox.askyesno("Delete", f"Delete coupon {sel[0]}?",
                               parent=self):
            self.db.delete_coupon(sel[0])
            self._load()


# ══════════════════════════════════════════════════════════════
#  BULK EDIT DIALOG
# ══════════════════════════════════════════════════════════════
class BulkEditDialog(tk.Toplevel):
    def __init__(self, parent, db, product_ids, on_done=None):
        super().__init__(parent)
        self.db   = db
        self.pids = product_ids
        self.on_done = on_done
        self.title("✏️ Bulk Edit")
        self.configure(bg=C["bg"])
        self.geometry("480x400")
        self.grab_set()
        self._build()

    def _build(self):
        hf = tk.Frame(self, bg=C["card2"]); hf.pack(fill="x")
        lbl(hf, f"✏️  Bulk Edit — {len(self.pids)} products",
            font=FT, fg=C["accent"], bg=C["card2"],
            padx=20, pady=14).pack(anchor="w")
        hsep(self).pack(fill="x")

        body = tk.Frame(self, bg=C["bg"])
        body.pack(fill="both", expand=True, padx=28, pady=20)

        lbl(body, "Adjust Price (%  change, e.g. +10 or -5):",
            fg=C["sub"], bg=C["bg"], font=FS).pack(anchor="w", pady=(0,4))
        self.price_var = tk.StringVar(value="0")
        prow = tk.Frame(body, bg=C["bg"]); prow.pack(fill="x", pady=(0,14))
        entry(prow, 12, var=self.price_var).pack(side="left", ipady=7)
        btn(prow, "Apply Price %", self._apply_price,
            C["yellow"], fg=C["bg"], w=16).pack(side="left", padx=8)

        hsep(body, C["border"]).pack(fill="x", pady=10)

        lbl(body, "Adjust Stock (add/remove qty, e.g. +20 or -5):",
            fg=C["sub"], bg=C["bg"], font=FS).pack(anchor="w", pady=(0,4))
        self.stock_var = tk.StringVar(value="0")
        srow = tk.Frame(body, bg=C["bg"]); srow.pack(fill="x", pady=(0,14))
        entry(srow, 12, var=self.stock_var).pack(side="left", ipady=7)
        btn(srow, "Apply Stock", self._apply_stock,
            C["accent2"], fg=C["bg"], w=16).pack(side="left", padx=8)

        hsep(body, C["border"]).pack(fill="x", pady=10)

        lbl(body, "Set Category for all selected:",
            fg=C["sub"], bg=C["bg"], font=FS).pack(anchor="w", pady=(0,4))
        self.cat_var = tk.StringVar()
        crow = tk.Frame(body, bg=C["bg"]); crow.pack(fill="x", pady=(0,14))
        entry(crow, 18, var=self.cat_var).pack(side="left", ipady=7)
        btn(crow, "Apply Category", self._apply_cat,
            C["pink"], fg=C["bg"], w=16).pack(side="left", padx=8)

    def _apply_price(self):
        try:
            pct = float(self.price_var.get())
            self.db.bulk_update_price(self.pids, pct)
            messagebox.showinfo("Done",
                f"Price updated by {pct:+.1f}% for {len(self.pids)} products.",
                parent=self)
            if self.on_done: self.on_done()
        except ValueError:
            messagebox.showerror("Error","Enter a valid number.", parent=self)

    def _apply_stock(self):
        try:
            qty = int(self.stock_var.get())
            self.db.bulk_update_stock(self.pids, qty)
            messagebox.showinfo("Done",
                f"Stock adjusted by {qty:+d} for {len(self.pids)} products.",
                parent=self)
            if self.on_done: self.on_done()
        except ValueError:
            messagebox.showerror("Error","Enter a valid integer.", parent=self)

    def _apply_cat(self):
        cat = self.cat_var.get().strip()
        if not cat:
            messagebox.showerror("Error","Category cannot be blank.", parent=self)
            return
        for pid in self.pids:
            self.db.conn.execute(
                "UPDATE products SET category=? WHERE id=?",(cat,pid))
        self.db.conn.commit()
        messagebox.showinfo("Done",
            f"Category set to '{cat}' for {len(self.pids)} products.",
            parent=self)
        if self.on_done: self.on_done()


# ══════════════════════════════════════════════════════════════
#  RETURN DIALOG
# ══════════════════════════════════════════════════════════════
class ReturnDialog(tk.Toplevel):
    def __init__(self, parent, db, cashier, on_done=None):
        super().__init__(parent)
        self.db      = db
        self.cashier = cashier
        self.on_done = on_done
        self.title("↩️ Process Return / Refund")
        self.configure(bg=C["bg"])
        self.geometry("640x600")
        self.grab_set()
        self._build()

    def _build(self):
        hf = tk.Frame(self, bg=C["card2"]); hf.pack(fill="x")
        lbl(hf, "↩️  Process Return / Refund",
            font=FT, fg=C["accent"], bg=C["card2"],
            padx=20, pady=14).pack(anchor="w")
        hsep(self).pack(fill="x")

        body = tk.Frame(self, bg=C["bg"]); body.pack(padx=24, pady=16)

        # TX lookup
        tf = tk.Frame(body, bg=C["bg"]); tf.pack(fill="x", pady=(0,12))
        lbl(tf, "🔖  Transaction ID:", fg=C["sub"],
            bg=C["bg"], font=FS).pack(anchor="w", pady=(0,4))
        trow = tk.Frame(body, bg=C["bg"]); trow.pack(fill="x", pady=(0,8))
        self.tx_var = tk.StringVar()
        entry(trow, 20, var=self.tx_var).pack(side="left", ipady=7)
        btn(trow, "🔍 Lookup", self._lookup,
            C["accent2"], fg=C["bg"], w=12).pack(side="left", padx=8)

        # TX info
        self.tx_info = lbl(body, "", fg=C["sub"],
                            bg=C["bg"], font=FS)
        self.tx_info.pack(anchor="w", pady=(0,8))

        # Items list
        lbl(body, "📦  Items in Transaction:",
            fg=C["sub"], bg=C["bg"], font=FS).pack(anchor="w", pady=(0,4))
        self.item_tree = make_tree(
            body, ("Product","Qty","Price","Subtotal"), heights=7)
        self.item_tree.configure(height=7)

        # Return form
        hsep(body, C["border"]).pack(fill="x", pady=10)
        rf = tk.Frame(body, bg=C["bg"]); rf.pack(fill="x", pady=(0,8))
        lbl(rf, "Return Qty:", fg=C["sub"],
            bg=C["bg"], font=FS).pack(side="left")
        self.ret_qty = tk.StringVar(value="1")
        entry(rf, 6, var=self.ret_qty).pack(side="left", padx=8, ipady=6)

        rrf = tk.Frame(body, bg=C["bg"]); rrf.pack(fill="x", pady=(0,8))
        lbl(rrf, "Reason:", fg=C["sub"],
            bg=C["bg"], font=FS).pack(side="left")
        self.reason_var = tk.StringVar()
        entry(rrf, 28, var=self.reason_var).pack(side="left", padx=8, ipady=6)

        btn(body, "↩️  Process Return", self._do_return,
            C["yellow"], fg=C["bg"], w=20).pack(anchor="w", pady=10)

        self.status_lbl = lbl(body, "", fg=C["green"],
                               bg=C["bg"], font=FB)
        self.status_lbl.pack(anchor="w")
        self._tx = None

    def _lookup(self):
        tid = self.tx_var.get().strip().upper()
        tx  = self.db.get_transaction(tid)
        if not tx:
            self.tx_info.config(text="❌  Transaction not found",
                                fg=C["red"])
            self._tx = None; return
        self._tx = dict(tx)
        items = self.db.get_tx_items(tid)
        self._items = [dict(i) for i in items]
        self.tx_info.config(
            text=f"✅  Found: {tx['created_at']}  |  "
                 f"Total: ${tx['total']:.2f}  |  "
                 f"Status: {tx['status']}",
            fg=C["green"])
        self.item_tree.delete(*self.item_tree.get_children())
        for it in self._items:
            self.item_tree.insert("", "end", values=(
                it["product_name"], it["qty"],
                f"${it['unit_price']:.2f}",
                f"${it['subtotal']:.2f}"))

    def _do_return(self):
        if not self._tx:
            messagebox.showerror("Error","Look up a transaction first.",
                                 parent=self); return
        sel = self.item_tree.selection()
        if not sel:
            messagebox.showerror("Error","Select an item to return.",
                                 parent=self); return
        idx = self.item_tree.index(sel[0])
        it  = self._items[idx]
        try:
            qty = int(self.ret_qty.get())
            if qty <= 0 or qty > it["qty"]:
                raise ValueError
        except ValueError:
            messagebox.showerror("Error",
                f"Qty must be 1–{it['qty']}.", parent=self); return
        refund = qty * it["unit_price"]
        reason = self.reason_var.get().strip()
        r = {
            "id":           uuid.uuid4().hex[:10].upper(),
            "tx_id":        self._tx["id"],
            "product_id":   it["product_id"],
            "product_name": it["product_name"],
            "qty":          qty,
            "unit_price":   it["unit_price"],
            "refund_amt":   refund,
            "reason":       reason,
            "cashier":      self.cashier,
        }
        self.db.save_return(r)
        self.status_lbl.config(
            text=f"✅  Refunded ${refund:.2f} — Stock restored.",
            fg=C["green"])
        if self.on_done: self.on_done()


# ══════════════════════════════════════════════════════════════
#  CHECKOUT DIALOG (Payment & Receipt)
# ══════════════════════════════════════════════════════════════
class CheckoutDialog(tk.Toplevel):
    def __init__(self, parent, db, cart, cashier, on_done=None):
        super().__init__(parent)
        self.db       = db
        self.cart     = cart       # list of dicts
        self.cashier  = cashier
        self.on_done  = on_done
        self._coupon  = None
        self.title("✅ Checkout")
        self.configure(bg=C["bg"])
        self.geometry("640x740")
        self.grab_set()
        self._calc()
        self._build()

    # ── Calculation engine ────────────────────────────────
    def _calc(self):
        self.subtotal = sum(it["price"] * it["qty"] for it in self.cart)
        try: disc_pct = float(self.disc_var.get())
        except: disc_pct = 0
        disc_amt_pct = self.subtotal * disc_pct / 100

        coupon_disc = 0
        self._coup_code = ""
        if self._coupon:
            c = self._coupon
            self._coup_code = c["code"]
            if c["type"] == "percent":
                coupon_disc = self.subtotal * c["value"] / 100
            else:
                coupon_disc = min(float(c["value"]), self.subtotal)

        self.disc_total = disc_amt_pct + coupon_disc
        after_disc = max(0, self.subtotal - self.disc_total)

        # Tax — per-item tax rates
        self.tax_amt = sum(
            it["price"] * it["qty"] * it.get("tax_rate", TAX_RATE)
            for it in self.cart)
        # Scale tax if discount applied
        if self.subtotal > 0:
            self.tax_amt *= (after_disc / self.subtotal)

        self.total = after_disc + self.tax_amt

        try:
            paid = float(self.paid_var.get())
            self.change = max(0, paid - self.total)
        except:
            self.change = 0

    def _build(self):
        self.disc_var = tk.StringVar(value="0")
        self.coup_var = tk.StringVar()
        self.paid_var = tk.StringVar()
        self.pay_method = tk.StringVar(value="cash")

        hf = tk.Frame(self, bg=C["card2"]); hf.pack(fill="x")
        lbl(hf, "✅  Checkout", font=FT, fg=C["green"],
            bg=C["card2"], padx=20, pady=14).pack(anchor="w")
        hsep(self).pack(fill="x")

        body = tk.Frame(self, bg=C["bg"]); body.pack(padx=20, pady=14)

        # Cart summary
        lbl(body, "🛒  Order Summary", font=FB, fg=C["accent"],
            bg=C["bg"]).pack(anchor="w", pady=(0,6))
        sf = tk.Frame(body, bg=C["card2"], padx=12, pady=8)
        sf.pack(fill="x", pady=(0,12))
        for it in self.cart:
            rf = tk.Frame(sf, bg=C["card2"]); rf.pack(fill="x", pady=1)
            lbl(rf, f"{get_emoji(it['name'])} {it['name'][:22]}",
                bg=C["card2"], font=FS).pack(side="left")
            lbl(rf, f"x{it['qty']}",
                fg=C["sub"], bg=C["card2"], font=FS).pack(side="left")
            lbl(rf, f"${it['price']*it['qty']:.2f}",
                fg=C["green"], bg=C["card2"], font=FS
                ).pack(side="right")

        # Discount %
        df = tk.Frame(body, bg=C["bg"]); df.pack(fill="x", pady=(0,8))
        lbl(df, "🏷️  Discount %:", bg=C["bg"], font=FS
            ).pack(side="left")
        entry(df, 8, var=self.disc_var).pack(side="left", padx=8, ipady=6)
        self.disc_var.trace_add("write", lambda *_: self._update_totals())

        # Coupon code
        cf = tk.Frame(body, bg=C["bg"]); cf.pack(fill="x", pady=(0,12))
        lbl(cf, "🎫  Coupon Code:", bg=C["bg"], font=FS
            ).pack(side="left")
        entry(cf, 14, var=self.coup_var).pack(side="left", padx=8, ipady=6)
        btn(cf, "Apply", self._apply_coupon,
            C["teal"], fg=C["bg"], w=8, pad=5).pack(side="left")
        self.coup_status = lbl(cf, "", bg=C["bg"], font=FS)
        self.coup_status.pack(side="left", padx=6)

        # Payment method
        pmf = tk.Frame(body, bg=C["bg"]); pmf.pack(fill="x", pady=(0,12))
        lbl(pmf, "💳  Payment:", bg=C["bg"], font=FS).pack(side="left")
        for val, icon in [("cash","💵 Cash"),
                          ("card","💳 Card"),
                          ("mobile","📱 Mobile")]:
            tk.Radiobutton(pmf, text=icon, variable=self.pay_method,
                           value=val, bg=C["bg"], fg=C["text"],
                           selectcolor=C["card2"],
                           activebackground=C["bg"],
                           font=FS).pack(side="left", padx=(8,0))

        # Amount paid
        apf = tk.Frame(body, bg=C["bg"]); apf.pack(fill="x", pady=(0,8))
        lbl(apf, "💵  Amount Paid $:", bg=C["bg"], font=FS
            ).pack(side="left")
        entry(apf, 12, var=self.paid_var).pack(side="left", padx=8, ipady=6)
        self.paid_var.trace_add("write", lambda *_: self._update_totals())

        # Totals panel
        hsep(body, C["border"]).pack(fill="x", pady=10)
        self.totals_frame = tk.Frame(body, bg=C["card"],
                                      padx=16, pady=12)
        self.totals_frame.pack(fill="x")
        self._update_totals()

        # Confirm
        btn(body, "✅  Confirm Sale", self._confirm,
            C["green"], w=22, pad=11,
            font=("Segoe UI",12,"bold")).pack(pady=(16,0))

    def _update_totals(self):
        self._calc()
        for w in self.totals_frame.winfo_children():
            w.destroy()
        rows = [
            ("Subtotal",    f"${self.subtotal:.2f}",  C["text"]),
            ("Discount",    f"-${self.disc_total:.2f}", C["yellow"]),
            ("Tax",         f"${self.tax_amt:.2f}",   C["orange"]),
            ("TOTAL",       f"${self.total:.2f}",     C["green"]),
            ("Change Due",  f"${self.change:.2f}",    C["accent2"]),
        ]
        for title, val, col in rows:
            r = tk.Frame(self.totals_frame, bg=C["card"])
            r.pack(fill="x", pady=2)
            weight = "bold" if title == "TOTAL" else "normal"
            sz = 13 if title == "TOTAL" else 10
            lbl(r, title, bg=C["card"], font=("Segoe UI",sz,weight)
                ).pack(side="left")
            lbl(r, val, bg=C["card"], fg=col,
                font=("Segoe UI",sz,"bold")).pack(side="right")

    def _apply_coupon(self):
        code = self.coup_var.get().strip().upper()
        if not code: return
        c = self.db.get_coupon(code)
        if not c:
            self.coup_status.config(text="❌ Invalid", fg=C["red"])
            self._coupon = None
        elif c["min_order"] > self.subtotal:
            self.coup_status.config(
                text=f"❌ Min order ${c['min_order']:.0f}",
                fg=C["red"])
            self._coupon = None
        else:
            self._coupon = dict(c)
            typ = f"{c['value']:.0f}%" if c["type"]=="percent" else f"${c['value']:.2f}"
            self.coup_status.config(
                text=f"✅ -{typ}", fg=C["green"])
        self._update_totals()

    def _confirm(self):
        if not self.cart:
            messagebox.showwarning("Empty", "Cart is empty!", parent=self)
            return
        tx_id = uuid.uuid4().hex[:8].upper()
        try:
            disc_pct = float(self.disc_var.get() or 0)
            paid     = float(self.paid_var.get() or 0)
        except ValueError:
            messagebox.showerror("Error","Invalid numbers.", parent=self)
            return
        if self.pay_method.get() == "cash" and paid < self.total:
            messagebox.showerror("Error",
                f"Amount paid (${paid:.2f}) < total (${self.total:.2f}).",
                parent=self); return
        # Save to DB
        tx_dict = {
            "id":             tx_id,
            "cashier":        self.cashier,
            "subtotal":       self.subtotal,
            "discount_pct":   disc_pct,
            "discount_amt":   self.disc_total,
            "coupon_code":    self._coup_code,
            "tax_amt":        self.tax_amt,
            "total":          self.total,
            "payment_method": self.pay_method.get(),
            "amount_paid":    paid,
            "change_due":     self.change,
            "note":           "",
            "status":         "complete",
        }
        items = [{
            "pid":   it["id"],
            "name":  it["name"],
            "qty":   it["qty"],
            "price": it["price"],
            "tax":   it.get("tax_rate", TAX_RATE),
            "sub":   it["price"] * it["qty"],
        } for it in self.cart]
        self.db.save_transaction(tx_dict, items)
        # Deduct stock
        for it in self.cart:
            self.db.conn.execute(
                "UPDATE products SET stock=MAX(0,stock-?) WHERE id=?",
                (it["qty"], it["id"]))
        self.db.conn.commit()
        # Use coupon
        if self._coup_code:
            self.db.use_coupon(self._coup_code)
        # Receipt
        self._show_receipt(tx_dict)
        if self.on_done: self.on_done()

    def _show_receipt(self, tx):
        r  = f"{'═'*38}\n  🥐  SMART BAKERY — RECEIPT\n{'═'*38}\n"
        r += f"  ID: {tx['id']}     {datetime.now().strftime('%Y-%m-%d %H:%M')}\n"
        r += f"  Cashier: {tx['cashier']}\n{'─'*38}\n"
        for it in self.cart:
            sub = it["price"] * it["qty"]
            r += (f"  {get_emoji(it['name'])} {it['name'][:18]:<18}"
                  f"  x{it['qty']}  ${sub:.2f}\n")
        r += f"{'─'*38}\n"
        r += f"  Subtotal:    ${tx['subtotal']:.2f}\n"
        if tx["discount_amt"] > 0:
            r += f"  Discount:   -${tx['discount_amt']:.2f}"
            if tx["coupon_code"]:
                r += f"  [{tx['coupon_code']}]"
            r += "\n"
        r += f"  Tax:          ${tx['tax_amt']:.2f}\n"
        r += f"{'─'*38}\n  TOTAL:       ${tx['total']:.2f}\n"
        r += f"  Paid:         ${tx['amount_paid']:.2f}\n"
        r += f"  Change:       ${tx['change_due']:.2f}\n"
        r += f"  Payment:      {tx['payment_method'].upper()}\n"
        r += f"{'═'*38}\n  Thank you! Visit again 🥐"
        messagebox.showinfo("✅  Sale Complete!", r, parent=self)
        self.destroy()


# ══════════════════════════════════════════════════════════════
#  MAIN APPLICATION
# ══════════════════════════════════════════════════════════════
class BakeryApp:
    def __init__(self, root):
        self.root    = root
        self.root.title("🥐 Smart Bakery POS Ultra")
        self.root.geometry("1380x820")
        self.root.minsize(1100, 680)
        self.root.configure(bg=C["bg"])
        self.db      = DB()
        self.user    = None
        self._cart   = []
        self._show_login()

    # ══════════════════════════════════════════════════════
    #  SHELL
    # ══════════════════════════════════════════════════════
    def _show_login(self):
        self._clear_root()
        LoginWindow(self.root, self.db, self._on_login)

    def _on_login(self, user):
        self.user = user
        self._clear_root()
        self._build_shell()
        if user["role"] == "admin":
            self._show_products()
        else:
            self._show_pos()

    def _clear_root(self):
        for w in self.root.winfo_children(): w.destroy()

    def _clear_main(self):
        for w in self.main.winfo_children(): w.destroy()
        _img_cache.clear()

    def _build_shell(self):
        self.sidebar = tk.Frame(self.root, bg=C["sidebar"], width=220)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        # Logo
        lf = tk.Frame(self.sidebar, bg=C["sidebar"])
        lf.pack(fill="x", pady=(22,0))
        lbl(lf, "🥐", font=("Segoe UI",32), bg=C["sidebar"]).pack()
        lbl(lf, "SMART BAKERY", font=("Segoe UI",12,"bold"),
            fg=C["accent"], bg=C["sidebar"]).pack()
        lbl(lf, "Ultra POS v3.0", fg=C["sub"],
            font=FXS, bg=C["sidebar"]).pack(pady=(2,14))
        hsep(self.sidebar).pack(fill="x", padx=14)

        # User badge
        role_icon = "👑" if self.user["role"]=="admin" else "💼"
        bf = tk.Frame(self.sidebar, bg=C["card2"])
        bf.pack(fill="x", padx=12, pady=10)
        lbl(bf, f"{role_icon}  {self.user['username'].title()}",
            font=FB, fg=C["yellow"], bg=C["card2"],
            padx=10, pady=7).pack(anchor="w")
        lbl(bf, f"Role: {self.user['role'].title()}",
            font=FXS, fg=C["sub"], bg=C["card2"],
            padx=10).pack(anchor="w", pady=(0,4))
        hsep(self.sidebar).pack(fill="x", padx=14, pady=2)

        # Navigation
        if self.user["role"] == "admin":
            nav = [
                ("📦","Products",     self._show_products),
                ("➕","Add Product",  lambda: self._open_product_form()),
                ("🔍","Search",        self._show_search),
                ("🏷️","Coupons",       self._show_coupons),
                ("📊","Transactions", self._show_transactions),
                ("↩️","Returns",       self._show_returns_page),
                ("📈","Dashboard",    self._show_dashboard),
                ("⚙️","Settings",     self._show_settings),
            ]
        else:
            nav = [
                ("🛒","New Sale",      self._show_pos),
                ("↩️","Returns",       self._show_returns_page),
                ("📊","Transactions", self._show_transactions),
            ]

        self._nav_btns = {}
        for icon, lt, cmd in nav:
            b = tk.Button(self.sidebar,
                          text=f"  {icon}   {lt}",
                          command=lambda c=cmd, l=lt: self._nav(c, l),
                          bg=C["sidebar"], fg=C["text"],
                          font=("Segoe UI",10), relief="flat",
                          anchor="w", padx=12, pady=11,
                          activebackground=C["card"],
                          activeforeground=C["accent"],
                          cursor="hand2")
            b.pack(fill="x")
            self._nav_btns[lt] = b

        tk.Frame(self.sidebar, bg=C["sidebar"]).pack(expand=True)
        hsep(self.sidebar).pack(fill="x", padx=14, pady=8)

        # Logout
        lw = tk.Frame(self.sidebar, bg=C["sidebar"])
        lw.pack(fill="x", padx=12, pady=(0,20))
        tk.Button(lw, text="  ⏻   Sign Out",
                  command=self._show_login,
                  bg="#2d1520", fg=C["red"],
                  font=("Segoe UI",10,"bold"),
                  relief="flat", anchor="w",
                  padx=12, pady=10,
                  activebackground="#3b1f2b",
                  activeforeground=C["red"],
                  cursor="hand2").pack(fill="x")

        self.main = tk.Frame(self.root, bg=C["bg"])
        self.main.pack(side="right", expand=True, fill="both")

        if nav:
            self._highlight_nav(nav[0][1])

    def _nav(self, cmd, lt):
        self._highlight_nav(lt)
        cmd()

    def _highlight_nav(self, active):
        for lt, b in self._nav_btns.items():
            if lt == active:
                b.config(bg=C["card"], fg=C["accent"],
                         font=("Segoe UI",10,"bold"))
            else:
                b.config(bg=C["sidebar"], fg=C["text"],
                         font=("Segoe UI",10))

    def _page_header(self, title, sub="", extra_widgets=None):
        hf = tk.Frame(self.main, bg=C["card2"])
        hf.pack(fill="x")
        inf = tk.Frame(hf, bg=C["card2"])
        inf.pack(fill="x", padx=22, pady=14)
        lbl(inf, title, font=FT, fg=C["accent"],
            bg=C["card2"]).pack(side="left")
        if sub:
            lbl(inf, sub, fg=C["sub"],
                bg=C["card2"], font=FS).pack(side="left", padx=(12,0))
        if extra_widgets:
            extra_widgets(inf)
        hsep(self.main).pack(fill="x")

    # ══════════════════════════════════════════════════════
    #  PRODUCTS PAGE
    # ══════════════════════════════════════════════════════
    def _show_products(self):
        self._clear_main()
        products = self.db.get_products()
        self._page_header("📦  Inventory",
                          f"{len(products)} active products")

        # Toolbar
        tb = tk.Frame(self.main, bg=C["bg"])
        tb.pack(fill="x", padx=16, pady=8)
        btn(tb, "➕  Add Product",
            lambda: self._open_product_form(),
            C["green"], w=16).pack(side="left", padx=(0,8))
        btn(tb, "🔄  Refresh", self._show_products,
            C["card2"], fg=C["text"], w=10).pack(side="left", padx=(0,8))

        # Category filter
        cats = ["All"] + sorted(set(p["category"]
                                    for p in products if p["category"]))
        self._cat_filter = tk.StringVar(value="All")
        cf = ttk.Combobox(tb, textvariable=self._cat_filter,
                          values=cats, state="readonly", width=14,
                          font=FS)
        cf.pack(side="left", padx=8, ipady=5)
        cf.bind("<<ComboboxSelected>>",
                lambda e: self._refresh_product_grid(products))

        # Search
        lbl(tb, "🔍", bg=C["bg"]).pack(side="left", padx=(8,2))
        self._prod_search = tk.StringVar()
        se = entry(tb, 20, var=self._prod_search)
        se.pack(side="left", ipady=5)
        se.bind("<KeyRelease>",
                lambda e: self._refresh_product_grid(products))

        # Bulk controls
        btn(tb, "✏️  Bulk Edit", self._bulk_edit_selected,
            C["yellow"], fg=C["bg"], w=12
            ).pack(side="right", padx=4)
        btn(tb, "☑️  Select All", self._select_all_products,
            C["card2"], fg=C["text"], w=12
            ).pack(side="right", padx=4)

        # Grid container
        self._grid_outer, self._grid_inner = scrollable_frame(self.main)
        self._grid_outer.pack(fill="both", expand=True, padx=8, pady=4)
        self._product_checkboxes = {}
        self._refresh_product_grid(products)

    def _refresh_product_grid(self, products):
        for w in self._grid_inner.winfo_children(): w.destroy()
        self._product_checkboxes = {}
        cat = self._cat_filter.get() if hasattr(self, "_cat_filter") else "All"
        q   = self._prod_search.get().lower() if hasattr(self,"_prod_search") else ""
        shown = [p for p in products
                 if (cat == "All" or p["category"] == cat)
                 and (q in p["name"].lower() or q in p["category"].lower())]
        COLS = 4
        for i, p in enumerate(shown):
            r, c = divmod(i, COLS)
            self._make_product_card(self._grid_inner, dict(p), r, c)

    def _make_product_card(self, parent, p, row, col):
        outer = tk.Frame(parent, bg=C["card"],
                          highlightthickness=1,
                          highlightbackground=C["border"],
                          padx=12, pady=12)
        outer.grid(row=row, column=col, padx=7, pady=7, sticky="nsew")
        parent.grid_columnconfigure(col, weight=1)

        # Checkbox
        var = tk.BooleanVar()
        self._product_checkboxes[p["id"]] = var
        tk.Checkbutton(outer, variable=var, bg=C["card"],
                       fg=C["accent"], selectcolor=C["card2"],
                       activebackground=C["card"]
                       ).pack(anchor="ne")

        # Image tile
        tile = tk.Frame(outer, bg=C["card2"], width=84, height=84)
        tile.pack(pady=(0,8)); tile.pack_propagate(False)
        im = load_img(p.get("image_path",""), (76,76))
        if im:
            _img_cache[p["id"]+"_card"] = im
            tk.Label(tile, image=im,
                     bg=C["card2"]).place(relx=.5, rely=.5, anchor="center")
        else:
            em = get_emoji(p["name"], p["category"])
            tk.Label(tile, text=em, font=("Segoe UI",30),
                     bg=C["card2"]).place(relx=.5, rely=.5, anchor="center")

        lbl(outer, p["name"], font=FB, bg=C["card"],
            wraplength=155).pack()
        lbl(outer, p["category"], fg=C["sub"],
            bg=C["card"], font=FS).pack()

        irow = tk.Frame(outer, bg=C["card"]); irow.pack(fill="x", pady=5)
        lbl(irow, f"${p['price']:.2f}",
            font=("Segoe UI",12,"bold"),
            fg=C["green"], bg=C["card"]).pack(side="left")
        lbl(irow, f"Cost: ${p['cost']:.2f}",
            fg=C["sub"], bg=C["card"], font=FXS).pack(side="left", padx=6)
        sc = C["red"] if p["stock"] < 5 else C["sub"]
        lbl(irow, f"📦 {p['stock']}",
            fg=sc, bg=C["card"], font=FS).pack(side="right")

        if p.get("barcode"):
            lbl(outer, f"🔖 {p['barcode']}",
                fg=C["sub"], bg=C["card"], font=FXS).pack()

        # Margin badge
        if p["price"] > 0 and p["cost"] > 0:
            margin = (p["price"] - p["cost"]) / p["price"] * 100
            mc = C["green"] if margin > 40 else C["yellow"] if margin > 20 else C["red"]
            lbl(outer, f"Margin: {margin:.0f}%",
                fg=mc, bg=C["card"], font=FXS).pack()

        af = tk.Frame(outer, bg=C["card"]); af.pack(fill="x", pady=(6,0))
        tk.Button(af, text="✏️  Edit",
                  command=lambda _p=p: self._open_product_form(_p),
                  bg=C["card2"], fg=C["yellow"],
                  font=FS, relief="flat", cursor="hand2",
                  padx=8, pady=5).pack(side="left", padx=(0,4))
        tk.Button(af, text="🗑️  Del",
                  command=lambda _p=p: self._delete_product(_p),
                  bg=C["card2"], fg=C["red"],
                  font=FS, relief="flat", cursor="hand2",
                  padx=8, pady=5).pack(side="left")

    def _open_product_form(self, product=None):
        ProductForm(self.root, self.db, product,
                    on_save=self._show_products)

    def _delete_product(self, p):
        if messagebox.askyesno("Delete", f"Archive '{p['name']}'?"):
            self.db.delete_product(p["id"])
            self._show_products()

    def _select_all_products(self):
        for var in self._product_checkboxes.values():
            var.set(True)

    def _bulk_edit_selected(self):
        selected = [pid for pid, var in
                    self._product_checkboxes.items() if var.get()]
        if not selected:
            messagebox.showwarning("Bulk Edit",
                "Select at least one product first.")
            return
        BulkEditDialog(self.root, self.db, selected,
                       on_done=self._show_products)

    # ══════════════════════════════════════════════════════
    #  SEARCH
    # ══════════════════════════════════════════════════════
    def _show_search(self):
        self._clear_main()
        self._page_header("🔍  Product Search")
        tb = tk.Frame(self.main, bg=C["bg"])
        tb.pack(fill="x", padx=16, pady=10)
        sv = tk.StringVar()
        se = entry(tb, 36, var=sv); se.pack(side="left", ipady=7)
        se.focus()

        tree = make_tree(self.main,
            ("","Name","Category","Price","Cost","Stock","Barcode","Margin"))
        tree.column("", width=40); tree.column("Margin", width=80)

        def search(*_):
            q = sv.get().lower()
            tree.delete(*tree.get_children())
            for p in self.db.get_products():
                if q in p["name"].lower() or q in p["category"].lower() \
                   or q in (p["barcode"] or "").lower():
                    margin = ""
                    if p["price"] > 0 and p["cost"] > 0:
                        margin = f"{(p['price']-p['cost'])/p['price']*100:.0f}%"
                    tree.insert("", "end", values=(
                        get_emoji(p["name"],p["category"]),
                        p["name"], p["category"],
                        f"${p['price']:.2f}", f"${p['cost']:.2f}",
                        p["stock"], p["barcode"] or "", margin))

        btn(tb, "🔍  Search", search, w=12).pack(side="left", padx=8)
        se.bind("<KeyRelease>", search)
        search()

    # ══════════════════════════════════════════════════════
    #  POS
    # ══════════════════════════════════════════════════════
    def _show_pos(self):
        self._clear_main()
        self._page_header("🛒  New Sale",
                          "Click products to add to cart")
        self._cart = []

        body = tk.Frame(self.main, bg=C["bg"])
        body.pack(fill="both", expand=True, padx=10, pady=6)

        # ── Left product grid ──────────────────────────────
        left = tk.Frame(body, bg=C["bg"])
        left.pack(side="left", fill="both", expand=True)

        # Category tabs
        tab_frame = tk.Frame(left, bg=C["bg"])
        tab_frame.pack(fill="x", pady=(0,6), padx=4)
        products = self.db.get_products()
        cats = ["All"] + sorted(set(p["category"] for p in products))
        self._pos_cat = tk.StringVar(value="All")

        def make_cat_btn(cat):
            def cmd():
                self._pos_cat.set(cat)
                for b in cat_btns:
                    b.config(bg=C["card2"], fg=C["text"])
                cat_btns[cats.index(cat)].config(
                    bg=C["accent"], fg=C["bg"])
                build_grid()
            return cmd

        cat_btns = []
        for cat in cats:
            b = tk.Button(tab_frame, text=cat,
                          command=make_cat_btn(cat),
                          bg=C["card2"], fg=C["text"],
                          font=FXS, relief="flat",
                          cursor="hand2", padx=10, pady=5,
                          activebackground=C["accent"],
                          activeforeground=C["bg"])
            b.pack(side="left", padx=2)
            cat_btns.append(b)
        cat_btns[0].config(bg=C["accent"], fg=C["bg"])

        # Search
        sf = tk.Frame(left, bg=C["bg"])
        sf.pack(fill="x", padx=4, pady=(0,6))
        lbl(sf, "🔍", bg=C["bg"]).pack(side="left")
        sv = tk.StringVar()
        se = entry(sf, 28, var=sv); se.pack(side="left", padx=4, ipady=5)

        # Grid
        outer, inner = scrollable_frame(left)
        outer.pack(fill="both", expand=True)

        def build_grid(*_):
            for w in inner.winfo_children(): w.destroy()
            cat = self._pos_cat.get()
            q   = sv.get().lower()
            hits = [dict(p) for p in products
                    if (cat == "All" or p["category"] == cat)
                    and (q in p["name"].lower()
                         or q in p["category"].lower())]
            COLS = 3
            for i, p in enumerate(hits):
                r, c = divmod(i, COLS)
                pcard = tk.Frame(inner, bg=C["card"],
                                  highlightthickness=1,
                                  highlightbackground=C["border"],
                                  cursor="hand2", padx=8, pady=8)
                pcard.grid(row=r, column=c, padx=5, pady=5,
                           sticky="nsew")
                inner.grid_columnconfigure(c, weight=1)

                tile = tk.Frame(pcard, bg=C["card2"],
                                width=68, height=68)
                tile.pack(pady=(0,4)); tile.pack_propagate(False)
                im = load_img(p.get("image_path",""), (60,60))
                if im:
                    _img_cache[p["id"]+"_pos"] = im
                    tk.Label(tile, image=im, bg=C["card2"]
                             ).place(relx=.5, rely=.5, anchor="center")
                else:
                    tk.Label(tile, text=get_emoji(p["name"],p["category"]),
                             font=("Segoe UI",26), bg=C["card2"]
                             ).place(relx=.5, rely=.5, anchor="center")

                lbl(pcard, p["name"], font=FB, bg=C["card"],
                    wraplength=135).pack()
                lbl(pcard, f"${p['price']:.2f}",
                    fg=C["green"], bg=C["card"],
                    font=("Segoe UI",11,"bold")).pack()
                sc = C["red"] if p["stock"] < 5 else C["sub"]
                lbl(pcard, f"📦 {p['stock']}",
                    fg=sc, bg=C["card"], font=FXS).pack()

                def click(prod=p):
                    self._pos_add(prod)
                for widget in [pcard, tile] + list(pcard.winfo_children()):
                    widget.bind("<Button-1>",
                                lambda e, f=click: f())

        sv.trace_add("write", build_grid)
        build_grid()

        # ── Right cart panel ───────────────────────────────
        right = tk.Frame(body, bg=C["card"], width=320)
        right.pack(side="right", fill="y", padx=(10,0))
        right.pack_propagate(False)

        lbl(right, "🛒  Cart",
            font=("Segoe UI",13,"bold"),
            fg=C["white"], bg=C["card"],
            padx=16, pady=12).pack(fill="x")
        hsep(right).pack(fill="x")

        self._cart_frame = tk.Frame(right, bg=C["card"])
        self._cart_frame.pack(fill="x")

        hsep(right).pack(fill="x", pady=6)

        # Qty
        qf = tk.Frame(right, bg=C["card"], padx=14)
        qf.pack(fill="x", pady=3)
        lbl(qf, "🔢  Qty:", bg=C["card"], font=FS).pack(side="left")
        self._qty_var = tk.StringVar(value="1")
        entry(qf, 6, var=self._qty_var).pack(side="left", padx=6, ipady=5)

        hsep(right).pack(fill="x", pady=6)

        # Summary
        self._pos_sub_lbl = lbl(right, "Subtotal: $0.00",
                                 font=FL, fg=C["text"],
                                 bg=C["card"], padx=14)
        self._pos_sub_lbl.pack(fill="x")
        self._pos_tax_lbl = lbl(right, f"Tax ({TAX_RATE*100:.0f}%): $0.00",
                                 font=FS, fg=C["orange"],
                                 bg=C["card"], padx=14)
        self._pos_tax_lbl.pack(fill="x")
        self._total_lbl = lbl(right, "Total:  $0.00",
                               font=("Segoe UI",16,"bold"),
                               fg=C["yellow"], bg=C["card"], padx=14)
        self._total_lbl.pack(fill="x", pady=(4,2))

        tk.Button(right, text="🗑️  Clear Cart",
                  command=self._clear_cart,
                  bg=C["card2"], fg=C["red"],
                  font=FS, relief="flat", cursor="hand2",
                  pady=7).pack(fill="x", padx=14, pady=(8,4))

        tk.Button(right, text="↩️  Return / Refund",
                  command=lambda: ReturnDialog(
                      self.root, self.db,
                      self.user["username"]),
                  bg=C["card2"], fg=C["orange"],
                  font=FS, relief="flat", cursor="hand2",
                  pady=7).pack(fill="x", padx=14, pady=4)

        tk.Button(right, text="✅  Checkout",
                  command=self._checkout,
                  bg=C["green"], fg=C["bg"],
                  font=("Segoe UI",13,"bold"),
                  relief="flat", cursor="hand2",
                  pady=12).pack(fill="x", padx=14, pady=(4,0))

    def _pos_add(self, product):
        try:
            qty = int(self._qty_var.get())
            if qty <= 0: raise ValueError
        except ValueError:
            messagebox.showerror("Qty","Enter valid quantity ≥ 1.")
            return
        if product["stock"] < qty:
            messagebox.showerror("Stock",
                f"Only {product['stock']} in stock."); return
        # Check if already in cart
        for it in self._cart:
            if it["id"] == product["id"]:
                it["qty"] += qty
                self._redraw_cart()
                return
        self._cart.append({
            "id":       product["id"],
            "name":     product["name"],
            "price":    product["price"],
            "qty":      qty,
            "tax_rate": product["tax_rate"],
        })
        self._redraw_cart()

    def _redraw_cart(self):
        for w in self._cart_frame.winfo_children(): w.destroy()
        for idx, it in enumerate(self._cart):
            row = tk.Frame(self._cart_frame, bg=C["card"], padx=10, pady=4)
            row.pack(fill="x")
            lbl(row, get_emoji(it["name"]),
                bg=C["card"], font=("Segoe UI",13)).pack(side="left")
            lbl(row, f" {it['name'][:14]}",
                bg=C["card"], font=FS).pack(side="left")
            lbl(row, f" x{it['qty']}", fg=C["sub"],
                bg=C["card"], font=FS).pack(side="left")
            lbl(row, f"${it['price']*it['qty']:.2f}",
                fg=C["green"], bg=C["card"],
                font=FS).pack(side="right", padx=4)
            tk.Button(row, text="✕",
                      command=lambda i=idx: self._remove_item(i),
                      bg=C["card"], fg=C["red"],
                      font=FXS, relief="flat", cursor="hand2",
                      padx=2).pack(side="right")
            hsep(self._cart_frame).pack(fill="x")
        self._refresh_totals()

    def _refresh_totals(self):
        sub = sum(it["price"]*it["qty"] for it in self._cart)
        tax = sum(it["price"]*it["qty"]*it.get("tax_rate",TAX_RATE)
                  for it in self._cart)
        total = sub + tax
        if hasattr(self, "_pos_sub_lbl"):
            self._pos_sub_lbl.config(text=f"Subtotal: ${sub:.2f}")
            self._pos_tax_lbl.config(
                text=f"Tax: ${tax:.2f}")
            self._total_lbl.config(text=f"Total:  ${total:.2f}")

    def _remove_item(self, idx):
        self._cart.pop(idx)
        self._redraw_cart()

    def _clear_cart(self):
        self._cart.clear()
        self._redraw_cart()

    def _checkout(self):
        if not self._cart:
            messagebox.showwarning("Cart","Cart is empty."); return
        CheckoutDialog(self.root, self.db,
                       list(self._cart),
                       self.user["username"],
                       on_done=self._show_pos)

    # ══════════════════════════════════════════════════════
    #  COUPONS
    # ══════════════════════════════════════════════════════
    def _show_coupons(self):
        CouponManager(self.root, self.db)

    # ══════════════════════════════════════════════════════
    #  TRANSACTIONS
    # ══════════════════════════════════════════════════════
    def _show_transactions(self):
        self._clear_main()
        txs = self.db.get_transactions()
        total_rev = sum(t["total"] for t in txs)
        self._page_header("📊  Transaction History",
                          f"{len(txs)} records  •  Revenue: ${total_rev:.2f}")

        # Filter bar
        fb = tk.Frame(self.main, bg=C["bg"])
        fb.pack(fill="x", padx=16, pady=6)
        sv = tk.StringVar()
        se = entry(fb, 20, var=sv); se.pack(side="left", ipady=6)
        lbl(fb, "  Filter by ID / cashier / method",
            fg=C["sub"], bg=C["bg"], font=FS).pack(side="left")

        tree = make_tree(self.main,
            ("ID","Date","Cashier","Subtotal","Disc","Tax",
             "Total","Payment","Status"), heights=16)
        tree.column("ID", width=90)
        tree.column("Date", width=140)
        tree.column("Payment", width=80)

        all_rows = []
        for tx in txs:
            all_rows.append((
                tx["id"], tx["created_at"], tx["cashier"],
                f"${tx['subtotal']:.2f}",
                f"-${tx['discount_amt']:.2f}",
                f"${tx['tax_amt']:.2f}",
                f"${tx['total']:.2f}",
                tx["payment_method"],
                tx["status"]
            ))

        def show_all(*_):
            q = sv.get().lower()
            tree.delete(*tree.get_children())
            for row in all_rows:
                if any(q in str(v).lower() for v in row):
                    tree.insert("", "end", values=row)

        sv.trace_add("write", show_all)
        show_all()

        # Detail view on double click
        def on_dbl(e):
            sel = tree.selection()
            if not sel: return
            tx_id = tree.item(sel[0])["values"][0]
            self._show_tx_detail(tx_id)

        tree.bind("<Double-1>", on_dbl)
        lbl(self.main, "  Double-click a row to view items",
            fg=C["sub"], font=FXS).pack(anchor="w", padx=16)

    def _show_tx_detail(self, tx_id):
        tx    = self.db.get_transaction(tx_id)
        items = self.db.get_tx_items(tx_id)
        if not tx: return
        w = tk.Toplevel(self.root)
        w.title(f"Transaction {tx_id}")
        w.configure(bg=C["bg"]); w.geometry("540x520"); w.grab_set()

        hf = tk.Frame(w, bg=C["card2"]); hf.pack(fill="x")
        lbl(hf, f"🧾  TX {tx_id}", font=FT, fg=C["accent"],
            bg=C["card2"], padx=20, pady=14).pack(anchor="w")
        hsep(w).pack(fill="x")

        body = tk.Frame(w, bg=C["bg"]); body.pack(padx=20, pady=14)
        for label, val in [
            ("Date",    tx["created_at"]),
            ("Cashier", tx["cashier"]),
            ("Payment", tx["payment_method"]),
            ("Coupon",  tx["coupon_code"] or "—"),
        ]:
            rf = tk.Frame(body, bg=C["bg"]); rf.pack(fill="x", pady=2)
            lbl(rf, f"{label}:", fg=C["sub"], bg=C["bg"],
                font=FS).pack(side="left")
            lbl(rf, val, bg=C["bg"], font=FB).pack(side="left", padx=8)

        hsep(body, C["border"]).pack(fill="x", pady=8)
        tree = make_tree(body,
            ("Product","Qty","Price","Tax%","Subtotal"), heights=7)
        tree.configure(height=7)
        for it in items:
            tree.insert("", "end", values=(
                it["product_name"], it["qty"],
                f"${it['unit_price']:.2f}",
                f"{it['tax_rate']*100:.0f}%",
                f"${it['subtotal']:.2f}"))

        hsep(body, C["border"]).pack(fill="x", pady=8)
        for label, val, col in [
            ("Subtotal",   f"${tx['subtotal']:.2f}", C["text"]),
            ("Discount",   f"-${tx['discount_amt']:.2f}", C["yellow"]),
            ("Tax",        f"${tx['tax_amt']:.2f}", C["orange"]),
            ("TOTAL",      f"${tx['total']:.2f}", C["green"]),
        ]:
            rf = tk.Frame(body, bg=C["bg"]); rf.pack(fill="x", pady=1)
            lbl(rf, label, bg=C["bg"], font=FS).pack(side="left")
            lbl(rf, val, bg=C["bg"], fg=col, font=FB).pack(side="right")

    # ══════════════════════════════════════════════════════
    #  RETURNS PAGE
    # ══════════════════════════════════════════════════════
    def _show_returns_page(self):
        self._clear_main()
        self._page_header("↩️  Returns & Refunds")

        # Button to open return dialog
        tb = tk.Frame(self.main, bg=C["bg"])
        tb.pack(fill="x", padx=16, pady=8)
        btn(tb, "➕  New Return",
            lambda: ReturnDialog(self.root, self.db,
                                 self.user["username"],
                                 on_done=self._show_returns_page),
            C["orange"], fg=C["bg"], w=16).pack(side="left")

        # Returns list
        returns = self.db.get_returns()
        total_refunded = sum(r["refund_amt"] for r in returns)
        lbl(self.main,
            f"  Total Refunded: ${total_refunded:.2f}  •  "
            f"{len(returns)} returns",
            fg=C["sub"], font=FS).pack(anchor="w", padx=16, pady=(4,2))

        tree = make_tree(self.main,
            ("Return ID","TX ID","Product","Qty","Refund","Reason",
             "Cashier","Date"), heights=16)
        tree.column("Reason", width=160)
        for r in returns:
            tree.insert("", "end", values=(
                r["id"], r["tx_id"], r["product_name"],
                r["qty"], f"${r['refund_amt']:.2f}",
                r["reason"] or "—",
                r["cashier"], r["created_at"]))

    # ══════════════════════════════════════════════════════
    #  DASHBOARD
    # ══════════════════════════════════════════════════════
    def _show_dashboard(self):
        self._clear_main()
        self._page_header("📈  Dashboard", "Business overview at a glance")

        products = self.db.get_products()
        txs      = self.db.get_transactions(500)
        returns  = self.db.get_returns()
        revenue  = sum(t["total"] for t in txs)
        tax_coll = sum(t["tax_amt"] for t in txs)
        refunded = sum(r["refund_amt"] for r in returns)
        low_stock= [p for p in products if p["stock"] < 5]

        # KPI tiles
        sf = tk.Frame(self.main, bg=C["bg"])
        sf.pack(fill="x", padx=16, pady=14)
        kpis = [
            ("📦","Products",    str(len(products)),     C["accent"]),
            ("💰","Revenue",     f"${revenue:.2f}",      C["green"]),
            ("🧾","Transactions",str(len(txs)),           C["accent2"]),
            ("🧾","Tax Collected",f"${tax_coll:.2f}",    C["orange"]),
            ("↩️","Refunded",    f"${refunded:.2f}",     C["yellow"]),
            ("⚠️","Low Stock",   str(len(low_stock)),    C["red"]),
        ]
        for icon, title, val, color in kpis:
            sc = card_frame(sf, padx=14, pady=12)
            sc.pack(side="left", expand=True, fill="x", padx=5)
            lbl(sc, icon, font=("Segoe UI",22), bg=C["card"]).pack()
            lbl(sc, val, font=("Segoe UI",16,"bold"),
                fg=color, bg=C["card"]).pack()
            lbl(sc, title, fg=C["sub"], bg=C["card"], font=FXS).pack()

        # Two-column layout
        cols = tk.Frame(self.main, bg=C["bg"])
        cols.pack(fill="both", expand=True, padx=16, pady=8)

        # Top products
        left = tk.Frame(cols, bg=C["bg"])
        left.pack(side="left", fill="both", expand=True, padx=(0,8))
        lbl(left, "🏆  Top Products (by units sold)",
            font=FB, fg=C["accent"], bg=C["bg"]).pack(anchor="w", pady=(0,4))
        top = self.db.top_products(8)
        t1 = make_tree(left, ("Product","Sold","Revenue"), heights=8)
        t1.configure(height=8)
        for p in top:
            t1.insert("", "end", values=(
                p["product_name"], p["sold"],
                f"${p['revenue']:.2f}"))

        # Category breakdown
        right = tk.Frame(cols, bg=C["bg"])
        right.pack(side="right", fill="both", expand=True)
        lbl(right, "🗂️  Revenue by Category",
            font=FB, fg=C["accent"], bg=C["bg"]).pack(anchor="w", pady=(0,4))
        cats = self.db.category_revenue()
        t2 = make_tree(right, ("Category","Revenue","Units"), heights=8)
        t2.configure(height=8)
        for c in cats:
            t2.insert("", "end", values=(
                c["category"] or "Unknown",
                f"${c['rev']:.2f}",
                c["sold"]))

        # Low stock alert
        if low_stock:
            lbl(self.main, "⚠️  Low Stock Alerts (< 5 units)",
                font=FB, fg=C["red"], padx=16).pack(anchor="w", pady=(8,4))
            af = tk.Frame(self.main, bg=C["bg"])
            af.pack(fill="x", padx=16)
            for p in low_stock:
                pf = tk.Frame(af, bg=C["card2"], padx=12, pady=6)
                pf.pack(side="left", padx=4, pady=2)
                lbl(pf, get_emoji(p["name"],p["category"]),
                    bg=C["card2"], font=("Segoe UI",20)).pack()
                lbl(pf, p["name"][:16], bg=C["card2"],
                    font=FXS).pack()
                lbl(pf, f"📦 {p['stock']} left",
                    fg=C["red"], bg=C["card2"], font=FXS).pack()

    # ══════════════════════════════════════════════════════
    #  SETTINGS
    # ══════════════════════════════════════════════════════
    def _show_settings(self):
        self._clear_main()
        self._page_header("⚙️  Settings")

        body = tk.Frame(self.main, bg=C["bg"])
        body.pack(padx=24, pady=20, fill="x")

        # Tax rate
        lbl(body, "🧾  Default Tax Rate",
            font=FM, fg=C["accent"], bg=C["bg"]).pack(anchor="w", pady=(0,4))
        tf = tk.Frame(body, bg=C["bg"]); tf.pack(fill="x", pady=(0,14))
        lbl(tf, f"Current: {TAX_RATE*100:.1f}%",
            fg=C["sub"], bg=C["bg"], font=FS).pack(side="left")
        lbl(tf, "(Edit TAX_RATE constant in source to change globally)",
            fg=C["sub"], bg=C["bg"], font=FXS).pack(side="left", padx=8)

        hsep(body, C["border"]).pack(fill="x", pady=12)

        # User management
        lbl(body, "👤  User Accounts",
            font=FM, fg=C["accent"], bg=C["bg"]).pack(anchor="w", pady=(0,8))
        users = self.db.conn.execute(
            "SELECT username, role FROM users WHERE active=1").fetchall()
        t = make_tree(body, ("Username","Role"), heights=5)
        t.configure(height=5)
        for u in users:
            t.insert("", "end", values=(u["username"], u["role"]))

        hsep(body, C["border"]).pack(fill="x", pady=12)

        # DB info
        lbl(body, "🗄️  Database Info",
            font=FM, fg=C["accent"], bg=C["bg"]).pack(anchor="w", pady=(0,6))
        db_size = os.path.getsize(DB_FILE) if os.path.exists(DB_FILE) else 0
        img_count = len(os.listdir(IMG_DIR))
        for label, val in [
            ("DB File:", DB_FILE),
            ("DB Size:", f"{db_size/1024:.1f} KB"),
            ("Image Dir:", IMG_DIR),
            ("Stored Images:", str(img_count)),
            ("PIL Available:", str(PIL_AVAILABLE)),
        ]:
            rf = tk.Frame(body, bg=C["bg"]); rf.pack(fill="x", pady=2)
            lbl(rf, label, fg=C["sub"], bg=C["bg"], font=FS).pack(side="left")
            lbl(rf, val, bg=C["bg"], font=FB).pack(side="left", padx=8)

        hsep(body, C["border"]).pack(fill="x", pady=12)
        btn(body, "🗑️  Clear Image Cache", lambda: (
            _img_cache.clear(),
            messagebox.showinfo("Done","Image cache cleared.")),
            C["card2"], fg=C["text"], w=20).pack(anchor="w")


# ══════════════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    root = tk.Tk()
    root.title("🥐 Smart Bakery POS Ultra")
    app = BakeryApp(root)
    root.mainloop()