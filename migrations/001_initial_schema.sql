-- Таблица локаций (городов)
CREATE TABLE locations (
    id SERIAL PRIMARY KEY,
    name VARCHAR(200) UNIQUE NOT NULL,
    lat DECIMAL(10,7) NOT NULL,
    lon DECIMAL(10,7) NOT NULL,
    user_count INT DEFAULT 1,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_locations_name ON locations(name);

-- Таблица пользователей
CREATE TABLE users (
    telegram_id BIGINT PRIMARY KEY,
    location_id INT REFERENCES locations(id) ON DELETE SET NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    last_seen TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_users_location_id ON users(location_id);
CREATE INDEX idx_users_last_seen ON users(last_seen);

-- Таблица с кешем фраз о погоде
CREATE TABLE weather_phrases (
    location_id INT REFERENCES locations(id) ON DELETE CASCADE,
    phrase TEXT NOT NULL,
    generated_at TIMESTAMP DEFAULT NOW(),
    expires_at TIMESTAMP NOT NULL,
    weather_data JSONB,
    PRIMARY KEY (location_id, generated_at)
);

CREATE INDEX idx_weather_phrases_expires_at ON weather_phrases(expires_at);
CREATE INDEX idx_weather_phrases_location_id ON weather_phrases(location_id);

-- Функция для обновления last_seen
CREATE OR REPLACE FUNCTION update_last_seen()
RETURNS TRIGGER AS $$
BEGIN
    NEW.last_seen = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Триггер для автоматического обновления last_seen
CREATE TRIGGER trigger_update_last_seen
BEFORE UPDATE ON users
FOR EACH ROW
EXECUTE FUNCTION update_last_seen();
