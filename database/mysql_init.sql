-- AutoInsight database bootstrap for MySQL 8.0.
-- After creating this database, SQLAlchemy creates/validates the operational and analytics tables.
CREATE DATABASE IF NOT EXISTS autoinsight_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;
USE autoinsight_db;

-- The application schema is defined once in app/models.py.
-- Run the application after creating the database:
--   DATABASE_URL=mysql+pymysql://USER:PASSWORD@localhost:3306/autoinsight_db?charset=utf8mb4
--   python -c "from app.core.database import initialize_database; initialize_database()"
-- This avoids maintaining a second drifting copy of the ORM schema.
