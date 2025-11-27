from flask import Flask, render_template, request, redirect, session, url_for, flash
from werkzeug.security import generate_password_hash, check_password_hash
import time
import sqlite3
from database import db_manager
from functools import wraps

app = Flask(__name__)
app.secret_key = 'bean_bliss_cafe_secret_key_12345'


# --- Utility Functions ---

def login_required(f):
    """A simple decorator to check if a user is logged in."""

    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("You need to log in to access that page.", "warning")
            return redirect(url_for('index'))
        return f(*args, **kwargs)

    return decorated_function


# --- Product Data Utility ---
def get_product_map():
    """Fetches all products and returns them mapped by ID for easy lookup."""
    products_list = db_manager.get_all_products()
    return {p['id']: p for p in products_list}


# --- Cart Management Functions ---

def get_cart_data():
    """Initializes the cart in the session and returns its current contents and total."""
    if 'cart' not in session:
        session['cart'] = []  # Cart is a list of dictionaries: [{'id': 1, 'qty': 2}]

    product_map = get_product_map()
    cart_items = []
    cart_total = 0.0

    # Build detailed cart items for rendering
    for item in session['cart']:
        product_id = item['id']
        quantity = item['qty']

        if product_id in product_map:
            product = product_map[product_id]
            line_total = product['price'] * quantity

            cart_items.append({
                'product': product,
                'quantity': quantity,
                'line_total': line_total
            })
            cart_total += line_total

    return cart_items, cart_total


# --- Public Routes (Before Login) ---

@app.route('/')
def index():
    """Renders the public landing page with auth forms."""
    if 'user_id' in session:
        return redirect(url_for('home'))
    return render_template('index.html')


@app.route('/about')
def about():
    """Renders the static About Us section."""
    return render_template('index.html', active_tab='about')


@app.route('/register', methods=['POST'])
def register():
    """Handles user registration."""
    fullname = request.form.get('fullname')
    email = request.form.get('new_email')
    password = request.form.get('new_password')

    if not all([fullname, email, password]):
        flash("All fields are required for registration.", "danger")
        return redirect(url_for('index', active_tab='register'))

    hashed_pw = generate_password_hash(password)

    try:
        db_manager.create_user(fullname, email, hashed_pw)
        flash("Registration successful! Please log in now.", "success")
        return redirect(url_for('index', active_tab='login'))
    except ValueError as e:
        flash(f"Registration Error: {e}", "danger")
        return redirect(url_for('index', active_tab='register'))
    except Exception as e:
        print(f"FATAL REGISTRATION ERROR: {e}")
        flash("An unexpected error occurred during registration. Please check the server logs.", "danger")
        return redirect(url_for('index', active_tab='register'))


@app.route('/login', methods=['POST'])
def login():
    """Handles user login."""
    email = request.form.get('email')
    password = request.form.get('password')

    user = db_manager.get_user_by_email(email)

    if user and check_password_hash(user['password'], password):
        session['user_id'] = user['id']
        session['user_name'] = user['fullname'].split(' ')[0]
        flash(f"Welcome back, {session['user_name']}!", "success")
        return redirect(url_for('home'))
    else:
        flash("Invalid email or password. Please try again.", "danger")
        return redirect(url_for('index', active_tab='login'))


@app.route('/logout')
def logout():
    """Logs out the user by clearing the session."""
    session.pop('user_id', None)
    session.pop('user_name', None)
    session.pop('cart', None)  # Clear cart on logout
    flash("You have been logged out.", "info")
    return redirect(url_for('index'))


# --- Authenticated Routes (After Login) ---

@app.route('/home')
@login_required
def home():
    """The main landing page after successful login."""
    promotions = [
        {"title": "Weekend Brew", "desc": "15% off all medium roasts this weekend only."},
        {"title": "Loyalty Bonus", "desc": "Earn double points on any drink menu purchase today."}
    ]
    return render_template('home.html', promotions=promotions)


@app.route('/shop')
@login_required
def shop_coffee():
    """The coffee product shop page."""
    products = db_manager.get_all_products()

    roast_filter = request.args.get('roast')
    origin_filter = request.args.get('origin')

    if roast_filter or origin_filter:
        filtered_products = [p for p in products if
                             (not roast_filter or p['roast'].lower() == roast_filter.lower()) and
                             (not origin_filter or p['origin'].lower() == origin_filter.lower())]
        products = filtered_products

    roast_options = sorted(list(set(p['roast'] for p in db_manager.get_all_products())))
    origin_options = sorted(list(set(p['origin'] for p in db_manager.get_all_products())))

    # Pass cart count to the template
    cart_count = sum(item['qty'] for item in session.get('cart', []))

    return render_template('shop_coffee.html',
                           products=products,
                           roast_options=roast_options,
                           origin_options=origin_options,
                           selected_roast=roast_filter,
                           selected_origin=origin_filter,
                           cart_count=cart_count)


