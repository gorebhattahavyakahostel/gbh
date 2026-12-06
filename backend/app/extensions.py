import certifi
import pymongo
from pymongo.errors import OperationFailure
from app.config import Config


def _uses_tls(uri: str) -> bool:
    """Atlas (mongodb+srv://) always uses TLS; plain mongodb:// only when asked for."""
    lowered = uri.lower()
    return lowered.startswith("mongodb+srv://") or "tls=true" in lowered or "ssl=true" in lowered


class Database:
    def __init__(self):
        self._client = None
        self._db = None
        self.is_mock = False

    def _use_mock(self, db_name):
        import mongomock
        self._client = mongomock.MongoClient()
        self._db = self._client[db_name]
        self.is_mock = True

    def init_app(self, app=None):
        config = app.config if app else {}
        uri = config.get("MONGO_URI", Config.MONGO_URI)
        db_name = config.get("MONGO_DB_NAME", Config.MONGO_DB_NAME)
        log_info = app.logger.info if app else print
        log_error = app.logger.error if app else print

        # Tests ask for an isolated in-memory database and must never reach a real server.
        if config.get("USE_MOCK_DB", Config.USE_MOCK_DB):
            self._use_mock(db_name)
            return

        client_kwargs = {
            "serverSelectionTimeoutMS": 5000,
            "connectTimeoutMS": 5000,
            "socketTimeoutMS": 15000,
            "maxPoolSize": 50,
            "minPoolSize": 2,
            "maxIdleTimeMS": 60000,
            "retryWrites": True,
        }
        # Passing tlsCAFile silently forces TLS on, which made plain local MongoDB servers
        # unreachable. Only supply certifi's CA bundle (needed for Atlas on Windows) for TLS URIs.
        if _uses_tls(uri):
            client_kwargs["tlsCAFile"] = certifi.where()

        try:
            client = pymongo.MongoClient(uri, **client_kwargs)
            client.admin.command('ping')
            self._client = client
            self._db = client[db_name]
            self.is_mock = False
            log_info("Connected to MongoDB successfully.")
        except Exception as e:
            if not config.get("MONGO_ALLOW_MOCK_FALLBACK", Config.MONGO_ALLOW_MOCK_FALLBACK):
                raise
            log_error(
                f"MongoDB connection failed: {e}. Falling back to an IN-MEMORY mongomock database: "
                "all data will be lost when the server stops. Set MONGO_ALLOW_MOCK_FALLBACK=False to fail instead."
            )
            self._use_mock(db_name)

    def run_in_transaction(self, callback):
        """
        Run callback(session) as one multi-document transaction where the deployment supports it
        (Atlas / replica sets). Standalone servers and mongomock run it without a session.
        """
        if self.is_mock:
            return callback(None)
        try:
            with self.client.start_session() as session:
                return session.with_transaction(callback)
        except OperationFailure as e:
            # "Transaction numbers are only allowed on a replica set member or mongos" (code 20):
            # the very first operation is rejected before anything is written, so re-run plainly.
            if e.code == 20 or "Transaction numbers are only allowed" in str(e):
                return callback(None)
            raise

    @property
    def db(self):
        if self._db is None:
            self.init_app()
        return self._db

    @property
    def client(self):
        if self._client is None:
            self.init_app()
        return self._client

mongo = Database()
