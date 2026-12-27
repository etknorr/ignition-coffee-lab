UPDATE batch_events
SET action = :action, t_offset_sec = :t_offset_sec, bean_temp_f = :bean_temp_f, rate_of_rise_f = :rate_of_rise_f, fan_level = :fan_level, heat_level = :heat_level
WHERE batch_number = :batch_number AND press_counter = :press_counter
