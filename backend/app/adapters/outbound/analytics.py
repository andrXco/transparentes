import duckdb

from app.application.analytics import Cell, Delivery


class DuckDBGateway:
    def aggregate(self, deliveries: list[Delivery]) -> list[Cell]:
        with duckdb.connect(":memory:") as connection:
            connection.execute("""
                CREATE TABLE deliveries (
                    municipality VARCHAR,
                    period VARCHAR,
                    support_type VARCHAR,
                    amount_cop BIGINT,
                    merchant_count BIGINT
                )
            """)
            if deliveries:
                connection.executemany("INSERT INTO deliveries VALUES (?, ?, ?, ?, ?)", deliveries)
            return connection.execute("""
                SELECT municipality, period, support_type, COUNT(*) AS count,
                       SUM(amount_cop)::BIGINT AS amount_cop, MIN(merchant_count)
                FROM deliveries
                GROUP BY municipality, period, support_type
                ORDER BY municipality, period, support_type
            """).fetchall()
