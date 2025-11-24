-- Добавление timezone в таблицу locations
ALTER TABLE locations ADD COLUMN timezone VARCHAR(64);

-- Индекс для быстрого поиска по timezone
CREATE INDEX idx_locations_timezone ON locations(timezone);
