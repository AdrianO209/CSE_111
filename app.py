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
        print("Cancelled.")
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
        conn.execute("PRAGMA foreign_keys = ON;")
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
            SELECT portfolio_name, ticker, company_name, shares_owned, average_purchase_price, ROUND(shares_owned * average_purchase_price, 2) AS position_cost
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
            LEFT JOIN watchlist_items ON watchlist_items.watchlist_id = watchlists.watchlist_id
            WHERE watchlists.user_id = ?
            ORDER BY watchlists.watchlist_id, watchlist_items.ticker;
            """,
            (session.user_id,),
        ).fetchall()

        if not rows:
            print(f"No watchlist found for {session.username}")
            return

        print()
        for list_name, ticker, date_added in rows:
            if ticker is None:
                print(f"{list_name} | (empty)")
            else:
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
            return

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
            return

        raw_ticker = prompt_value("Ticker (e.g., AAPL) (0/q/b to cancel): ")
        if raw_ticker is None:
            return

        ticker = raw_ticker.upper()
        if not ticker:
            print("Ticker is required.")
            return

        stock = session.conn.execute(
            "SELECT 1 FROM stocks WHERE ticker = ?;",
            (ticker,),
        ).fetchone()
        if stock is None:
            print(f"Unknown ticker: {ticker}.")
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

        cost = quantity * price
        cash = float(
            session.conn.execute(
                "SELECT cash_balance FROM users WHERE user_id = ?;",
                (session.user_id,),
            ).fetchone()["cash_balance"]
        )
        if cost > cash:
            print(
                f"Insufficient cash: order costs ${cost:.2f} but you have ${cash:.2f}."
            )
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
        print(f"Remaining cash: ${cash - cost:.2f}")
        print()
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
            return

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
            print("Portfolio does not belong to your account.")
            return

        raw_ticker = prompt_value("Ticker (e.g., AAPL, 0/q/b to cancel): ")
        if raw_ticker is None:
            return

        ticker = raw_ticker.upper()
        if not ticker:
            print("Ticker is required.")
            return

        holding = session.conn.execute(
            """
            SELECT shares_owned
            FROM holdings
            WHERE portfolio_id = ? AND ticker = ?;
            """,
            (portfolio_id, ticker),
        ).fetchone()

        if holding is None or float(holding["shares_owned"]) <= 0:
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
            return

        with session.conn:
            cursor = session.conn.execute(
                """
                INSERT INTO orders (order_type, quantity, price, status, user_id, ticker, portfolio_id)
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
        print()
    except Error as e:
        print(f"Database error: {e}")


ALLOWED_STATUSES = {"PENDING", "EXECUTED", "CANCELLED"}


def update_order_status(session: SessionContext) -> None:
    if not require_verified(session):
        return

    try:
        orders = session.conn.execute(
            """
            SELECT order_id, order_type, ticker, quantity, price, status, portfolio_id, created_at
            FROM orders
            WHERE user_id = ?
            ORDER BY order_id DESC;
            """,
            (session.user_id,),
        ).fetchall()

        if not orders:
            print("No orders found for your account.")
            return

        print("\nYour orders:")
        for o in orders:
            print(
                f"#{o['order_id']} | {o['order_type']} {o['quantity']} {o['ticker']} "
                f"@ ${float(o['price']):.2f} | {o['status']} | {o['created_at']}"
            )

        raw_id = prompt_value("Order ID to update (0/q/b to cancel): ")
        if raw_id is None:
            return

        if not raw_id.isdigit():
            print("Invalid order ID.")
            return

        order_id = int(raw_id)

        order = session.conn.execute(
            """
            SELECT order_id, order_type, ticker, quantity, price, status, portfolio_id
            FROM orders
            WHERE order_id = ? AND user_id = ?;
            """,
            (order_id, session.user_id),
        ).fetchone()

        if order is None:
            print(f"Order #{order_id} was not found for your account.")
            return

        current_status = order["status"]
        if current_status != "PENDING":
            print(
                f"Order #{order_id} is already {current_status} and cannot be updated."
            )
            return

        raw_status = prompt_value(
            f"Order #{order_id} is PENDING. Set to EXECUTED or CANCELLED (0/q/b to cancel): "
        )

        if raw_status is None:
            return

        new_status = raw_status.upper()

        if new_status not in {"EXECUTED", "CANCELLED"}:
            print("Invalid status. Enter EXECUTED or CANCELLED.")
            return

        if order["order_type"] == "SELL" and new_status == "EXECUTED":
            holding = session.conn.execute(
                """
                SELECT shares_owned
                FROM holdings
                WHERE portfolio_id = ? AND ticker = ?;
                """,
                (order["portfolio_id"], order["ticker"]),
            ).fetchone()

            available = int(holding["shares_owned"]) if holding else 0
            needed = int(order["quantity"])

            if available < needed:
                print(
                    f"Cannot execute SELL order #{order_id}: only {available} shares of "
                    f"{order['ticker']} available in portfolio #{order['portfolio_id']} (need {needed})."
                )
                return

        if order["order_type"] == "BUY" and new_status == "EXECUTED":
            cost = float(order["quantity"]) * float(order["price"])
            cash = float(
                session.conn.execute(
                    "SELECT cash_balance FROM users WHERE user_id = ?;",
                    (session.user_id,),
                ).fetchone()["cash_balance"]
            )
            if cost > cash:
                print(
                    f"Cannot execute BUY order #{order_id}: costs ${cost:.2f} but you have ${cash:.2f}."
                )
                return

        with session.conn:
            cursor = session.conn.execute(
                """
                UPDATE orders
                SET status = ?
                WHERE order_id = ? AND user_id = ? AND status = 'PENDING';
                """,
                (new_status, order_id, session.user_id),
            )

            if cursor.rowcount == 0:
                print(f"Order #{order_id} was not updated.")
            else:
                print(f"Order #{order_id} updated from PENDING to {new_status}.")

    except Error as e:
        print(e)


