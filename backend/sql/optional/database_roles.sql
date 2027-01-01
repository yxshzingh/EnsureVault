-- ============================================================
-- EnsureVault - Database roles (optional, not loaded by default)
-- Roles have no password of their own. Create a user with a strong
-- password, then: GRANT 'ev_analyst' TO 'someone'@'host';
-- ============================================================

-- 1. Full rights on this database
CREATE ROLE IF NOT EXISTS 'ev_dba';
GRANT ALL PRIVILEGES ON ensurevault.* TO 'ev_dba';

-- 2. Read only, without password hashes or uploaded identity documents
CREATE ROLE IF NOT EXISTS 'ev_analyst';
GRANT SELECT ON ensurevault.policy_overview     TO 'ev_analyst';
GRANT SELECT ON ensurevault.v_agent_leaderboard TO 'ev_analyst';
GRANT SELECT ON ensurevault.claim               TO 'ev_analyst';
GRANT SELECT ON ensurevault.payment             TO 'ev_analyst';

-- 3. Can read and decide claims, but not create them
CREATE ROLE IF NOT EXISTS 'ev_claims_processor';
GRANT SELECT, UPDATE ON ensurevault.claim TO 'ev_claims_processor';
GRANT SELECT ON ensurevault.policy_overview TO 'ev_claims_processor';
