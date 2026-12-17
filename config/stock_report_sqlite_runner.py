"""SQLite-only schema adapter; does not emulate PostgreSQL guards or locks."""
import hashlib
import json

from django.db.backends.signals import connection_created
from django.test.runner import DiscoverRunner


def register_state_key(sender, connection, **kwargs):
    if connection.vendor != 'sqlite':
        raise RuntimeError('This reporting runner permits SQLite only.')

    def state_key(value):
        if value is None:
            return None
        snapshot = json.loads(value)
        state = [snapshot.get('invoice_id'), sorted(int(row['id']) for row in snapshot.get('returns', []))]
        return hashlib.sha256(json.dumps(state).encode()).hexdigest()

    connection.connection.create_function('inv_as_state_key', 1, state_key, deterministic=True)


class StockReportSQLiteRunner(DiscoverRunner):
    def setup_databases(self, **kwargs):
        connection_created.connect(register_state_key, dispatch_uid='stock_report_sqlite_state_key')
        return super().setup_databases(**kwargs)