def remove_watchlist_ticker(session: SessionContext) -> None:
    if not require_verified(session):
        return

    try:
        watchlists = session.conn.execute(
            """
            SELECT watchlists.watchlist_id, watchlists.list_name,
                   COUNT(watchlist_items.ticker) AS num_tickers
            FROM watchlists
            LEFT JOIN watchlist_items ON watchlist_items.watchlist_id = watchlists.watchlist_id
            WHERE watchlists.user_id = ?
            GROUP BY watchlists.watchlist_id, watchlists.list_name
            ORDER BY watchlists.watchlist_id;
            """,
            (session.user_id,),
        ).fetchall()

        if not watchlists:
            print("You don't have any watchlists yet. Use option 7 to create one.")
            return

        print("\nYour watchlists:")
        for w in watchlists:
            print(
                f"[{w['watchlist_id']}] {w['list_name']} ({w['num_tickers']} tickers)"
            )

        raw_id = prompt_value("Watchlist ID (0/q/b to cancel): ")
        if raw_id is None:
            return

        if not raw_id.isdigit():
            print("Invalid watchlist ID.")
            return

        watchlist_id = int(raw_id)
        valid_ids = {int(w["watchlist_id"]) for w in watchlists}
        if watchlist_id not in valid_ids:
            print("Watchlist does not belong to your account.")
            return

        items = session.conn.execute(
            """
            SELECT watchlist_items.ticker, stocks.company_name, watchlist_items.date_added
            FROM watchlist_items
            JOIN stocks ON stocks.ticker = watchlist_items.ticker
            WHERE watchlist_items.watchlist_id = ?
            ORDER BY watchlist_items.ticker;
            """,
            (watchlist_id,),
        ).fetchall()

        if not items:
            print("That watchlist is empty.")
            return

        print("\nTickers in this watchlist:")
        for item in items:
            print(
                f"{item['ticker']} | {item['company_name']} | Added: {item['date_added']}"
            )

        raw_ticker = prompt_value("Ticker to remove (0/q/b to cancel): ")
        if raw_ticker is None:
            return

        ticker = raw_ticker.upper()
        if not ticker:
            print("Ticker is required.")
            return

        with session.conn:
            cursor = session.conn.execute(
                """
                DELETE FROM watchlist_items
                WHERE watchlist_id = ?
                  AND ticker = ?
                  AND watchlist_id IN (
                      SELECT watchlist_id FROM watchlists WHERE user_id = ?
                  );
                """,
                (watchlist_id, ticker, session.user_id),
            )

        if cursor.rowcount == 0:
            print(f"{ticker} is not in that watchlist.")
        else:
            print(f"Removed {ticker} from watchlist #{watchlist_id}.")
        print()

    except Error as e:
        print(f"Database error: {e}")


