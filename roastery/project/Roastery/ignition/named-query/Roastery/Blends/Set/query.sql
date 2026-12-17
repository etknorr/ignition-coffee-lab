INSERT INTO blend_recipes (recipe_name, total_g, name1,
    pct1, name2, pct2, name3, pct3)
VALUES (:recipe_name, :total_g, :name1, :pct1, :name2,
    :pct2, :name3, :pct3)
ON CONFLICT (recipe_name) DO UPDATE
SET total_g = EXCLUDED.total_g, name1 = EXCLUDED.name1,
    pct1 = EXCLUDED.pct1, name2 = EXCLUDED.name2,
    pct2 = EXCLUDED.pct2, name3 = EXCLUDED.name3,
    pct3 = EXCLUDED.pct3, updated_at = now()
