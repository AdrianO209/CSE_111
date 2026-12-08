import sqlite3
from dataclasses import dataclass
from sqlite3 import Error


@dataclass
class SessionContext:
    conn: sqlite3.Connection
    user_id: int
    username: str
    is_verified: bool = True


def prompt_non_empty(label: str, min_len: int = 1, max_len: int = 64) -> str | None:
    while True:
        raw = input(label).strip()
        if raw.lower() in {"q", "cancel"}:
            return None
        if len(raw) < min_len:
            print(
                f"Input must be at least {min_len} character(s). Type 'cancel' to go back."
            )
            continue
        if len(raw) > max_len:
            print(
                f"Input must be at most {max_len} characters. Type 'cancel' to go back."
            )
            continue
        return raw


CANCEL_KEYS = {"0", "q", "b"}


def prompt_value(label: str) -> str | None:
    value = input(label).strip()

    if value.lower() in CANCEL_KEYS:
        print("Order cancelled.")
        print()
        return None
    return value


def login_user(conn: sqlite3.Connection) -> SessionContext | None:
    print("\n--- Demo Log In (or type 'cancel' to go back) ---")
    username = prompt_non_empty("Username: ", min_len=1, max_len=32)
    if username is None:
        return None

    password = prompt_non_empty("Password: ", min_len=1, max_len=128)
    if password is None:
        return None

    row = conn.execute(
        "SELECT user_id, username, password FROM users WHERE username = ?",
        (username,),
    ).fetchone()

    if row is None or password != row["password"]:
        print("Invalid username or password.")
        return None

    print(f"Welcome back, {row['username']}!")
    print()
    return SessionContext(
        conn=conn,
        user_id=row["user_id"],
        username=row["username"],
        is_verified=True,
    )


def create_account(conn: sqlite3.Connection) -> SessionContext | None:
    print("\n--- Demo Create Account (or type 'cancel' to go back) ---")
    name = prompt_non_empty("Full name: ", min_len=1, max_len=100)
    if name is None:
        return None

    while True:
        username = prompt_non_empty(
            "Choose a username (3-32 chars): ", min_len=3, max_len=32
        )
        if username is None:
            return None
        if not all(ch.isalnum() or ch in {"_", "-"} for ch in username):
            print("Use only letters, numbers, underscores ('_'), or hyphens ('-').")
            continue

        existing = conn.execute(
            "SELECT 1 FROM users WHERE username = ?",
            (username,),
        ).fetchone()
        if existing is not None:
            print("That username is already taken. Try another.")
            continue
        break

    password = prompt_non_empty(
        "Choose a password (min 4 chars): ", min_len=4, max_len=128
    )
    if password is None:
        return None

    confirm = prompt_non_empty("Confirm password: ", min_len=4, max_len=128)
    if confirm is None:
        return None

    if password != confirm:
        print("Passwords did not match. Account was not created.")
        return None

    try:
        with conn:
            cursor = conn.execute(
                "INSERT INTO users (name, username, password) VALUES (?, ?, ?)",
                (name, username, password),
            )
            user_id = cursor.lastrowid
    except Error as e:
        print(f"Could not create account: {e}")
        return None

    if user_id is None:
        print("Could not retrieve new user ID after account creation.")
        return None

    print(f"Demo account created for '{username}' (ID: {user_id}).")
    return SessionContext(
        conn=conn,
        user_id=user_id,
        username=username,
        is_verified=True,
    )


def auth_menu(conn: sqlite3.Connection) -> SessionContext | None:
    while True:
        print("\n=== StoqX Demo Account Access ===")
        print("[1] Log in")
        print("[2] Create account")
        print("[0] Exit")

        choice = input("Select an option: ").strip()
        if choice == "1":
            session = login_user(conn)
            if session is not None:
                return session
        elif choice == "2":
            session = create_account(conn)
            if session is not None:
                return session
        elif choice == "0":
            return None
        else:
            print("Invalid selection. Please enter 1, 2, or 0.")


def open_connection(_dbFile: str) -> sqlite3.Connection | None:
    conn = None

    try:
        conn = sqlite3.connect(_dbFile)
        conn.row_factory = sqlite3.Row
        print(f"Successfully Connected to {_dbFile}")
    except Error as e:
        print(e)

    return conn


def close_connection(conn: sqlite3.Connection, _dbFile: str) -> None:
    try:
        conn.close()
        print(f"Successfully Closed Connection to {_dbFile}")
    except Error as e:
        print(e)


