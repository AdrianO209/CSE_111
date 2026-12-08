DROP TABLE IF EXISTS watchlist_items;
DROP TABLE IF EXISTS holdings;
DROP TABLE IF EXISTS transactions;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS watchlists;
DROP TABLE IF EXISTS portfolios;
DROP TABLE IF EXISTS stocks;
DROP TABLE IF EXISTS users;

DROP VIEW IF EXISTS view_usersorders;
DROP VIEW IF EXISTS view_user_holdings;

CREATE TABLE users (
    user_id INTEGER PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    username TEXT NOT NULL UNIQUE,  --
    password TEXT NOT NULL,         --
    cash_balance DECIMAL(12, 2) NOT NULL DEFAULT 0.0 CHECK (cash_balance >= 0.0)
);

CREATE TABLE portfolios (
    portfolio_id INTEGER PRIMARY KEY,
    portfolio_name VARCHAR(100) NOT NULL,
    user_id INTEGER NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users (
        user_id
    ) ON UPDATE CASCADE ON DELETE CASCADE
);

CREATE TABLE stocks (
    ticker VARCHAR(10) PRIMARY KEY,
    company_name VARCHAR(150) NOT NULL,
    sector VARCHAR(50)
);

CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    order_type VARCHAR(4) NOT NULL CHECK (order_type IN ('BUY', 'SELL')),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    price DECIMAL(10, 2) NOT NULL CHECK (price >= 0),
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    user_id INTEGER NOT NULL,
    ticker VARCHAR(10) NOT NULL,
    portfolio_id INTEGER REFERENCES portfolios (
        portfolio_id
    ) ON UPDATE CASCADE ON DELETE RESTRICT,
    FOREIGN KEY (user_id) REFERENCES users (
        user_id
    ) ON UPDATE CASCADE ON DELETE RESTRICT,
    FOREIGN KEY (ticker) REFERENCES stocks (
        ticker
    ) ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE watchlists (
    watchlist_id INTEGER PRIMARY KEY,
    list_name VARCHAR(100) NOT NULL,
    user_id INTEGER NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users (
        user_id
    ) ON UPDATE CASCADE ON DELETE CASCADE
);

