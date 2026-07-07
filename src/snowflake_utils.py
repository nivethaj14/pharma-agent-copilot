import os
import snowflake.connector
from cryptography.hazmat.primitives import serialization
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

def get_snowflake_connection(schema="marts"):
    from cryptography.hazmat.primitives import serialization
    import os

    try:
        import streamlit as st
        private_key_text = st.secrets["private_key"]
        private_key = serialization.load_pem_private_key(
            private_key_text.encode(), password=None
        )
        account = st.secrets["SNOWFLAKE_ACCOUNT"]
        user = st.secrets["SNOWFLAKE_USER"]
        role = st.secrets["SNOWFLAKE_ROLE"]
        warehouse = st.secrets["SNOWFLAKE_WAREHOUSE"]
        database = st.secrets["SNOWFLAKE_DATABASE"]
        schema = st.secrets.get("SNOWFLAKE_SCHEMA", schema)
    except Exception:
        with open(os.getenv("SNOWFLAKE_PRIVATE_KEY_PATH"), "rb") as key_file:
            private_key = serialization.load_pem_private_key(
                key_file.read(), password=None
            )
        account = os.getenv("SNOWFLAKE_ACCOUNT")
        user = os.getenv("SNOWFLAKE_USER")
        role = os.getenv("SNOWFLAKE_ROLE")
        warehouse = os.getenv("SNOWFLAKE_WAREHOUSE")
        database = os.getenv("SNOWFLAKE_DATABASE")

    private_key_bytes = private_key.private_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()
    )

    return snowflake.connector.connect(
        account=account,
        user=user,
        private_key=private_key_bytes,
        role=role,
        warehouse=warehouse,
        database=database,
        schema=schema
    )

def run_query(sql: str, schema: str = "marts") -> list:
    """Run a SQL query and return results as list of dicts."""
    conn = get_snowflake_connection(schema)
    cursor = conn.cursor()
    cursor.execute(sql)
    columns = [col[0].lower() for col in cursor.description]
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    return [dict(zip(columns, row)) for row in rows]


def run_cortex_complete(prompt: str, model: str = "mistral-large2") -> str:
    """Call Snowflake Cortex COMPLETE for LLM generation."""
    conn = get_snowflake_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT SNOWFLAKE.CORTEX.COMPLETE(%s, %s) AS response",
        (model, prompt)
    )
    row = cursor.fetchone()
    cursor.close()
    conn.close()
    return row[0] if row else ""