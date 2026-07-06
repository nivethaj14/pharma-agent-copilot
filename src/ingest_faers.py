import requests
import os
import snowflake.connector
from cryptography.hazmat.primitives import serialization
from pathlib import Path
from dotenv import load_dotenv
import time

load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")


def get_snowflake_connection():
    with open(os.getenv("SNOWFLAKE_PRIVATE_KEY_PATH"), "rb") as key_file:
        private_key = serialization.load_pem_private_key(
            key_file.read(), password=None
        )
    private_key_bytes = private_key.private_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()
    )
    return snowflake.connector.connect(
        account=os.getenv("SNOWFLAKE_ACCOUNT"),
        user=os.getenv("SNOWFLAKE_USER"),
        private_key=private_key_bytes,
        role=os.getenv("SNOWFLAKE_ROLE"),
        warehouse=os.getenv("SNOWFLAKE_WAREHOUSE"),
        database=os.getenv("SNOWFLAKE_DATABASE"),
        schema="raw"
    )


def create_faers_table(cursor):
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pharma_agent_db.raw.faers_reports (
            primary_id STRING,
            case_id STRING,
            fda_dt STRING,
            reporter_country STRING,
            drug_name STRING,
            drug_role STRING,
            reaction STRING,
            outcome STRING,
            serious STRING,
            age STRING,
            sex STRING,
            loaded_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
        )
    """)
    print("FAERS raw table ready.")


def fetch_faers_batch(search_term, skip=0, limit=100):
    """Fetch one batch from openFDA API with timeout and retry."""
    url = "https://api.fda.gov/drug/event.json"
    params = {
        "search": f"patient.reaction.reactionmeddrapt:{search_term}",
        "limit": limit,
        "skip": skip
    }
    try:
        response = requests.get(url, params=params, timeout=15)
        if response.status_code == 200:
            return response.json().get("results", [])
        elif response.status_code == 429:
            print("  Rate limited — waiting 10 seconds...")
            time.sleep(10)
            return []
        else:
            print(f"  API error: {response.status_code}")
            return []
    except requests.exceptions.Timeout:
        print("  Timeout — skipping batch")
        return []
    except Exception as e:
        print(f"  Error: {e}")
        return []


def parse_and_insert(cursor, records):
    """Parse and insert records one by one."""
    inserted = 0
    for record in records:
        patient = record.get("patient", {})
        safety_id = record.get("safetyreportid", "")
        drugs = patient.get("drug", [])
        reactions = patient.get("reaction", [])
        serious = str(record.get("serious", ""))
        country = record.get("occurcountry", "")
        fda_dt = record.get("receiptdate", "")
        age = str(patient.get("patientonsetage", ""))
        sex = str(patient.get("patientsex", ""))

        for drug in drugs:
            drug_name = drug.get("medicinalproduct", "").upper()
            drug_role = str(drug.get("drugcharacterization", ""))
            if not drug_name:
                continue
            for i, rxn in enumerate(reactions):
                reaction = rxn.get("reactionmeddrapt", "").upper()
                outcome = str(rxn.get("reactionoutcome", ""))
                primary_id = f"{safety_id}_{i}"

                cursor.execute(
                    "SELECT COUNT(*) FROM pharma_agent_db.raw.faers_reports WHERE primary_id = %s",
                    (primary_id,)
                )
                if cursor.fetchone()[0] > 0:
                    continue

                cursor.execute("""
                    INSERT INTO pharma_agent_db.raw.faers_reports (
                        primary_id, case_id, fda_dt, reporter_country,
                        drug_name, drug_role, reaction, outcome,
                        serious, age, sex
                    ) SELECT %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s
                """, (
                    primary_id, safety_id, fda_dt, country,
                    drug_name, drug_role, reaction, outcome,
                    serious, age, sex
                ))
                inserted += 1
    return inserted


if __name__ == "__main__":
    conn = get_snowflake_connection()
    cursor = conn.cursor()
    create_faers_table(cursor)

    total_inserted = 0
    search_terms = ["cancer", "tumor", "oncology", "leukemia"]

    for term in search_terms:
        print(f"\nFetching FAERS for: {term}")
        for skip in range(0, 300, 100):
            print(f"  Batch skip={skip}...")
            records = fetch_faers_batch(term, skip=skip, limit=100)
            if not records:
                break
            inserted = parse_and_insert(cursor, records)
            conn.commit()
            total_inserted += inserted
            print(f"  Inserted {inserted} rows (total: {total_inserted})")
            time.sleep(1)

    cursor.close()
    conn.close()
    print(f"\nDone. Total inserted: {total_inserted}")