-- Yesterday must be loaded.
select max(local_date) as last_day
from {{ ref('daily_summary') }}
having max(local_date) < dateadd(day, -1, cast(sysdatetimeoffset() at time zone 'Romance Standard Time' as date))
