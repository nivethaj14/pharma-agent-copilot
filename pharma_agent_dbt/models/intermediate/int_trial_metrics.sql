with trials as (
    select * from {{ ref('stg_clinical_trials') }}
),

metrics as (
    select
        -- identifiers
        nct_id,
        brief_title,
        official_title,

        -- status and phase
        trial_status,
        trial_phase,
        study_type,
        sponsor_type,
        lead_sponsor,

        -- dates
        start_date,
        completion_date,

        -- calculate trial duration in days
        case
            when start_date is not null
            and completion_date is not null
            then datediff('day', start_date, completion_date)
            else null
        end as trial_duration_days,

        -- calculate trial duration bucket
        case
            when datediff('day', start_date, completion_date) < 365
                then 'Less than 1 year'
            when datediff('day', start_date, completion_date) < 730
                then '1-2 years'
            when datediff('day', start_date, completion_date) < 1825
                then '2-5 years'
            when datediff('day', start_date, completion_date) >= 1825
                then 'More than 5 years'
            else 'Unknown'
        end as duration_bucket,

        -- enrollment
        enrollment_count,
        case
            when enrollment_count < 50   then 'Small (<50)'
            when enrollment_count < 200  then 'Medium (50-200)'
            when enrollment_count < 1000 then 'Large (200-1000)'
            when enrollment_count >= 1000 then 'Very Large (1000+)'
            else 'Unknown'
        end as enrollment_size,

        -- is trial active
        case
            when trial_status in ('Recruiting', 'Active Not Recruiting',
                                  'Not Yet Recruiting')
            then true
            else false
        end as is_active,

        -- is trial completed
        case
            when trial_status = 'Completed' then true
            else false
        end as is_completed,

        -- arrays
        conditions,
        interventions,
        primary_outcomes,
        countries,

        -- is international
        case
            when array_size(countries) > 1 then true
            else false
        end as is_international,

        -- metadata
        dbt_updated_at

    from trials
)

select * from metrics