import os
import sqlite3

DB_PATH = os.path.join("data", "wallets.db")

PROTOCOL_COLUMNS = [
    "KYO_Finance", "Posse", "Sake", "SoneFI", "SoneX", "Sonus", "Untitled_Bank", "WaveX", "SonusLock"
]

class WalletDatabase:
    def __init__(self, db_path=DB_PATH):
        self.conn = sqlite3.connect(db_path)
        self.cursor = self.conn.cursor()
        self.create_table()

    def create_table(self):
        columns = ", ".join([f"{col} BOOLEAN DEFAULT 0" for col in PROTOCOL_COLUMNS])
        self.cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS wallets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                privatekey TEXT NOT NULL,
                proxy TEXT,
                {columns}
            )
        """)
        self.conn.commit()

    def insert_wallet(self, privatekey, proxy=None):
        placeholders = ', '.join(['?'] * (2 + len(PROTOCOL_COLUMNS)))
        values = [privatekey, proxy] + [0] * len(PROTOCOL_COLUMNS)
        self.cursor.execute(f"""
            INSERT INTO wallets (privatekey, proxy, {', '.join(PROTOCOL_COLUMNS)})
            VALUES ({placeholders})
        """, values)
        self.conn.commit()

    def get_wallets(self):
        self.cursor.execute("SELECT * FROM wallets")
        return self.cursor.fetchall()

    def mark_protocol_complete(self, privatekey, protocol_name):
        if protocol_name not in PROTOCOL_COLUMNS:
            raise ValueError(f"Invalid protocol name: {protocol_name}")
        self.cursor.execute(f"""
            UPDATE wallets SET {protocol_name} = 1 WHERE privatekey = ?
        """, (privatekey,))
        self.conn.commit()

    def is_protocol_completed(self, privatekey, protocol_name):
        if protocol_name not in PROTOCOL_COLUMNS:
            raise ValueError(f"Invalid protocol name: {protocol_name}")
        self.cursor.execute(f"""
            SELECT {protocol_name} FROM wallets WHERE privatekey = ?
        """, (privatekey,))
        result = self.cursor.fetchone()
        return result and result[0] == 1