import requests
import json
import os
import snowflake.connector
from cryptography.hazmat.primitives import serialization
from pathlib import Path
from dotenv import load_dotenv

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


def fetch_trials(condition="oncology", max_records=500):
    trials = []
    next_page_token = None
    base_url = "https://clinicaltrials.gov/api/v2/studies"
    print(f"Fetching trials for condition: {condition}")
    while len(trials) < max_records:
        params = {
            "query.cond": condition,
            "pageSize": 100,
            "format": "json",
            "fields": (
                "NCTId,BriefTitle,OfficialTitle,OverallStatus,"
                "Phase,StudyType,StartDate,CompletionDate,"
                "EnrollmentCount,LeadSponsorName,Condition,"
                "InterventionName,InterventionType,"
                "PrimaryOutcomeMeasure,LocationCountry"
            )
        }
        if next_page_token:
            params["pageToken"] = next_page_token
        response = requests.get(base_url, params=params, timeout=30)
        data = response.json()
        studies = data.get("studies", [])
        if not studies:
            break
        trials.extend(studies)
        print(f"  Fetched {len(trials)} trials so far...")
        next_page_token = data.get("nextPageToken")
        if not next_page_token:
            break
    print(f"Total trials fetched: {len(trials)}")
    return trials[:max_records]


def create_raw_table(cursor):
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pharma_agent_db.raw.clinical_trials (
            nct_id STRING,
            brief_title STRING,
            official_title STRING,
            overall_status STRING,
            phase STRING,
            study_type STRING,
            start_date STRING,
            completion_date STRING,
            enrollment_count INTEGER,
            lead_sponsor STRING,
            conditions VARIANT,
            interventions VARIANT,
            primary_outcomes VARIANT,
            countries VARIANT,
            raw_json VARIANT,
            loaded_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
        )
    """)
    print("Raw table ready.")


def load_trials_to_snowflake(trials):
    conn = get_snowflake_connection()
    cursor = conn.cursor()
    create_raw_table(cursor)
    inserted = 0
    skipped = 0
    for trial in trials:
        proto = trial.get("protocolSection", {})
        id_module = proto.get("identificationModule", {})
        status_module = proto.get("statusModule", {})
        design_module = proto.get("designModule", {})
        sponsor_module = proto.get("sponsorCollaboratorsModule", {})
        conditions_module = proto.get("conditionsModule", {})
        interventions_module = proto.get("armsInterventionsModule", {})
        outcomes_module = proto.get("outcomesModule", {})
        contacts_module = proto.get("contactsLocationsModule", {})
        nct_id = id_module.get("nctId", "")
        if not nct_id:
            skipped += 1
            continue
        cursor.execute(
            "SELECT COUNT(*) FROM pharma_agent_db.raw.clinical_trials WHERE nct_id = %s",
            (nct_id,)
        )
        if cursor.fetchone()[0] > 0:
            skipped += 1
            continue
        cursor.execute("""
            INSERT INTO pharma_agent_db.raw.clinical_trials (
                nct_id, brief_title, official_title, overall_status,
                phase, study_type, start_date, completion_date,
                enrollment_count, lead_sponsor, conditions,
                interventions, primary_outcomes, countries, raw_json
            ) SELECT %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,
                PARSE_JSON(%s),PARSE_JSON(%s),
                PARSE_JSON(%s),PARSE_JSON(%s),PARSE_JSON(%s)
        """, (
            nct_id,
            id_module.get("briefTitle", ""),
            id_module.get("officialTitle", ""),
            status_module.get("overallStatus", ""),
            str(design_module.get("phases", [])),
            design_module.get("studyType", ""),
            status_module.get("startDateStruct", {}).get("date", ""),
            status_module.get("completionDateStruct", {}).get("date", ""),
            design_module.get("enrollmentInfo", {}).get("count"),
            sponsor_module.get("leadSponsor", {}).get("name", ""),
            json.dumps(conditions_module.get("conditions", [])),
            json.dumps([i.get("name", "") for i in interventions_module.get("interventions", [])]),
            json.dumps([o.get("measure", "") for o in outcomes_module.get("primaryOutcomes", [])]),
            json.dumps(list(set([loc.get("country", "") for loc in contacts_module.get("locations", [])]))),
            json.dumps(trial)
        ))
        inserted += 1
    conn.commit()
    cursor.close()
    conn.close()
    print(f"Inserted: {inserted} | Skipped: {skipped}")


if __name__ == "__main__":
    trials = fetch_trials(condition="oncology", max_records=500)
    load_trials_to_snowflake(trials)
    for condition in ["breast cancer", "lung cancer", "leukemia"]:
        trials = fetch_trials(condition=condition, max_records=200)
        load_trials_to_snowflake(trials)