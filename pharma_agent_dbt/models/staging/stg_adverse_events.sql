with source as (
    select
        primary_id,
        case_id,
        fda_dt,
        reporter_country,
        drug_name,
        drug_role,
        reaction,
        outcome,
        serious,
        age,
        sex,
        loaded_at
    from {{ source('raw', 'faers_reports') }}
),

cleaned as (
    select
        -- identifiers
        primary_id,
        case_id,

        -- dates
        TRY_TO_DATE(fda_dt, 'YYYYMMDD') as report_date,

        -- geography
        upper(trim(reporter_country)) as reporter_country,

        -- drug info
        upper(trim(drug_name)) as drug_name,

        -- clean drug role
        case drug_role
            when '1' then 'Suspect'
            when '2' then 'Concomitant'
            when '3' then 'Interacting'
            else 'Unknown'
        end as drug_role,

        -- reaction
        upper(trim(reaction)) as reaction,

        -- clean outcome
        case outcome
            when '1' then 'Recovered'
            when '2' then 'Recovering'
            when '3' then 'Not Recovered'
            when '4' then 'Fatal'
            when '5' then 'Unknown'
            when '6' then 'Not Applicable'
            else 'Unknown'
        end as outcome,

        -- serious flag
        case serious
            when '1' then true
            when '2' then false
            else null
        end as is_serious,

        -- demographics
        TRY_TO_NUMBER(age) as age_years,
        case age
            when null then 'Unknown'
            else
                case
                    when TRY_TO_NUMBER(age) < 18  then 'Pediatric'
                    when TRY_TO_NUMBER(age) < 65  then 'Adult'
                    when TRY_TO_NUMBER(age) >= 65 then 'Elderly'
                    else 'Unknown'
                end
        end as age_group,

        -- sex
        case sex
            when '1' then 'Male'
            when '2' then 'Female'
            when '0' then 'Unknown'
            else 'Unknown'
        end as sex,

        -- metadata
        loaded_at,
        current_timestamp() as dbt_updated_at

    from source
    where primary_id is not null
      and drug_name is not null
      and reaction is not null
)

select * from cleaned