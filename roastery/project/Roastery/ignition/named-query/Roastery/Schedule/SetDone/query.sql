UPDATE roast_schedule SET done = (:done <> 0)
WHERE id = :id
