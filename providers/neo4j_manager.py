import os
import logging
from typing import Any, Dict, List, Optional
from dotenv import load_dotenv
from neo4j import GraphDatabase, Driver, Session
import truststore

load_dotenv()

logger = logging.getLogger(__name__)


class Neo4jManager:
    """
    Singleton-like access to the Neo4j Driver.
    Manages connection lifecycle, session creation, and read/write Cypher execution.
    """

    _driver: Optional[Driver] = None

    @classmethod
    def get_driver(cls) -> Driver:
        if cls._driver is None:
            uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
            user = os.getenv("NEO4J_USER", "neo4j")
            password = os.getenv("NEO4J_PASSWORD")
            if not password:
                raise EnvironmentError(
                    "NEO4J_PASSWORD is not set. "
                    "Add it to your .env file or export it as an environment variable."
                )
            truststore.inject_into_ssl()
            cls._driver = GraphDatabase.driver(uri, auth=(user, password))
        return cls._driver

    @classmethod
    def get_database(cls) -> Optional[str]:
        db = os.getenv("NEO4J_DATABASE", "").strip()
        return db or None

    @classmethod
    def get_session(cls, database: Optional[str] = None) -> Session:
        driver = cls.get_driver()
        target_db = database if database is not None else cls.get_database()
        return driver.session(database=target_db) if target_db else driver.session()

    @classmethod
    def verify_connectivity(cls) -> None:
        driver = cls.get_driver()
        driver.verify_connectivity()
        logger.info("Connected to Neo4j successfully.")

    @classmethod
    def execute_read(
        cls,
        query: str,
        parameters: Optional[Dict[str, Any]] = None,
        database: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        with cls.get_session(database=database) as session:
            result = session.run(query, parameters or {})
            return [record.data() for record in result]

    @classmethod
    def execute_write(
        cls,
        query: str,
        parameters: Optional[Dict[str, Any]] = None,
        database: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        def _tx(tx):
            result = tx.run(query, parameters or {})
            return [record.data() for record in result]

        with cls.get_session(database=database) as session:
            return session.execute_write(_tx)

    @classmethod
    def close(cls) -> None:
        if cls._driver is not None:
            cls._driver.close()
            cls._driver = None
            logger.info("Neo4j driver closed.")
