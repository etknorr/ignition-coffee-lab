SELECT id, batch_number, roast_start, roast_end,
       CASE WHEN data->>'seedNote' IS NOT NULL
            THEN bean_name || ' (short record)'
            ELSE bean_name END AS bean_name,
       drop_temp_f,
       data->>'roastDegree' AS roast_degree,
       CASE WHEN (data->>'seededFromRoastLog' = 'true' OR data->'events'->'fcStart'->>'t' ~ '^([0-9]+([.][0-9]*)?|[.][0-9]+)$') AND data->'phases'->>'dtrPct' ~ '^[+-]?([0-9]+([.][0-9]*)?|[.][0-9]+)([eE][+-]?[0-9]{1,5})?$' AND length(data->'phases'->>'dtrPct') <= 330 AND abs((data->'phases'->>'dtrPct')::numeric) <= '1.7976931348623157e308'::numeric THEN ((data->'phases'->>'dtrPct')::numeric)::double precision END AS dtr_pct,
       CASE WHEN data->'metadata'->>'ChargeWeightG' ~ '^[+-]?([0-9]+([.][0-9]*)?|[.][0-9]+)([eE][+-]?[0-9]{1,5})?$' AND length(data->'metadata'->>'ChargeWeightG') <= 330 AND abs((data->'metadata'->>'ChargeWeightG')::numeric) <= '1.7976931348623157e308'::numeric THEN ((data->'metadata'->>'ChargeWeightG')::numeric)::double precision END AS charge_g,
       CASE WHEN data->'metadata'->>'WeightOutG' ~ '^[+-]?([0-9]+([.][0-9]*)?|[.][0-9]+)([eE][+-]?[0-9]{1,5})?$' AND length(data->'metadata'->>'WeightOutG') <= 330 AND abs((data->'metadata'->>'WeightOutG')::numeric) <= '1.7976931348623157e308'::numeric THEN ((data->'metadata'->>'WeightOutG')::numeric)::double precision END AS weight_out_g,
       data->'metadata'->>'Origin' AS origin,
       CASE WHEN data->>'totalSec' ~ '^[+-]?([0-9]+([.][0-9]*)?|[.][0-9]+)([eE][+-]?[0-9]{1,5})?$' AND length(data->>'totalSec') <= 330 AND abs((data->>'totalSec')::numeric) <= '1.7976931348623157e308'::numeric THEN ((data->>'totalSec')::numeric)::double precision END AS total_sec
FROM batches
ORDER BY roast_start DESC NULLS LAST, batch_number DESC
