-- Minimal reference data for the E2E suite: securities that Add Holding can search for.
-- Apply after `alembic upgrade head`. Safe to re-run.
INSERT INTO securities (id, symbol, name, security_type, exchange, sector, isin)
VALUES
  (gen_random_uuid(), 'INFY', 'Infosys Ltd', 'equity', 'nse', 'Information Technology', 'INE009A01021'),
  (gen_random_uuid(), 'TCS', 'Tata Consultancy Services Ltd', 'equity', 'nse', 'Information Technology', 'INE467B01029'),
  (gen_random_uuid(), 'RELIANCE', 'Reliance Industries Ltd', 'equity', 'nse', 'Energy', 'INE002A01018')
ON CONFLICT (symbol, exchange) DO NOTHING;
