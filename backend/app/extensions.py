import os
import certifi
import pymongo
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError
from app.config import Config

class Database:
    def __init__(self):
        self._client = None
        self._db = None
        self.is_mock = False

    def init_app(self, app=None):
        uri = Config.MONGO_URI
        db_name = Config.MONGO_DB_NAME
        
        # Connect to MongoDB Atlas with robust TLS and certifi on Windows
        try:
            client = pymongo.MongoClient(
                uri,
                tlsCAFile=certifi.where(),
                serverSelectionTimeoutMS=15000,
                connectTimeoutMS=15000,
                socketTimeoutMS=15000
            )
            client.admin.command('ping')
            self._client = client
            self._db = client[db_name]
            self.is_mock = False
            if app:
                app.logger.info("Connected to MongoDB Atlas successfully.")
            else:
                print("Connected to MongoDB Atlas successfully.")
        except (ConnectionFailure, ServerSelectionTimeoutError, Exception) as e:
            if app:
                app.logger.warning(f"MongoDB connection failed: {e}. Falling back to mongomock.")
            else:
                print(f"MongoDB connection failed: {e}. Falling back to mongomock.")
            import mongomock
            self._client = mongomock.MongoClient()
            self._db = self._client[db_name]
            self.is_mock = True
            try:
                from app.seed import seed_database
                seed_database()
            except Exception as seed_err:
                pass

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
