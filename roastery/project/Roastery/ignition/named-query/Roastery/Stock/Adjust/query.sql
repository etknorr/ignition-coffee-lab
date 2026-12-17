INSERT INTO bean_stock (bean_name, stock_g)
VALUES (:bean_name, GREATEST(0, :delta_g))
ON CONFLICT (bean_name) DO UPDATE
SET stock_g = GREATEST(0, bean_stock.stock_g
    + :delta_g), updated_at = now()
