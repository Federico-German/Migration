# LookML Dimension Groups

## Overview

A `dimension_group` in LookML creates multiple related dimensions from a single definition. It is the idiomatic way to model date/time fields and duration fields in LookML. This is one of the most important concepts for migrating Tableau date fields.

---

## `type: time` — Date/Time Dimension Groups

### Basic Syntax

```lookml
dimension_group: order {
  type: time
  timeframes: [raw, time, date, week, month, quarter, year]
  sql: ${TABLE}.order_date ;;
  datatype: timestamp
}
```

This single definition generates:
- `order_raw` — the raw SQL value
- `order_time` — datetime string (e.g., "2024-01-15 14:30")
- `order_date` — date only (e.g., "2024-01-15")
- `order_week` — week start date (e.g., "2024-01-15")
- `order_month` — month (e.g., "2024-01")
- `order_quarter` — quarter (e.g., "2024-Q1")
- `order_year` — year (e.g., "2024")

### All Parameters

| Parameter | Description | Default |
|---|---|---|
| `type` | `time` or `duration` | required |
| `timeframes` | List of timeframe granularities to generate | `[time, date, week, month, quarter, year]` |
| `sql` | SQL expression for the date/time value | required |
| `datatype` | Source data type: `timestamp`, `date`, `datetime`, `epoch`, `yyyymmdd` | `timestamp` |
| `convert_tz` | Whether to convert timezone. `yes` or `no` | `yes` |
| `label` | Base label (timeframe name is appended automatically) | field name |
| `description` | Tooltip description | |
| `hidden` | Hide all generated dimensions | |
| `tags` | Tags for all generated dimensions | |
| `group_label` | UI group header | |

### Available Timeframes

| Timeframe | Example Output | Description |
|---|---|---|
| `raw` | 2024-01-15 14:30:00 UTC | Original value, no formatting |
| `time` | 2024-01-15 14:30 | Datetime string |
| `date` | 2024-01-15 | Date only |
| `day_of_month` | 15 | Integer 1-31 |
| `day_of_week` | Monday | Day name |
| `day_of_week_index` | 1 | Integer 0-6 (Monday=0) |
| `day_of_year` | 15 | Integer 1-366 |
| `week` | 2024-01-15 | Monday of the week |
| `week_of_year` | 3 | Integer 1-53 |
| `month` | 2024-01 | Year-month |
| `month_name` | January | Month name |
| `month_num` | 1 | Integer 1-12 |
| `fiscal_month_num` | varies | Month within fiscal year |
| `quarter` | 2024-Q1 | Quarter label |
| `quarter_of_year` | 1 | Integer 1-4 |
| `fiscal_quarter` | varies | Fiscal quarter |
| `year` | 2024 | 4-digit year |
| `fiscal_year` | varies | Fiscal year |
| `hour` | 2024-01-15 14:00 | Hour-truncated datetime |
| `hour_of_day` | 14 | Integer 0-23 |
| `minute` | 2024-01-15 14:30 | Minute-truncated datetime |
| `second` | 2024-01-15 14:30:00 | Second-truncated datetime |
| `millisecond` | varies | Millisecond precision |
| `microsecond` | varies | Microsecond precision |
| `time_of_day` | 14:30 | Time portion only |

### Datatype Options

| Datatype | Use When |
|---|---|
| `timestamp` | Column is a TIMESTAMP or TIMESTAMPTZ (default) |
| `date` | Column is a DATE (no time component) |
| `datetime` | Column is a DATETIME (MySQL, BigQuery DATETIME) |
| `epoch` | Column is Unix epoch seconds |
| `yyyymmdd` | Column is an integer in YYYYMMDD format |

### Timezone Handling

```lookml
dimension_group: event {
  type: time
  timeframes: [date, week, month]
  sql: ${TABLE}.event_timestamp ;;
  convert_tz: yes
}
```

`convert_tz: yes` (default) converts from the database timezone to the user's timezone. Set to `no` for UTC-only fields or when conversion is already done in the database.

---

## `type: duration` — Duration Dimension Groups

### Basic Syntax

```lookml
dimension_group: time_to_ship {
  type: duration
  intervals: [hour, day, week]
  sql_start: ${TABLE}.order_date ;;
  sql_end: ${TABLE}.ship_date ;;
}
```

This generates:
- `hours_time_to_ship` — number of hours between start and end
- `days_time_to_ship` — number of days between start and end
- `weeks_time_to_ship` — number of weeks between start and end

### Parameters

| Parameter | Description |
|---|---|
| `type` | `duration` |
| `intervals` | List of duration units to generate |
| `sql_start` | SQL expression for start time |
| `sql_end` | SQL expression for end time |

### Available Intervals

`second`, `minute`, `hour`, `day`, `week`, `month`, `quarter`, `year`

---

## Common Patterns

### Date field for GROUP BY only (no time portion)
```lookml
dimension_group: order {
  type: time
  timeframes: [date, week, month, quarter, year]
  datatype: date
  sql: ${TABLE}.order_date ;;
}
```

### Timestamp with all timeframes
```lookml
dimension_group: created {
  type: time
  timeframes: [raw, time, date, hour, week, month, quarter, year]
  sql: ${TABLE}.created_at ;;
}
```

### Duration between two timestamps
```lookml
dimension_group: processing {
  type: duration
  intervals: [minute, hour, day]
  sql_start: ${TABLE}.submitted_at ;;
  sql_end: ${TABLE}.completed_at ;;
}
```

---

## Migration from Tableau Notes

| Tableau Pattern | LookML Equivalent |
|---|---|
| `DATETRUNC([Month], [Order Date])` | `order_month` from `dimension_group` |
| `DATETRUNC([Year], [Order Date])` | `order_year` from `dimension_group` |
| `YEAR([Order Date])` | `order_year` from `dimension_group` |
| `MONTH([Order Date])` | `order_month_num` from `dimension_group` |
| `DATEDIFF('day', [Start], [End])` | `days_processing` from `type: duration` group |
| Date dimension used for filtering | `dimension_group` with relevant `timeframes` |
| Datetime used for display | `dimension_group` with `time` and `date` timeframes |

**Key insight:** Any Tableau date or datetime field should become a `dimension_group` in LookML. This is more maintainable and provides more analysis options automatically.