def require_verified(session: SessionContext) -> bool:
    if not session.is_verified:
        print("Session is not verified.")
        return False
    return True


def view_user_holdings(session: SessionContext) -> None:
    if not require_verified(session):
        return

    try:
        rows = session.conn.execute(
            """
            SELECT portfolio_name, ticker, company_name, shares_owned, average_purchase_price, ROUND(shares_owned * average_purchase_price) AS position_cost
            FROM view_user_holdings
            WHERE user_id = ?
            ORDER BY portfolio_name, ticker;
            """,
            (session.user_id,),
        ).fetchall()
    except Error as e:
        print(f"Database error: {e}")
        return

    if not rows:
        print(f"No holdings found for {session.username} (ID: {session.user_id}).")
        return

    print()
    total = 0.0

    for row in rows:
        cost = float(row["position_cost"])
        total += cost
        print(
            f"{row['portfolio_name']} | {row['ticker']} | {row['company_name']} | {row['shares_owned']} @ ${row['average_purchase_price']:.2f} = ${cost:.2f}"
        )
    print(f"Total Invested Capital: ${total:.2f}")
    print()


def view_user_watchlist(session: SessionContext) -> None:
    if not require_verified(session):
        return

    try:
        rows = session.conn.execute(
            """
            SELECT watchlists.list_name, watchlist_items.ticker, watchlist_items.date_added
            FROM watchlists
            JOIN watchlist_items ON watchlist_items.watchlist_id = watchlists.watchlist_id
            WHERE watchlists.user_id = ?;
            """,
            (session.user_id,),
        ).fetchall()

        if not rows:
            print(f"No watchlist found for {session.username}")
            return

        print()
        for list_name, ticker, date_added in rows:
            print(f"{list_name} | {ticker} | Added: {date_added}")
        print()

    except Error as e:
        print(e)


def execute_buy_order(session: SessionContext) -> None:
    if not require_verified(session):
        return

    try:
        portfolios = session.conn.execute(
            """
            SELECT portfolio_id, portfolio_name
            FROM portfolios
            WHERE user_id = ?
            ORDER BY portfolio_id;
            """,
            (session.user_id,),
        ).fetchall()

        if not portfolios:
            print("No portfolios found on your account.")

        print("\nSelect a portfolio for this BUY order:")

        for p in portfolios:
            print(f"[{p['portfolio_id']}] {p['portfolio_name']}")

        raw_portfolio = prompt_value("Portfolio ID (0/q/b to cancel): ")
        if raw_portfolio is None:
            return

        if not raw_portfolio.isdigit():
            print("Invalid portfolio ID.")
            return

        portfolio_id = int(raw_portfolio)
        valid_ids = {int(p["portfolio_id"]) for p in portfolios}
        if portfolio_id not in valid_ids:
            print("Portfolio does not belong to your account.")

        raw_ticker = prompt_value("Ticker (e.g., APPL) (0/q/b to cancel): ")
        if raw_ticker is None:
            return

        ticker = raw_ticker.upper()
        if not ticker:
            print("Ticker is required.")
            return

        raw_qty = prompt_value("Quantity (0/q/b to cancel): ")
        if raw_qty is None:
            return

        if not raw_qty.isdigit() or int(raw_qty) <= 0:
            print("Quantity must be a positive whole number.")
            return

        quantity = int(raw_qty)

        raw_price = prompt_value("Execution price (0/q/b to cancel): ")
        if raw_price is None:
            return

        try:
            price = float(raw_price)
        except ValueError:
            print("Price must be a valid number.")
            return

        if price < 0:
            print("Price cannot be negative.")
            return

        with session.conn:
            cursor = session.conn.execute(
                """
                INSERT INTO orders(order_type, quantity, price, status, user_id, ticker, portfolio_id)
                VALUES ('BUY', ?, ?, 'PENDING', ?, ?, ?);
                """,
                (quantity, price, session.user_id, ticker, portfolio_id),
            )

            order_id = cursor.lastrowid
            session.conn.execute(
                """
                UPDATE orders
                SET status = 'EXECUTED'
                WHERE order_id = ?;
                """,
                (order_id,),
            )

        print(f"Executed BUY order #{order_id}: {quantity} {ticker} @ ${price:.2f}.")
    except Error as e:
        print(e)


