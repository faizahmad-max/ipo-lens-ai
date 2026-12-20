-- ==========================================================
-- IPO LENS AI — PostgreSQL / Supabase Row-Level Security & pgvector
-- Run on PostgreSQL / Supabase deployments after Alembic 0001 migration.
-- ==========================================================

CREATE EXTENSION IF NOT EXISTS vector;

-- Optional vector column for high-throughput pgvector similarity search on RHP chunks
ALTER TABLE document_citations
  ADD COLUMN IF NOT EXISTS embedding vector(384);

CREATE INDEX IF NOT EXISTS ix_doc_citations_embedding
  ON document_citations USING ivfflat (embedding vector_cosine_ops)
  WITH (lists = 100);

-- Enable Row-Level Security on user-scoped and sensitive tables
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE watchlists ENABLE ROW LEVEL SECURITY;
ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_subscriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE payments ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;

-- Users can only view/edit their own profile
CREATE POLICY users_self_select ON users
  FOR SELECT USING (auth.uid()::text = id);

CREATE POLICY users_self_update ON users
  FOR UPDATE USING (auth.uid()::text = id);

-- Watchlists: strict owner isolation
CREATE POLICY watchlists_owner_all ON watchlists
  FOR ALL USING (auth.uid()::text = user_id)
  WITH CHECK (auth.uid()::text = user_id);

-- Notifications: strict owner isolation
CREATE POLICY notifications_owner_all ON notifications
  FOR ALL USING (auth.uid()::text = user_id)
  WITH CHECK (auth.uid()::text = user_id);

-- Subscriptions & Payments: owner read-only
CREATE POLICY subscriptions_owner_select ON user_subscriptions
  FOR SELECT USING (auth.uid()::text = user_id);

CREATE POLICY payments_owner_select ON payments
  FOR SELECT USING (auth.uid()::text = user_id);

-- Audit logs, API logs, and OAuth provider tokens: strictly server/service-role only
ALTER TABLE api_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE provider_tokens ENABLE ROW LEVEL SECURITY;
ALTER TABLE scheduled_jobs ENABLE ROW LEVEL SECURITY;

CREATE POLICY audit_logs_no_public_access ON audit_logs
  FOR SELECT USING (false);

CREATE POLICY provider_tokens_no_public_access ON provider_tokens
  FOR ALL USING (false);

CREATE POLICY api_logs_no_public_access ON api_logs
  FOR SELECT USING (false);
