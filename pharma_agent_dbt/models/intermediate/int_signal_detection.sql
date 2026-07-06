with adverse_events as (
    select * from {{ ref('stg_adverse_events') }}
),

-- count total reports per drug
drug_totals as (
    select
        drug_name,
        count(*) as drug_total_reports
    from adverse_events
    where drug_role = 'Suspect'
    group by drug_name
),

-- count total reports per reaction
reaction_totals as (
    select
        reaction,
        count(*) as reaction_total_reports
    from adverse_events
    group by reaction
),

-- count co-occurrences of drug + reaction
drug_reaction_counts as (
    select
        drug_name,
        reaction,
        count(*) as observed_count,
        sum(case when is_serious then 1 else 0 end) as serious_count,
        count(distinct case_id) as unique_cases,
        count(distinct reporter_country) as country_count,
        min(report_date) as first_reported,
        max(report_date) as last_reported
    from adverse_events
    where drug_role = 'Suspect'
      and drug_name is not null
      and reaction is not null
    group by drug_name, reaction
),

-- get total number of reports
total_reports as (
    select count(*) as n
    from adverse_events
),

-- calculate reporting odds ratio (ROR) for signal detection
-- ROR = (observed/expected) where expected = drug_total * reaction_total / n
signal_scores as (
    select
        drc.drug_name,
        drc.reaction,
        drc.observed_count,
        drc.serious_count,
        drc.unique_cases,
        drc.country_count,
        drc.first_reported,
        drc.last_reported,
        dt.drug_total_reports,
        rt.reaction_total_reports,
        tr.n as total_reports,

        -- expected count
        round(
            (dt.drug_total_reports * rt.reaction_total_reports) / tr.n,
            4
        ) as expected_count,

        -- reporting odds ratio
        round(
            case
                when (dt.drug_total_reports * rt.reaction_total_reports) = 0
                then null
                else drc.observed_count /
                     nullif(
                         (dt.drug_total_reports * rt.reaction_total_reports) / tr.n,
                         0
                     )
            end,
            4
        ) as reporting_odds_ratio,

        -- signal strength classification
        case
            when drc.observed_count < 3 then 'Insufficient Data'
            when round(
                drc.observed_count /
                nullif(
                    (dt.drug_total_reports * rt.reaction_total_reports) / tr.n,
                    0
                ), 4
            ) >= 5 then 'Strong Signal'
            when round(
                drc.observed_count /
                nullif(
                    (dt.drug_total_reports * rt.reaction_total_reports) / tr.n,
                    0
                ), 4
            ) >= 2 then 'Moderate Signal'
            when round(
                drc.observed_count /
                nullif(
                    (dt.drug_total_reports * rt.reaction_total_reports) / tr.n,
                    0
                ), 4
            ) >= 1 then 'Weak Signal'
            else 'No Signal'
        end as signal_strength,

        -- serious rate
        round(
            drc.serious_count / nullif(drc.observed_count, 0) * 100,
            2
        ) as serious_rate_pct

    from drug_reaction_counts drc
    join drug_totals dt on drc.drug_name = dt.drug_name
    join reaction_totals rt on drc.reaction = rt.reaction
    cross join total_reports tr
)

select * from signal_scores
where observed_count >= 2
order by reporting_odds_ratio desc nulls last