# StoqX - Stock Portfolio Manager

## System Overview

Core Entities & Workflows

Users / Accounts: Manage investor profiles, cash balances, and account-level
portfolio views.

Stocks / Assets: Query ticker metadata, sector classifications, and historical
or current pricing.

Holdings / Positions: View share quantities, average cost basis, and unrealized
profit/loss.

Orders / Transactions: Execute and track BUY and SELL orders with transactional
state updates (INSERT, UPDATE, DELETE).

Watchlists: Add, remove, and monitor target tickers alongside summary metrics.

## Project Structure

```text
|- README.md                      # System documentation and function reference
|- app.py                         # Main interactive application / entry point (update filename if needed)
|- db.py                          # Database connection & parameterized query helpers (update if applicable)
|- stoqx.db                       # Populated SQLite3 database file
|- Checkpoint3-script.sql         # Schema, views, indexes, and SQL updates (if modified
|- after Checkpoint 2)
|- Checkpoint3-slides.pptx        # Final presentation slides
|- Checkpoint3-contributions.pdf  # Team member contribution breakdown
```

## Setup

### Prerequisites

- Python
- SQLite3

## Function reference

### Data Structure

A `@dataclass` that stores the active user's session state after authentication.

**Attributes**

- `conn` (`sqlite3.Connection`): Active connection to the sqlite database.
- `user_id` (`int`): User's unique ID.
- `username` ( `str`): User's username
- `is_verified` (`bool`): A boolean that indicates whether the session verified.

### Database & Session Management

- `get_connection(db_path: str) -> sqlite3.connection`
  - Opens a connection to the SQLite3 database with foreign key enforcement enabled
    (`PRAGMA foreign_key = ON;`).
  - `close_connection(conn: sqlite3.Connection, _dbFile: str) -> None`
    - Safely closes the active SQLite database connection and prints a confirmation message.
  - `require_verified(session: SessionContext) -> bool`
    - A guard helper that checks `session.is_verified` and returns `True` if verified and `False` otherwise.

### Input helpers

- `prompt_non_empty(label: str, min_len: int = 1, max_len: int = 64) -> str | None`
  - Repeatedly prompts the user for text input. Returns `None` if the user types `q` or `cancel` (case_insensitive).
- `prompt_value(label: str) -> str | None`
  - Prompts the user for a single input value. If the input is `CANCEL_KEYS`
    (`"0"`, `"q"`, `"b"`), it prints `Cancelled.` and returns `None`.

### Portfolio & Watchlist Viewing

- `view_user_holdings(session: SessionContext) -> None`
  - Queries the `view_user_holdings` database view for the active user.
    It displays each holding's portfolio name, ticker, company name, share count,
    average purchase price, and position cost.
- `view_user_watchlist(session: SessionContext) -> None`
  - Retrieves all watchlists belonging to the active user view a `LEFT JOIN`
    with watchlist_items and prints each watchlist name that includes its tracked
    ticker and the data each was added.

### Portfolio & Watchlist Management

- `create_portfolio(session: SessionContext) -> None`
  - Displays the user's existing portfolios, prompts for a
    new unique portfolio name, and inserts the new portfolio
    into the `portfolios` table.

- `create_watchlist(session: SessionContext) -> None`
  - Prompts for a unique watchlist name and an optional
    comma separated list of stock tickers. It validates that all
    provided tickers exist in the `stocks` table before inserting
    the new watchlist into `watchlist` and its items into
    `watchlist_items`.

- `remove_watchlist_ticker(session: SessionContext) -> None`
  - List the user's watchlists, prompt them to select one, displays
    the tickers inside the watchlist, and deletes the user specified
    ticker form `watchlist_items`.

### Order Execution

- `execute_buy_order(session: SessionContext) -> None`
  - Creates an immediate stock purchase. Prompts the user for
    a target portfolio, checks if its a valid stock ticker, checks
    if it is a positive integer quantity, and non-negative execution price.
    It also verifies the user's `cash_balance` covers the total cost
    (`quantity * price`), inserts the order as `PENDING`, and immediately
    updates its status to `EXECUTED` to trigger the `trigger_orders_insert_transaction`.
- `execute_sell_order(session: SessionContext) -> None`
  - Create an immediate stock sale. Prompts the user for a target portfolio,
    ticker, quantity, and execution price. It then verifies that the user holds
    enough `shares_owned` in the selected portfolio, then inserts the `SELL` order
    as `PENDING`, and immediately updates it to `EXECUTED` to trigger the
    `CREATE TRIGGER IF NOT EXISTS trigger_orders_sell_update_holdings.
- `create_pending_order(session: SessionContext) -> None`
  - It queues a limit order without executing it immediately. Prompts for
    portfolio ID, order type (`BUY` or `SELL`), ticker, quantity, and target price.
    Then inserts the record into the `orders` table with a status of `PENDING`.
- `update_order_status(session: SessionContext) -> None`
  - Displays all orders for the user and allows them to transition on existing
    `PENDING` order to either `EXECUTED` or `CANCELLED`. Before executing a pending
    order, it checks if there is sufficient share holdings (for `SELL` orders)
    or sufficient cash balance (for `BUY` orders).
