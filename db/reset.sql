-- Drops every object created by schema.sql (and by its earlier versions), deleting all data.
-- Used by: python scripts/init_db.py --reset

DROP FUNCTION IF EXISTS call_customer(VARCHAR, UUID, INT, INT, INT, INT, INT);
DROP FUNCTION IF EXISTS call_customer(VARCHAR, UUID, INT);
DROP FUNCTION IF EXISTS finish_service(VARCHAR, INT);
DROP FUNCTION IF EXISTS call_customer(UUID, INT);   -- before rooms existed
DROP FUNCTION IF EXISTS finish_service(INT);        -- before rooms existed

DROP TABLE IF EXISTS services, customers, rooms, priority_reasons, priority_levels CASCADE;
DROP TYPE IF EXISTS customer_status;
