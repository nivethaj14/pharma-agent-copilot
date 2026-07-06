with trials as (
    select * from {{ ref('int_trial_metrics') }}
),

final as (
    select
        -- identifiers
        nct_id,
        brief_title,
        official_title,

        -- trial classification
        trial_status,
        trial_phase,
        study_type,
        sponsor_type,
        lead_sponsor,

        -- timing
        start_date,
        completion_date,
        trial_duration_days,
        duration_bucket,

        -- enrollment
        enrollment_count,
        enrollment_size,

        -- flags
        is_active,
        is_completed,
        is_international,

        -- arrays as strings for easy querying
        array_to_string(conditions, ', ')    as conditions_list,
        array_to_string(interventions, ', ') as interventions_list,
        array_to_string(primary_outcomes, ', ') as outcomes_list,
        array_to_string(countries, ', ')     as countries_list,

        -- full text for search
        brief_title || ' ' ||
        coalesce(trial_phase, '') || ' ' ||
        coalesce(trial_status, '') || ' ' ||
        coalesce(lead_sponsor, '') as search_text,

        -- metadata
        dbt_updated_at

    from trials
)

select * from final