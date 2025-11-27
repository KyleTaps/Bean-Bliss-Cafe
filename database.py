import sqlite3
from typing import Dict, Any, List

class Database:
    """
    Manages all interactions with the SQLite database (coffee.db).
    Handles connection, schema initialization, and basic CRUD for users and products.
    """
    DB_NAME = 'coffee.db'

    def __init__(self):
        # Initialises the database and creates tables if they don't exist
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        """Returns a database connection."""
        conn = sqlite3.connect(self.DB_NAME)
        # Use Row factory to return results as dictionaries (easier to work with)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        """Creates the necessary tables for users and products."""
        conn = self._get_connection()
        try:
            with conn:
                # 1. Users Table
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS users (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        fullname TEXT NOT NULL,
                        email TEXT UNIQUE NOT NULL,
                        password TEXT NOT NULL
                    );
                """)
                # 2. Products Table (Sample data for the shop)
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS products (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        name TEXT NOT NULL,
                        description TEXT,
                        roast TEXT,
                        origin TEXT,
                        price REAL
                    );
                """)
                # Insert initial sample products if none exist
                if not conn.execute("SELECT 1 FROM products LIMIT 1").fetchone():
                     conn.executemany("INSERT INTO products (name, description, roast, origin, price) VALUES (?, ?, ?, ?, ?)", [
                        ("Ethiopian Yirgacheffe", "Floral and citrus notes.", "Light", "Ethiopia", 18.99),
                        ("Guatemalan Antigua", "Rich, smoky, and chocolatey.", "Medium", "Guatemala", 16.50),
                        ("Sumatra Mandheling", "Earthy and bold, low acidity.", "Dark", "Indonesia", 17.25)
                    ])
        except sqlite3.Error as e:
            print(f"Database Initialization Error: {e}")
        finally:
            conn.close()

    def create_user(self, fullname: str, email: str, hashed_password: str) -> None:
        """Inserts a new user into the database."""
        sql = "INSERT INTO users (fullname, email, password) VALUES (?, ?, ?)"
        conn = self._get_connection()
        try:
            with conn:
                conn.execute(sql, (fullname, email, hashed_password))
        except sqlite3.IntegrityError:
            # This handles the case where the email is already UNIQUE
            raise ValueError("Email already exists.")
        finally:
            conn.close()

    def get_user_by_email(self, email: str) -> Dict[str, Any] | None:
        """Retrieves a user's record by email."""
        sql = "SELECT id, fullname, email, password FROM users WHERE email = ?"
        conn = self._get_connection()
        try:
            user = conn.execute(sql, (email,)).fetchone()
            # Convert sqlite3.Row to a standard dictionary if found
            return dict(user) if user else None
        finally:
            conn.close()

    def get_all_products(self) -> List[Dict[str, Any]]:
        """Retrieves all products."""
        sql = "SELECT id, name, description, roast, origin, price FROM products"
        conn = self._get_connection()
        try:
            products = conn.execute(sql).fetchall()
            return [dict(p) for p in products]
        finally:
            conn.close()

# Initialize the database immediately when this module is imported
db_manager = Database()