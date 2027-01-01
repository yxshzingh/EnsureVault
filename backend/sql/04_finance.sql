-- ============================================================
-- EnsureVault — Company Reserve, Commission and Leaderboard
-- ============================================================

-- 1. Company Reserve Table
CREATE TABLE IF NOT EXISTS company_reserve (
    id              INT PRIMARY KEY DEFAULT 1,
    balance         DECIMAL(16,2) NOT NULL DEFAULT 10000000.00, -- Default 10M
    last_updated    TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT single_row CHECK (id = 1)
);

-- Initialize balance if empty
INSERT IGNORE INTO company_reserve (id, balance) VALUES (1, 10000000.00);

-- 2. Commission Ledger (Tracking Agent Earnings)
CREATE TABLE IF NOT EXISTS commission_ledger (
    entry_id        INT AUTO_INCREMENT PRIMARY KEY,
    agent_id        INT NOT NULL,
    policy_id       INT NOT NULL,
    amount          DECIMAL(12,2) NOT NULL,
    earned_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (agent_id) REFERENCES agent(agent_id) ON DELETE CASCADE,
    FOREIGN KEY (policy_id) REFERENCES policy(policy_id) ON DELETE CASCADE
);

-- 3. Agent Leaderboard View
-- Policies and commission are totalled separately. Joining both tables
-- directly would count each commission once per policy.
CREATE OR REPLACE VIEW v_agent_leaderboard AS
SELECT
    a.agent_id,
    a.name AS agent_name,
    a.region,
    COALESCE(p.sold, 0)    AS total_policies_sold,
    COALESCE(p.premium, 0) AS total_premium_value,
    COALESCE(l.earned, 0)  AS total_commission_earned
FROM agent a
LEFT JOIN (SELECT agent_id, COUNT(*) AS sold, SUM(premium_amount) AS premium
             FROM policy GROUP BY agent_id) p ON a.agent_id = p.agent_id
LEFT JOIN (SELECT agent_id, SUM(amount) AS earned
             FROM commission_ledger GROUP BY agent_id) l ON a.agent_id = l.agent_id
ORDER BY total_premium_value DESC;

-- ============================================================
-- 4. Commission Trigger
-- ============================================================
-- Agents earn commission when a customer pays a premium, never on
-- claim payouts and never twice for the same payment:
--   commission = payment amount x commission_rate / 100
-- ============================================================

DROP TRIGGER IF EXISTS trg_calculate_commission;

DELIMITER $$

CREATE TRIGGER trg_calculate_commission
AFTER INSERT ON payment
FOR EACH ROW
BEGIN
    IF NEW.kind = 'Premium' AND NEW.status = 'Success' THEN
        INSERT INTO commission_ledger (agent_id, policy_id, amount)
        SELECT p.agent_id, p.policy_id, ROUND(NEW.amount * a.commission_rate / 100, 2)
          FROM policy p JOIN agent a ON p.agent_id = a.agent_id
         WHERE p.policy_id = NEW.policy_id AND a.commission_rate > 0;
    END IF;
END$$

DELIMITER ;
