INSERT INTO bean_stock (bean_name, stock_g)
VALUES (:bean_name, :stock_g)
ON CONFLICT (bean_name) DO UPDATE
SET stock_g = EXCLUDED.stock_g, updated_at = now()
