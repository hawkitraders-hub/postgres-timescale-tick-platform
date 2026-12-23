-- A typical first version of a tick store, with the problems a migration must handle:
--   * exchange_ts is local Indian time with no time zone
--   * last_price is a floating-point number
--   * the symbol is repeated on every row
CREATE TABLE IF NOT EXISTS tick_data (
    id          BIGINT AUTO_INCREMENT PRIMARY KEY,
    symbol      VARCHAR(32) NOT NULL,
    exchange_ts DATETIME(3) NOT NULL,
    last_price  DOUBLE      NOT NULL,
    volume      BIGINT      NOT NULL,
    oi          BIGINT      NULL,
    KEY idx_symbol_ts (symbol, exchange_ts)
) ENGINE=InnoDB
