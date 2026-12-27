WITH incoming AS (
  SELECT
       CASE WHEN (e->>'t') ~ '^[+-]?([0-9]+([.][0-9]*)?|[.][0-9]+)([eE][+-]?[0-9]{1,5})?$' AND length(e->>'t') <= 330 AND abs((e->>'t')::numeric) <= 2147483647 THEN trunc((e->>'t')::numeric)::integer END AS t_offset_sec,
       CASE WHEN e->>'ts' ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}([.][0-9]+)?([+-][0-9]{2}:?[0-9]{2}|Z)?$' THEN (e->>'ts')::timestamptz END AS sample_ts,
       CASE WHEN (e->>'bt') ~ '^[+-]?([0-9]+([.][0-9]*)?|[.][0-9]+)([eE][+-]?[0-9]{1,5})?$' AND length(e->>'bt') <= 330 AND abs((e->>'bt')::numeric) <= '1.7976931348623157e308'::numeric THEN ((e->>'bt')::numeric)::double precision END AS bean_temp_f,
       CASE WHEN (e->>'ror') ~ '^[+-]?([0-9]+([.][0-9]*)?|[.][0-9]+)([eE][+-]?[0-9]{1,5})?$' AND length(e->>'ror') <= 330 AND abs((e->>'ror')::numeric) <= '1.7976931348623157e308'::numeric THEN ((e->>'ror')::numeric)::double precision END AS rate_of_rise_f,
       CASE WHEN (e->>'fan') ~ '^[+-]?([0-9]+([.][0-9]*)?|[.][0-9]+)([eE][+-]?[0-9]{1,5})?$' AND length(e->>'fan') <= 330 AND abs((e->>'fan')::numeric) <= 2147483647 THEN trunc((e->>'fan')::numeric)::integer END AS fan_level,
       CASE WHEN (e->>'heat') ~ '^[+-]?([0-9]+([.][0-9]*)?|[.][0-9]+)([eE][+-]?[0-9]{1,5})?$' AND length(e->>'heat') <= 330 AND abs((e->>'heat')::numeric) <= 2147483647 THEN trunc((e->>'heat')::numeric)::integer END AS heat_level
  FROM jsonb_array_elements(CAST(:points AS jsonb)) AS e
  WHERE (e->>'t') ~ '^[+-]?([0-9]+([.][0-9]*)?|[.][0-9]+)([eE][+-]?[0-9]{1,5})?$' AND length(e->>'t') <= 330 AND abs((e->>'t')::numeric) <= 2147483647
    AND (e->>'bt') ~ '^[+-]?([0-9]+([.][0-9]*)?|[.][0-9]+)([eE][+-]?[0-9]{1,5})?$' AND length(e->>'bt') <= 330 AND abs((e->>'bt')::numeric) <= '1.7976931348623157e308'::numeric
), replaced AS (
  DELETE FROM batch_series s USING incoming i
  WHERE s.batch_number = :batch_number
    AND s.t_offset_sec = i.t_offset_sec
  RETURNING s.id
)
INSERT INTO batch_series (batch_number, t_offset_sec, sample_ts, bean_temp_f, rate_of_rise_f, fan_level, heat_level)
SELECT :batch_number, t_offset_sec, sample_ts, bean_temp_f, rate_of_rise_f, fan_level, heat_level
FROM incoming