CREATE TABLE transactions (
    transaction_id INTEGER PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    price DECIMAL(10, 2) NOT NULL CHECK (price >= 0.0),
    executed_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    cost_basis DECIMAL(12, 2) NOT NULL CHECK (cost_basis >= 0.0),
    order_id INTEGER NOT NULL,
    ticker VARCHAR(10) NOT NULL,
    FOREIGN KEY (order_id) REFERENCES orders (
        order_id
    ) ON UPDATE CASCADE ON DELETE RESTRICT,
    FOREIGN KEY (ticker) REFERENCES stocks (
        ticker
    ) ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE holdings (
    portfolio_id INTEGER NOT NULL,
    ticker VARCHAR(10) NOT NULL,
    shares_owned DECIMAL(12, 4) NOT NULL DEFAULT 0 CHECK (shares_owned >= 0),
    average_purchase_price DECIMAL(10, 2) NOT NULL CHECK (
        average_purchase_price >= 0.0
    ),
    PRIMARY KEY (portfolio_id, ticker),
    FOREIGN KEY (portfolio_id) REFERENCES portfolios (
        portfolio_id
    ) ON UPDATE CASCADE ON DELETE CASCADE,
    FOREIGN KEY (ticker) REFERENCES stocks (
        ticker
    ) ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE watchlist_items (
    watchlist_id INTEGER NOT NULL,
    ticker VARCHAR(10) NOT NULL,
    date_added DATE,
    PRIMARY KEY (watchlist_id, ticker),
    FOREIGN KEY (watchlist_id) REFERENCES watchlists (
        watchlist_id
    ) ON UPDATE CASCADE ON DELETE CASCADE,
    FOREIGN KEY (ticker) REFERENCES stocks (
        ticker
    ) ON UPDATE CASCADE ON DELETE RESTRICT
);

-- INSERT DATA

INSERT INTO users (user_id, name, username, password, cash_balance) VALUES
    (1, 'Alice Johnson', 'alice_j', 'demo1234', 10000.00),
    (2, 'Bob Smith', 'bob_s', 'demo1234', 7500.50),
    (3, 'Carol White', 'carol_w', 'demo1234', 12500.00),
    (4, 'David Lee', 'david_l', 'demo1234', 5000.00),
    (5, 'Elena Ramirez', 'elena_r', 'demo1234', 18250.75),
    (6, 'Frank Chen', 'frank_c', 'demo1234', 9400.25);

INSERT INTO portfolios (portfolio_id, portfolio_name, user_id) VALUES
    (1, 'Alice Main Portfolio', 1),
    (2, 'Alice Tech Growth', 1),
    (3, 'Bob Retirement Fund', 2),
    (4, 'Carol Growth Portfolio', 3),
    (5, 'David Starter Portfolio', 4),
    (6, 'Elena Diversified Core', 5),
    (7, 'Frank Momentum', 6);

INSERT INTO stocks (ticker, company_name, sector) VALUES
    ('AAPL', 'Apple Inc.', 'Technology'),
    ('MSFT', 'Microsoft Corporation', 'Technology'),
    ('GOOGL', 'Alphabet Inc.', 'Communication Services'),
    ('AMZN', 'Amazon.com Inc.', 'Consumer Discretionary'),
    ('TSLA', 'Tesla Inc.', 'Consumer Discretionary'),
    ('JPM', 'JPMorgan Chase & Co.', 'Financials'),
    ('NVDA', 'NVIDIA Corporation', 'Technology'),
    ('JNJ', 'Johnson & Johnson', 'Healthcare'),
    ('XOM', 'Exxon Mobil Corporation', 'Energy'),
    ('WMT', 'Walmart Inc.', 'Consumer Staples'),
    ('META', 'Meta Platforms Inc.', 'Communication Services'),
    ('AMD', 'Advanced Micro Devices Inc.', 'Technology');

INSERT INTO
    orders
    (order_id, order_type, quantity, price, status, created_at, user_id, ticker, portfolio_id)
VALUES
    (1, 'BUY', 10, 225.50, 'EXECUTED', '2026-10-15 09:30:00', 1, 'AAPL', 1),
    (2, 'BUY', 5, 420.00, 'EXECUTED', '2026-10-16 10:15:00', 1, 'MSFT', 1),
    (3, 'SELL', 3, 780.25, 'EXECUTED', '2026-10-20 14:45:00', 2, 'GOOGL', 3),
    (4, 'BUY', 8, 195.75, 'PENDING', '2026-10-28 11:00:00', 3, 'NVDA', 4),
    (5, 'BUY', 15, 85.40, 'EXECUTED', '2026-10-18 13:20:00', 2, 'JPM', 3),
    (6, 'SELL', 4, 310.00, 'CANCELLED', '2026-10-25 16:00:00', 1, 'TSLA', 1),
    (7, 'BUY', 12, 182.00, 'EXECUTED', '2026-10-29 10:05:00', 3, 'AMZN', 4),
    (8, 'BUY', 20, 162.50, 'EXECUTED', '2026-11-02 14:10:00', 4, 'WMT', 5),
    (9, 'SELL', 5, 198.00, 'PENDING', '2026-11-05 15:30:00', 4, 'WMT', 5),
    (10, 'BUY', 6, 560.00, 'EXECUTED', '2026-11-08 09:45:00', 5, 'META', 6),
    (11, 'BUY', 25, 112.00, 'EXECUTED', '2026-11-10 11:20:00', 5, 'XOM', 6),
    (12, 'BUY', 14, 154.25, 'PENDING', '2026-11-12 13:50:00', 6, 'AMD', 7),
    (13, 'BUY', 10, 158.00, 'EXECUTED', '2026-11-14 10:00:00', 6, 'JNJ', 7),
    (14, 'BUY', 4, 182.00, 'PENDING', '2026-11-20 10:00:00', 1, 'AMZN', 1);

INSERT INTO watchlists (watchlist_id, list_name, user_id) VALUES
    (1, 'Tech Favorites', 1),
    (2, 'Dividend Picks', 2),
    (3, 'Growth Watch', 3),
    (4, 'Value & Income', 4),
    (5, 'Macro & Energy', 5),
    (6, 'Semis & Health', 6);

INSERT INTO watchlist_items (watchlist_id, ticker, date_added) VALUES
    (1, 'AAPL', '2026-10-01'),
    (1, 'MSFT', '2026-10-05'),
    (1, 'NVDA', '2026-10-12'),
    (1, 'AMD', '2026-10-18'),
    (2, 'JPM', '2026-10-03'),
    (2, 'JNJ', '2026-10-08'),
    (2, 'XOM', '2026-10-14'),
    (3, 'TSLA', '2026-10-15'),
    (3, 'AMZN', '2026-10-20'),
    (3, 'META', '2026-10-24'),
    (4, 'WMT', '2026-10-22'),
    (4, 'JNJ', '2026-10-27'),
    (5, 'XOM', '2026-11-01'),
    (5, 'JPM', '2026-11-04'),
    (6, 'NVDA', '2026-11-06'),
    (6, 'AMD', '2026-11-09'),
    (6, 'JNJ', '2026-11-11');

INSERT INTO
    holdings
    (portfolio_id, ticker, shares_owned, average_purchase_price) VALUES
    (1, 'AAPL', 10.0000, 225.50),
    (1, 'MSFT', 5.0000, 420.00),
    (2, 'NVDA', 8.0000, 190.00),
    (2, 'AMD', 6.0000, 148.50),
    (3, 'GOOGL', 7.0000, 775.00),
    (3, 'JPM', 15.0000, 85.40),
    (4, 'AMZN', 12.0000, 182.00),
    (5, 'WMT', 20.0000, 162.50),
    (6, 'META', 6.0000, 560.00),
    (6, 'XOM', 25.0000, 112.00),
    (7, 'JNJ', 10.0000, 158.00);

INSERT INTO
    transactions
    (transaction_id, quantity, price, executed_at, cost_basis, order_id, ticker)
VALUES
    (1, 10, 225.50, '2026-10-15 09:31:00', 2255.00, 1, 'AAPL'),
    (2, 5, 420.00, '2026-10-16 10:16:00', 2100.00, 2, 'MSFT'),
    (3, 3, 780.25, '2026-10-20 14:46:00', 2340.75, 3, 'GOOGL'),
    (4, 15, 85.40, '2026-10-18 13:21:00', 1281.00, 5, 'JPM'),
    (5, 12, 182.00, '2026-10-29 10:06:00', 2184.00, 7, 'AMZN'),
    (6, 20, 162.50, '2026-11-02 14:11:00', 3250.00, 8, 'WMT'),
    (7, 6, 560.00, '2026-11-08 09:46:00', 3360.00, 10, 'META'),
    (8, 25, 112.00, '2026-11-10 11:21:00', 2800.00, 11, 'XOM'),
    (9, 10, 158.00, '2026-11-14 10:01:00', 1580.00, 13, 'JNJ');
