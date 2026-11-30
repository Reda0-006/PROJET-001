-- ====================================================================
-- Initialisation de la base de données et configuration de sécurité
-- Création du compte de service en LECTURE SEULE pour l'Agent DBA
-- ====================================================================

-- 0. Activation de l'observabilité native PostgreSQL (pg_stat_statements)
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;

-- 1. Création des tables métiers
CREATE TABLE IF NOT EXISTS customers (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    country VARCHAR(100) NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS orders (
    id SERIAL PRIMARY KEY,
    customer_id INTEGER REFERENCES customers(id),
    amount NUMERIC(10, 2) NOT NULL,
    status VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS order_items (
    id SERIAL PRIMARY KEY,
    order_id INTEGER REFERENCES orders(id),
    product_name VARCHAR(255) NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(10, 2) NOT NULL
);

-- 2. Insertion d'un jeu de données initial
INSERT INTO customers (email, full_name, country, is_active)
SELECT 
    'user_' || i || '@ecommerce.com',
    'Client ' || i,
    CASE WHEN i % 2 = 0 THEN 'France' ELSE 'Allemagne' END,
    TRUE
FROM generate_series(1, 1000) AS i;

INSERT INTO orders (customer_id, amount, status, created_at)
SELECT 
    (i % 1000) + 1,
    ROUND((random() * 500 + 10)::numeric, 2),
    CASE WHEN i % 5 = 0 THEN 'PENDING' ELSE 'PAID' END,
    CURRENT_TIMESTAMP - (i || ' hours')::interval
FROM generate_series(1, 5000) AS i;

-- 3. Configuration du compte de service READ-ONLY strict pour l'Agent DBA
DO
$do$
BEGIN
   IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'dba_readonly') THEN
      CREATE ROLE dba_readonly WITH LOGIN PASSWORD 'ReadOnlyPass123';
   END IF;
END
$do$;

-- Octroi des privilèges de consultation uniquement (Principe du moindre privilège)
GRANT CONNECT ON DATABASE ecommerce_db TO dba_readonly;
GRANT USAGE ON SCHEMA public TO dba_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO dba_readonly;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO dba_readonly;

-- Interdiction explicite de toute opération DDL ou d'écriture
REVOKE CREATE ON SCHEMA public FROM dba_readonly;