def execute_sell_order(session: SessionContext) -> None:
    if not require_verified(session):
        return

    try:
        portfolios = session.conn.execute(
            """
            SELECT portfolio_id, portfolio_name
            FROM portfolios
            WHERE user_id = ?
            ORDER BY portfolio_id;
            """,
            (session.user_id,),
        ).fetchall()

        if not portfolios:
            print("No portfolios found for your account.")

        print("\nSelect a portfolio for this SELL order:")

        for p in portfolios:
            print(f"[{p['portfolio_id']}] {p['portfolio_name']}")

        raw_portfolio = prompt_value("Portfolio ID (0/q/b to cancel): ")
        if raw_portfolio is None:
            return

        if not raw_portfolio.isdigit():
            print("Invalid portfolio ID.")
            return

        portfolio_id = int(raw_portfolio)
        valid_ids = {int(p["portfolio_id"]) for p in portfolios}

        if portfolio_id not in valid_ids:
            print("Portfolio does not belong to your accoount.")
            return

        raw_ticker = prompt_value("Ticker (e.g., AAPL, 0/q/b to cancel): ")
        if raw_ticker is None:
            return

        ticker = raw_ticker.upper()
        if not ticker:
            print("Ticker is required.")

        holding = session.conn.execute(
            """
            SELECT shares_owned
            FROM holdings
            WHERE portfolio_id = ? AND ticker = ?;
            """,
            (portfolio_id, ticker),
        ).fetchone()

        if holding is None or int(holding["shares_owned"] <= 0):
            print(
                f"You do not hold any shares of {ticker} in portfolio #{portfolio_id}."
            )
            return

        available_shares = int(holding["shares_owned"])
        print(f"Available shares in portfolio #{portfolio_id}: {available_shares}")

        raw_qty = prompt_value("Quantity to sell (0/q/b to cancel): ")
        if raw_qty is None:
            return

        if not raw_qty.isdigit() or int(raw_qty) <= 0:
            print("Quantity must be a positive whole number.")
            return

        quantity = int(raw_qty)

        if quantity > available_shares:
            print(f"Insufficient shares: you only have {available_shares} {ticker}.")
            return

        raw_price = prompt_value("Execution price (0/q/b to cancel): ")
        if raw_price is None:
            return

        try:
            price = float(raw_price)
        except ValueError:
            print("Price must be a valid number.")
            return

        if price < 0:
            print("Price cannot be negative.")

        with session.conn:
            cursor = session.conn.execute(
                """
                INSERT INTO ORDERS (order_type, quantity, price, status, user_id, ticker, portfolio_id)
                VALUES ('SELL', ?, ?, 'PENDING', ?, ?, ?);
                """,
                (quantity, price, session.user_id, ticker, portfolio_id),
            )

            order_id = cursor.lastrowid
            session.conn.execute(
                """
                UPDATE orders
                SET status = 'EXECUTED'
                WHERE order_id = ?;
                """,
                (order_id,),
            )
        print(f"Executed SELL order #{order_id}: {quantity} {ticker} @ ${price:.2f}.")
    except Error as e:
        print(f"Databse error: {e}")


def print_menu(session: SessionContext) -> None:
    print(f"""=== StoqX Portfolio Manager ({session.username} | ID: {session.user_id}) ===
    1. View user holdings & invested capital
    2. View user watchlist
    3. Execute a BUY order
    4. Execute a SELL order
    5. Update an order status
    6. Remove a ticker from a watchlist
    7. Create a watchlist
    0. exit

    Press ? to print this menu again
    """)


def run_menu(session: SessionContext) -> None:
    print_menu(session)
    while True:
        choice = input("Select an option: ").strip()

        if choice == "1":
            view_user_holdings(session)
        elif choice == "2":
            view_user_watchlist(session)
        elif choice == "3":
            execute_buy_order(session)
        elif choice == "4":
            execute_sell_order(session)
        elif choice == "0":
            print("Exiting StoqX.")
            break
        elif choice == "?":
            print()
            print_menu(session)
        else:
            print("Invalid option. Press ? to view the menu.")


def main():
    db = "dbase.sqlite3"

    conn = open_connection(db)
    if conn is None:
        return

    try:
        session = auth_menu(conn)
        if session is None:
            print("Goodbye.")
            return

        run_menu(session)
    finally:
        close_connection(conn, db)


if __name__ == "__main__":
    main()
