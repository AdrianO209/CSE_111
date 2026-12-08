CREATE VIEW view_user_holdings AS
SELECT 
  users.user_id,
  users.name AS user_name,
  portfolios.portfolio_id,
  portfolios.portfolio_name,
  holdings.ticker,
  stocks.company_name,
  holdings.shares_owned,
  holdings.average_purchase_price
FROM users
JOIN portfolios ON users.user_id = portfolios.user_id
JOIN holdings ON portfolios.portfolio_id = holdings.portfolio_id
JOIN stocks ON holdings.ticker = stocks.ticker;


SELECT watchlists.list_name, watchlist_items.ticker, watchlist_items.date_added
            FROM watchlists
            JOIN watchlist_items ON watchlist_items.watchlist_id = watchlists.watchlist_id
            WHERE watchlists.user_id = ?;





CREATE TRIGGER IF NOT EXISTS trigger_orders_after_execute
AFTER UPDATE OF STATUS ON ORDERS
WHEN NEW.status = 'EXECUTED'
  AND OLD.status != 'EXECUTED'
  AND NEW.order_type = 'BUY'
  AND NEW.portfolio_id IS NOT NULL
BEGIN
  INSERT INTO holdings (portfolio_id, ticker, shares_owned, average_purchase_price)
  VALUES (NEW.portfolio_id, NEW.ticker, NEW.quantity, NEW.price)
  ON CONFLICT (portfolio_id, ticker) DO UPDATE SET
  average_purchase_price = ROUND((holdings.shares_owned * holdings.average_purchase_price) + (NEW.quantity * NEW.price) / (holdings.shares_owned + NEW.quantity), 2),
  shares_owned = holdings.shares_owned + NEW.quantity;
END;






CREATE TRIGGER IF NOT EXISTS trigger_orders_sell_update_holdings
AFTER UPDATE OF status ON orders
WHEN NEW.status = 'EXECUTED'
  AND OLD.status != 'EXECUTED'
  AND NEW.order_type = 'SELL'
  AND NEW.portfolio_id IS NOT NULL
BEGIN
  UPDATE holdings
  SET shares_owned = shares_owned - NEW.quantity
  WHERE portfolio_id = NEW.portfolio_id
   AND ticker = NEW.ticker;

  DELETE FROM holdings
  WHERE portfolio_id = NEW.portfolio_id
    AND ticker = NEW.ticker
    AND shares_owned <= 0;
END;




CREATE TRIGGER IF NOT EXISTS trigger_orders_insert_transaction
AFTER UPDATE OF status ON orders
WHEN NEW.status = 'EXECUTED'
  AND OLD.status != 'EXECUTED'
BEGIN
  INSERT INTO transaction (quantity, price, cost_basis, order_id, ticker)
  VALUES(NEW.quantity, NEW.price, NEW.quantity * NEW.price, NEW.order_id, NEW.ticker);
END;
