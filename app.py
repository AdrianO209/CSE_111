import sqlite3
from sqlite3 import Error
from typing import final


def open_connection(_dbFile):
    conn = None

    try:
        conn = sqlite3.connect(_dbFile)
        print(f"Successfully Connected to {_dbFile}")
    except Error as e:
        print(e)

    return conn


def close_connection(_conn, _dbFile):
    try:
        _conn.close()
        print(f"Successfully Closed Connection to {_dbFile}")
    except Error as e:
        print(e)


def get_existing_user_id(_conn, user_id: int) -> int | None:
    rows = _conn.execute(
        """
        select user_id
        from users
        where user_id = ?;
        """,
        (user_id,),
    ).fetchall()

    if not rows:
        print(f"User {user_id} no found!")
        print()
        return None

    return user_id


def view_user_holdings(conn):
    raw_id = input("Enter user ID: ").strip()

    if not raw_id.isdigit():
        print("Invalid user ID.")
        return

    user_id = int(raw_id)

    if get_existing_user_id(conn, user_id) is None:
        return

    rows = conn.execute(
        """
        SELECT portfolio_name, ticker, company_name, shares_owned, average_purchase_price, ROUND(shares_owned * average_purchase_price) AS position_cost
        FROM view_user_holdings
        WHERE user_id = ?
        ORDER BY portfolio_name, ticker;
        """,
        (user_id,),
    ).fetchall()

    if not rows:
        print(f"No holdings found for user {user_id}.")
        return

    print()
    total = 0.0

    for portfolio_name, ticker, company_name, shares, avg_price, cost in rows:
        total += float(cost)
        print(
            f"{portfolio_name} | {ticker} | {company_name} | {shares} @ ${avg_price:.2f} = ${cost:.2f}"
        )
    print(f"Total Invested Capital: ${total:.2f}")
    print()


def print_menu():
    print("""=== StoqX Portfolio Manager ===
    1. View user holdings & invested capital
    2. Execute a BUY order
    3. Update an order status
    4. Remove a ticker from a watchlist
    5. Create a watchlist
    0. exit
    Press ? to print this menu again
    """)


def run_menu(conn):
    print_menu()
    while True:
        choice = input("Select an option: ").strip()

        if choice == "1":
            view_user_holdings(conn)
        elif choice == "0":
            print("Exiting StoqX.")
            break
        elif choice == "?":
            print()
            print_menu()


def main():
    db = "dbase.sqlite3"

    conn = open_connection(db)

    if conn is None:
        return

    try:
        run_menu(conn)
    finally:
        close_connection(conn, db)


if __name__ == "__main__":
    main()
