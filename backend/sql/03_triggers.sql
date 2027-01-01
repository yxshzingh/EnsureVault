-- ============================================================
-- EnsureVault — Business Logic Triggers
-- Enforces data integrity at the database level (BCNF safety net)
-- ============================================================

-- ============================================================
-- TRIGGER 1: Duplicate Claims Prevention
-- Fires BEFORE inserting a new claim.
-- Blocks a customer from filing more than one claim on the
-- same policy within a 24-hour window to prevent spam/fraud.
-- ============================================================
DROP TRIGGER IF EXISTS prevent_duplicate_claim;

DELIMITER $$

CREATE TRIGGER prevent_duplicate_claim
BEFORE INSERT ON claim
FOR EACH ROW
BEGIN
    DECLARE recent_claim_count INT;

    SELECT COUNT(*) INTO recent_claim_count
    FROM claim
    WHERE policy_id = NEW.policy_id
      AND status <> 'Rejected'
      AND created_at >= DATE_SUB(NOW(), INTERVAL 1 DAY);

    IF recent_claim_count > 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'DUPLICATE_CLAIM: A claim for this policy has already been filed within the last 24 hours. Please wait before submitting another.';
    END IF;
END$$

DELIMITER ;


-- ============================================================
-- TRIGGER 2: KYC Verification Constraint (Policy Purchase)
-- Fires BEFORE inserting a new policy.
-- ensures that only customers with kyc_status = 'Verified'
-- are allowed to purchase a policy.
-- ============================================================
DROP TRIGGER IF EXISTS enforce_kyc_before_policy;

DELIMITER $$

CREATE TRIGGER enforce_kyc_before_policy
BEFORE INSERT ON policy
FOR EACH ROW
BEGIN
    DECLARE customer_kyc_status ENUM('Verified', 'Pending', 'Rejected');

    SELECT kyc_status INTO customer_kyc_status
    FROM customer
    WHERE customer_id = NEW.customer_id;

    IF customer_kyc_status != 'Verified' THEN
        SIGNAL SQLSTATE '45001'
            SET MESSAGE_TEXT = 'KYC_UNVERIFIED: Customer must complete KYC verification before purchasing a policy.';
    END IF;
END$$

DELIMITER ;


-- ============================================================
-- TRIGGER 3: KYC Verification Constraint (Claim Submission)
-- Fires BEFORE inserting a new claim.
-- Ensures that only customers with kyc_status = 'Verified'
-- are allowed to file a claim.
-- ============================================================
DROP TRIGGER IF EXISTS enforce_kyc_before_claim;

DELIMITER $$

CREATE TRIGGER enforce_kyc_before_claim
BEFORE INSERT ON claim
FOR EACH ROW
BEGIN
    DECLARE customer_kyc_status ENUM('Verified', 'Pending', 'Rejected');

    SELECT c.kyc_status INTO customer_kyc_status
    FROM customer c
    JOIN policy p ON c.customer_id = p.customer_id
    WHERE p.policy_id = NEW.policy_id;

    IF customer_kyc_status != 'Verified' THEN
        SIGNAL SQLSTATE '45002'
            SET MESSAGE_TEXT = 'KYC_UNVERIFIED: Your account must be KYC Verified before you can submit a claim.';
    END IF;
END$$

DELIMITER ;


-- ============================================================
-- TRIGGER 4: Claim Limits
-- Fires BEFORE inserting a new claim.
-- The incident must fall inside the cover period, and the claim
-- cannot be for more than the plan covers.
-- ============================================================
DROP TRIGGER IF EXISTS enforce_claim_limits;

DELIMITER $$

CREATE TRIGGER enforce_claim_limits
BEFORE INSERT ON claim
FOR EACH ROW
BEGIN
    DECLARE v_start DATE;
    DECLARE v_end DATE;
    DECLARE v_max DECIMAL(14,2);

    SELECT p.start_date, p.end_date, pt.max_coverage
      INTO v_start, v_end, v_max
      FROM policy p JOIN policy_type pt ON p.type_id = pt.type_id
     WHERE p.policy_id = NEW.policy_id;

    IF NEW.incident_date < v_start OR NEW.incident_date > v_end OR NEW.incident_date > CURDATE() THEN
        SIGNAL SQLSTATE '45005'
            SET MESSAGE_TEXT = 'The incident date is outside the policy cover period.';
    END IF;

    IF NEW.claim_amount > v_max THEN
        SIGNAL SQLSTATE '45006'
            SET MESSAGE_TEXT = 'The claim is for more than this policy covers.';
    END IF;
END$$

DELIMITER ;


-- ============================================================
-- TRIGGERS 5 and 6: The audit log is append-only
-- ============================================================
DROP TRIGGER IF EXISTS audit_log_no_update;
DROP TRIGGER IF EXISTS audit_log_no_delete;

DELIMITER $$

CREATE TRIGGER audit_log_no_update BEFORE UPDATE ON audit_log
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45007' SET MESSAGE_TEXT = 'The audit log cannot be changed.';
END$$

CREATE TRIGGER audit_log_no_delete BEFORE DELETE ON audit_log
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45007' SET MESSAGE_TEXT = 'The audit log cannot be changed.';
END$$

DELIMITER ;
