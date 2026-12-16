# %%
from calendar import monthrange
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP


MONEY_QUANTUM = Decimal("0.01")


def calculate_daily_salary(
    monthly_salary,
    attendance_date: date,
    late_deduction=0,
    ot_credit=0,
) -> Decimal:
    days_in_month = monthrange(attendance_date.year, attendance_date.month)[1]
    gross_daily_salary = (Decimal(str(monthly_salary)) / days_in_month).quantize(
        MONEY_QUANTUM,
        rounding=ROUND_HALF_UP,
    )
    return calculate_daily_net_salary(
        gross_daily_salary,
        late_deduction,
        ot_credit,
    )


def calculate_daily_net_salary(daily_salary, late_deduction, ot_credit) -> Decimal:
    return (
        Decimal(str(daily_salary))
        - Decimal(str(late_deduction))
        + Decimal(str(ot_credit))
    ).quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)


def calculate_monthly_to_date_totals(attendance_records):
    totals = defaultdict(Decimal)
    seen_attendance_days = set()

    for record in attendance_records:
        attendance_date = record["AttendanceDate"]
        employee_id = record["EmployeeId"]
        attendance_day = (employee_id, attendance_date)
        if attendance_day in seen_attendance_days:
            continue
        seen_attendance_days.add(attendance_day)

        month_key = (employee_id, attendance_date.year, attendance_date.month)
        # DailySalary is already net; do not apply deductions or OT a second time.
        totals[month_key] += Decimal(str(record["DailySalary"])).quantize(
            MONEY_QUANTUM,
            rounding=ROUND_HALF_UP,
        )

    return {
        key: total.quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)
        for key, total in totals.items()
    }


# Round punch time to nearest 30 minutes
def round_to_nearest_30_minutes(time_value):
    actual_time = datetime.strptime(time_value, "%H:%M:%S")

    total_seconds = (
        actual_time.hour * 3600
        + actual_time.minute * 60
        + actual_time.second
    )

    interval = 30 * 60

    remainder = total_seconds % interval
    print(remainder)

    if remainder <= 900:
        rounded_seconds = total_seconds - remainder
    else:
        rounded_seconds = total_seconds + (interval - remainder)

    hours, remaining_seconds = divmod(rounded_seconds, 3600)
    minutes, seconds = divmod(remaining_seconds, 60)

    rounded_time = f"{hours:02d}:{minutes:02d}:{seconds:02d}"

    print(rounded_time)
    return rounded_time


# Calculate LogIn and LogOut
def calculate_log_times(punch_in, punch_out):
    log_in = round_to_nearest_30_minutes(punch_in)
    log_out = round_to_nearest_30_minutes(punch_out)

    return {
        "LogIn": log_in,
        "LogOut": log_out
    }


# Calculate Late Time
def calculate_late_time(log_in, work_in):
    log_in_time = datetime.strptime(log_in, "%H:%M:%S")
    work_in_time = datetime.strptime(work_in, "%H:%M:%S")

    late_difference = log_in_time - work_in_time

    if late_difference.total_seconds() <= 0:
        late_time = timedelta(0)
    else:
        late_time = late_difference

    print(late_time)
    return late_time

# Calculate Late Deduction
def calculate_late_deduction(monthly_salary, late_time):

    monthly_working_hours = 240

    hourly_salary = monthly_salary / monthly_working_hours

    late_hours = late_time.total_seconds() / 3600

    late_deduction = late_hours * hourly_salary

    print("Hourly Salary:", hourly_salary)
    print("Late Hours:", late_hours)
    print("Late Deduction:", late_deduction)

    return round(late_deduction, 2)

# Calculate OT Time
def calculate_ot_time(log_out, work_out):
    log_out_time = datetime.strptime(log_out, "%H:%M:%S")
    work_out_time = datetime.strptime(work_out, "%H:%M:%S")

    ot_difference = log_out_time - work_out_time

    if ot_difference.total_seconds() <= 0:
        ot_time = timedelta(0)
    else:
        ot_time = ot_difference

    print(ot_time)
    return ot_time

# Calculate OT Credit
def calculate_ot_credit(monthly_salary, ot_time):
    monthly_working_hours = 240
    ot_multiplier = 1.5

    hourly_salary = monthly_salary / monthly_working_hours

    ot_hours = ot_time.total_seconds() / 3600

    ot_credit = ot_hours * hourly_salary * ot_multiplier

    print("Hourly Salary:", hourly_salary)
    print("OT Hours:", ot_hours)
    print("OT Multiplier:", ot_multiplier)
    print("OT Credit:", ot_credit)

    return round(ot_credit, 2)

# %%
