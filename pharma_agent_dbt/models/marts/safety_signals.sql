with signals as (
    select * from {{ ref('int_signal_detection') }}
),

final as (
    select
        -- identifiers
        drug_name,
        reaction,

        -- signal metrics
        observed_count,
        expected_count,
        reporting_odds_ratio,
        signal_strength,
        serious_count,
        serious_rate_pct,
        unique_cases,
        country_count,

        -- temporal
        first_reported,
        last_reported,
        datediff(
            'day',
            first_reported,
            last_reported
        ) as signal_duration_days,

        -- totals for context
        drug_total_reports,
        reaction_total_reports,
        total_reports,

        -- priority flag for human review
        case
            when signal_strength = 'Strong Signal'
            and serious_rate_pct > 50 then true
            else false
        end as requires_human_review,

        -- search text for agent
        drug_name || ' ' || reaction || ' ' ||
        signal_strength as search_text,

        current_timestamp() as dbt_updated_at

    from signals
    where signal_strength != 'No Signal'
      and signal_strength != 'Insufficient Data'
)

select * from final
order by reporting_odds_ratio desc nulls last