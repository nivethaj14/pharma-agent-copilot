import os
import snowflake.connector
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")


def _get_private_key_bytes():
    from cryptography.hazmat.primitives import serialization

    # Try Streamlit secrets first
    try:
        import streamlit as st
        private_key_text = st.secrets["private_key"]
        private_key = serialization.load_pem_private_key(
            private_key_text.encode(),
            password=None
        )
        return private_key.private_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        )
    except Exception as e:
        pass

    # Fall back to local key file
    key_path = os.getenv("SNOWFLAKE_PRIVATE_KEY_PATH")
    if key_path and os.path.exists(key_path):
        with open(key_path, "rb") as key_file:
            private_key = serialization.load_pem_private_key(
                key_file.read(),
                password=None
            )
        return private_key.private_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        )

    raise ValueError("No private key found in Streamlit secrets or local file")


def _get_config():
    # Try Streamlit secrets first
    try:
        import streamlit as st
        return {
            "account": st.secrets["SNOWFLAKE_ACCOUNT"],
            "user": st.secrets["SNOWFLAKE_USER"],
            "role": st.secrets["SNOWFLAKE_ROLE"],
            "warehouse": st.secrets["SNOWFLAKE_WAREHOUSE"],
            "database": st.secrets["SNOWFLAKE_DATABASE"],
            "schema": st.secrets.get("SNOWFLAKE_SCHEMA", "marts")
        }
    except Exception:
        pass

    # Fall back to environment variables
    return {
        "account": os.getenv("SNOWFLAKE_ACCOUNT"),
        "user": os.getenv("SNOWFLAKE_USER"),
        "role": os.getenv("SNOWFLAKE_ROLE"),
        "warehouse": os.getenv("SNOWFLAKE_WAREHOUSE"),
        "database": os.getenv("SNOWFLAKE_DATABASE"),
        "schema": os.getenv("SNOWFLAKE_SCHEMA", "marts")
    }


def get_snowflake_connection(schema="marts"):
    private_key_bytes = _get_private_key_bytes()
    config = _get_config()

    if schema != "marts":
        config["schema"] = schema

    return snowflake.connector.connect(
        account=config["account"],
        user=config["user"],
        private_key=private_key_bytes,
        role=config["role"],
        warehouse=config["warehouse"],
        database=config["database"],
        schema=config["schema"]
    )


def run_query(sql: str, schema: str = "marts") -> list:
    conn = get_snowflake_connection(schema)
    cursor = conn.cursor()
    cursor.execute(sql)
    columns = [col[0].lower() for col in cursor.description]
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    return [dict(zip(columns, row)) for row in rows]


def run_cortex_complete(prompt: str, model: str = "mistral-large2") -> str:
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