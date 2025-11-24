-- Миграция: добавление forecast_type в weather_phrases
-- Цель: хранить все типы прогнозов (today/tomorrow/week) в БД

-- 1. Добавить колонку forecast_type
ALTER TABLE weather_phrases ADD COLUMN forecast_type VARCHAR(10);

-- 2. Заполнить существующие записи значением 'today'
UPDATE weather_phrases SET forecast_type = 'today' WHERE forecast_type IS NULL;

-- 3. Сделать колонку обязательной
ALTER TABLE weather_phrases ALTER COLUMN forecast_type SET NOT NULL;

-- 4. Удалить старый PRIMARY KEY
ALTER TABLE weather_phrases DROP CONSTRAINT weather_phrases_pkey;

-- 5. Создать новый PRIMARY KEY с учётом forecast_type
ALTER TABLE weather_phrases ADD PRIMARY KEY (location_id, forecast_type, generated_at);

-- 6. Создать индекс для быстрого поиска последней фразы по типу
CREATE INDEX idx_weather_phrases_location_type_time
ON weather_phrases(location_id, forecast_type, generated_at DESC);

-- 7. Добавить constraint для проверки forecast_type
ALTER TABLE weather_phrases ADD CONSTRAINT check_forecast_type
CHECK (forecast_type IN ('today', 'tomorrow', 'week'));