# --- New Cart Routes ---

@app.route('/add_to_cart', methods=['POST'])
@login_required
def add_to_cart():
    """Handles adding a product to the session cart."""
    try:
        product_id = int(request.form.get('product_id'))
        quantity = int(request.form.get('quantity'))
    except (TypeError, ValueError):
        flash("Invalid product or quantity.", "danger")
        return redirect(url_for('shop_coffee'))

    if quantity <= 0:
        flash("Quantity must be greater than zero.", "danger")
        return redirect(url_for('shop_coffee'))

    # Initialize cart if it doesn't exist
    if 'cart' not in session:
        session['cart'] = []

    # Check if product is already in the cart
    found = False
    for item in session['cart']:
        if item['id'] == product_id:
            item['qty'] += quantity
            found = True
            break

    if not found:
        # Add new item to cart
        session['cart'].append({'id': product_id, 'qty': quantity})

    # Mark the session as modified so Flask saves the list changes
    session.modified = True

    product_map = get_product_map()
    product_name = product_map.get(product_id, {}).get('name', 'Item')
    flash(f"{quantity} x {product_name} added to cart!", "success")
    return redirect(url_for('shop_coffee'))


@app.route('/cart')
@login_required
def view_cart():
    """Displays the current contents of the shopping cart."""
    cart_items, cart_total = get_cart_data()
    return render_template('cart.html', cart_items=cart_items, cart_total=cart_total)


@app.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    """Simulates the payment and order confirmation process."""
    cart_items, cart_total = get_cart_data()

    if not cart_items:
        flash("Your cart is empty. Please add items to checkout.", "warning")
        return redirect(url_for('shop_coffee'))

    # Simulate payment processing (POST request)
    if request.method == 'POST':
        # Simulate clearing the cart and creating an order
        session.pop('cart', None)
        session.modified = True

        # Simulate generating a random order ID for confirmation
        order_id = int(time.time() * 1000) % 100000

        flash(f"Payment successful! Your order #{order_id} has been placed.", "success")
        return render_template('checkout.html', order_id=order_id, total=cart_total)

    # Render checkout confirmation page (GET request)
    return render_template('cart.html', cart_items=cart_items, cart_total=cart_total)


# --- Remaining Authenticated Routes ---

@app.route('/menu')
@login_required
def menu_drinks():
    """Daily and seasonal fresh drinks menu."""
    menu_items = [
        {"name": "Iced Oat Latte", "desc": "Creamy oat milk with a double shot of espresso.", "price": 5.50,
         "seasonal": False},
        {"name": "Pumpkin Spice Heaven", "desc": "Seasonal favorite! Espresso, steamed milk, and pumpkin spice syrup.",
         "price": 6.25, "seasonal": True},
        {"name": "Cold Brew Tonic", "desc": "A refreshing mix of cold brew, tonic water, and a slice of orange.",
         "price": 4.75, "seasonal": False},
    ]
    return render_template('menu_drinks.html', menu_items=menu_items)


@app.route('/track', methods=['GET', 'POST'])
@login_required
def track_order():
    """Page for customers to track their order status."""
    status = None
    order_id = None

    if request.method == 'POST':
        order_id = request.form.get('order_id')

        if order_id:
            time.sleep(1)

            try:
                last_digit = int(order_id[-1])
                if last_digit % 3 == 0:
                    status = {"id": order_id, "message": "Out for Delivery", "stage": "Final Stage"}
                elif last_digit % 3 == 1:
                    status = {"id": order_id, "message": "Preparing Order", "stage": "Brewing"}
                else:
                    status = {"id": order_id, "message": "Order Received", "stage": "Confirmed"}
            except ValueError:
                status = {"id": order_id, "message": "Invalid Order ID format.", "stage": "Error"}
        else:
            flash("Please enter a valid order number.", "danger")

    return render_template('track_order.html', order_id=order_id, status=status)


if __name__ == '__main__':
    db_manager._init_db()
    app.run(debug=True)