with source as (
    select
        nct_id,
        brief_title,
        official_title,
        overall_status,
        phase,
        study_type,
        start_date,
        completion_date,
        enrollment_count,
        lead_sponsor,
        conditions,
        interventions,
        primary_outcomes,
        countries,
        loaded_at
    from {{ source('raw', 'clinical_trials') }}
),

cleaned as (
    select
        -- identifiers
        nct_id,

        -- titles
        brief_title,
        official_title,

        -- clean status
        case overall_status
            when 'RECRUITING'              then 'Recruiting'
            when 'COMPLETED'               then 'Completed'
            when 'TERMINATED'              then 'Terminated'
            when 'NOT_YET_RECRUITING'      then 'Not Yet Recruiting'
            when 'ACTIVE_NOT_RECRUITING'   then 'Active Not Recruiting'
            when 'WITHDRAWN'               then 'Withdrawn'
            when 'SUSPENDED'               then 'Suspended'
            when 'UNKNOWN'                 then 'Unknown'
            when 'APPROVED_FOR_MARKETING'  then 'Approved for Marketing'
            when 'ENROLLING_BY_INVITATION' then 'Enrolling by Invitation'
            when 'NO_LONGER_AVAILABLE'     then 'No Longer Available'
            else overall_status
        end as trial_status,

        -- clean phase
        case
            when phase like '%PHASE1%' and phase like '%PHASE2%' then 'Phase 1/2'
            when phase like '%PHASE2%' and phase like '%PHASE3%' then 'Phase 2/3'
            when phase like '%PHASE3%' and phase like '%PHASE4%' then 'Phase 3/4'
            when phase like '%PHASE1%' then 'Phase 1'
            when phase like '%PHASE2%' then 'Phase 2'
            when phase like '%PHASE3%' then 'Phase 3'
            when phase like '%PHASE4%' then 'Phase 4'
            when phase = '[]'          then 'Not Applicable'
            when phase like '%NA%'     then 'Not Applicable'
            else 'Unknown'
        end as trial_phase,

        -- study type
        study_type,

        -- dates
        TRY_TO_DATE(start_date, 'YYYY-MM-DD')      as start_date,
        TRY_TO_DATE(completion_date, 'YYYY-MM-DD') as completion_date,

        -- enrollment
        enrollment_count,

        -- sponsor
        upper(trim(lead_sponsor)) as lead_sponsor,

        -- classify sponsor type
        case
            when lower(lead_sponsor) like '%university%'
              or lower(lead_sponsor) like '%college%'
              or lower(lead_sponsor) like '%institute%'  then 'Academic'
            when lower(lead_sponsor) like '%pharma%'
              or lower(lead_sponsor) like '%biotech%'
              or lower(lead_sponsor) like '%therapeutics%'
              or lower(lead_sponsor) like '%oncology%'   then 'Industry'
            when lower(lead_sponsor) like '%national%'
              or lower(lead_sponsor) like '%nih%'
              or lower(lead_sponsor) like '%nci%'
              or lower(lead_sponsor) like '%fda%'        then 'Government'
            else 'Other'
        end as sponsor_type,

        -- arrays
        conditions,
        interventions,
        primary_outcomes,
        countries,

        -- metadata
        loaded_at,
        current_timestamp() as dbt_updated_at

    from source
    where nct_id is not null
      and brief_title is not null
)

select * from cleaned