def create_watchlist(session: SessionContext) -> None:
    if not require_verified(session):
        return

    try:
        list_name = prompt_value("New watchlist name (0/q/b to cancel): ")
        if list_name is None:
            return

        if not list_name or len(list_name) > 100:
            print("Watchlist name must be 1-100 characters.")
            return

        duplicate = session.conn.execute(
            """
            SELECT 1
            FROM watchlists
            WHERE user_id = ? AND LOWER(list_name) = LOWER(?);
            """,
            (session.user_id, list_name),
        ).fetchone()

        if duplicate is not None:
            print(f"You already have a watchlist named '{list_name}'.")
            return

        raw_tickers = input(
            "Tickers to add, comma separated (e.g., AAPL, MSFT), or press Enter to skip: "
        ).strip()

        tickers = []
        for t in raw_tickers.split(","):
            t = t.strip().upper()
            if t and t not in tickers:
                tickers.append(t)

        unknown = []
        for t in tickers:
            found = session.conn.execute(
                "SELECT 1 FROM stocks WHERE ticker = ?;",
                (t,),
            ).fetchone()
            if found is None:
                unknown.append(t)

        if unknown:
            print(
                f"Unknown ticker(s): {', '.join(unknown)}. Watchlist was not created."
            )
            return

        with session.conn:
            cursor = session.conn.execute(
                """
                INSERT INTO watchlists (list_name, user_id)
                VALUES (?, ?);
                """,
                (list_name, session.user_id),
            )
            watchlist_id = cursor.lastrowid

            for t in tickers:
                session.conn.execute(
                    """
                    INSERT INTO watchlist_items (watchlist_id, ticker, date_added)
                    VALUES (?, ?, DATE('now'));
                    """,
                    (watchlist_id, t),
                )

        print(
            f"Created watchlist #{watchlist_id} '{list_name}' with {len(tickers)} ticker(s)."
        )
        print()

    except Error as e:
        print(f"Database error: {e}")


def create_portfolio(session: SessionContext) -> None:
    if not require_verified(session):
        return

    try:
        portfolios = session.conn.execute(
            """
            SELECT portfolios.portfolio_id, portfolios.portfolio_name,
                   COUNT(holdings.ticker) AS num_holdings
            FROM portfolios
            LEFT JOIN holdings ON holdings.portfolio_id = portfolios.portfolio_id
            WHERE portfolios.user_id = ?
            GROUP BY portfolios.portfolio_id, portfolios.portfolio_name
            ORDER BY portfolios.portfolio_id;
            """,
            (session.user_id,),
        ).fetchall()

        if portfolios:
            print("\nYour current portfolios:")
            for p in portfolios:
                print(
                    f"[{p['portfolio_id']}] {p['portfolio_name']} ({p['num_holdings']} holdings)"
                )

        portfolio_name = prompt_value("New portfolio name (0/q/b to cancel): ")
        if portfolio_name is None:
            return

        if not portfolio_name or len(portfolio_name) > 100:
            print("Portfolio name must be 1-100 characters.")
            return

        duplicate = session.conn.execute(
            """
            SELECT 1
            FROM portfolios
            WHERE user_id = ? AND LOWER(portfolio_name) = LOWER(?);
            """,
            (session.user_id, portfolio_name),
        ).fetchone()

        if duplicate is not None:
            print(f"You already have a portfolio named '{portfolio_name}'.")
            return

        with session.conn:
            cursor = session.conn.execute(
                """
                INSERT INTO portfolios (portfolio_name, user_id)
                VALUES (?, ?);
                """,
                (portfolio_name, session.user_id),
            )

        print(f"Created portfolio #{cursor.lastrowid} '{portfolio_name}'.")
        print()

    except Error as e:
        print(f"Database error: {e}")


def create_pending_order(session: SessionContext) -> None:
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
            return

        print("\nSelect a portfolio for this PENDING order:")
        for p in portfolios:
            print(f"  [{p['portfolio_id']}] {p['portfolio_name']}")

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
            return

        raw_type = prompt_value("Order type (BUY or SELL, 0/q/b to cancel): ")
        if raw_type is None:
            return
        order_type = raw_type.upper()
        if order_type not in {"BUY", "SELL"}:
            print("Order type must be BUY or SELL.")
            return

        raw_ticker = prompt_value("Ticker (e.g., AAPL, 0/q/b to cancel): ")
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

        raw_price = prompt_value("Target/limit price (0/q/b to cancel): ")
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
                INSERT INTO orders (
                    order_type,
                    quantity,
                    price,
                    status,
                    user_id,
                    ticker,
                    portfolio_id
                )
                VALUES (?, ?, ?, 'PENDING', ?, ?, ?);
                """,
                (order_type, quantity, price, session.user_id, ticker, portfolio_id),
            )
            order_id = cursor.lastrowid

        print(
            f"Queued PENDING {order_type} order #{order_id}: "
            f"{quantity} {ticker} @ ${price:.2f} in portfolio #{portfolio_id}."
        )
    except Error as e:
        print(f"Database error: {e}")


def print_menu(session: SessionContext) -> None:
    print(f"""=== StoqX Portfolio Manager ({session.username} | ID: {session.user_id}) ===
    1. View user holdings & invested capital
    2. View user watchlist
    3. Execute a BUY order
    4. Execute a SELL order
    5. Update an order status
    6. Remove a ticker from a watchlist
    7. Create a watchlist
    8. Create a portfolio
    9. Create a pending order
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
        elif choice == "5":
            update_order_status(session)
        elif choice == "6":
            remove_watchlist_ticker(session)
        elif choice == "7":
            create_watchlist(session)
        elif choice == "8":
            create_portfolio(session)
        elif choice == "9":
            create_pending_order(session)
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
