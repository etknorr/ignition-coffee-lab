SELECT id, batch_number, action, t_offset_sec, bean_temp_f, rate_of_rise_f, fan_level, heat_level, press_counter, pressed_at
FROM batch_events
WHERE batch_number = :batch_number AND press_counter = :press_counter
