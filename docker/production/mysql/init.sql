CREATE DATABASE IF NOT EXISTS wryspy CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE wryspy;

CREATE TABLE IF NOT EXISTS sessions (
    id VARCHAR(64) PRIMARY KEY,
    mode VARCHAR(32) NOT NULL,
    local_date VARCHAR(16) NULL,
    timezone VARCHAR(64) NULL,
    total_targets INT NOT NULL DEFAULT 1,
    completed_targets INT NOT NULL DEFAULT 0,
    status VARCHAR(32) NOT NULL DEFAULT 'active',
    started_at BIGINT NOT NULL,
    completed_at BIGINT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS session_targets (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id VARCHAR(64) NOT NULL,
    target_index INT NOT NULL,
    scan_id VARCHAR(255) NOT NULL,
    tile_row INT NOT NULL,
    tile_col INT NOT NULL,
    started_at BIGINT NULL,
    scan_found_at BIGINT NULL,
    completed_at BIGINT NULL,
    wrong_scan_count INT NOT NULL DEFAULT 0,
    wrong_tile_count INT NOT NULL DEFAULT 0,
    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
    INDEX idx_session_target (session_id, target_index)
);

CREATE TABLE IF NOT EXISTS guesses (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id VARCHAR(64) NOT NULL,
    target_index INT NOT NULL,
    guessed_scan_id VARCHAR(255) NOT NULL,
    guessed_row INT NOT NULL,
    guessed_col INT NOT NULL,
    outcome VARCHAR(32) NOT NULL,
    elapsed_ms BIGINT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
    INDEX idx_session_guesses (session_id, target_index)
);
