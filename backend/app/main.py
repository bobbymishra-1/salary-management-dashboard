from datetime import date, datetime, time

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.attendance_rules import (
    calculate_daily_salary,
    calculate_late_deduction,
    calculate_late_time,
    calculate_log_times,
    calculate_monthly_to_date_totals,
    calculate_ot_credit,
    calculate_ot_time,
)
from app.database import engine


# Preserve the existing employee work schedules while storing actual punches in SQL.
WORK_SCHEDULES = {
    "EMP001": ("09:00 AM", "05:00 PM"),
    "EMP002": ("10:00 AM", "06:00 PM"),
    "EMP003": ("02:00 PM", "06:00 PM"),
    "EMP004": ("09:00 AM", "05:00 PM"),
    "EMP005": ("09:00 AM", "05:00 PM"),
    "EMP006": ("09:00 AM", "05:00 PM"),
    "EMP007": ("10:00 AM", "06:00 PM"),
}
DEFAULT_WORK_SCHEDULE = ("10:00 AM", "06:00 PM")


class EmployeeCreate(BaseModel):
    FirstName: str
    LastName: str | None = None
    Department: str | None = None
    Designation: str | None = None
    MonthlySalary: float = Field(ge=0)


class AttendanceCreate(BaseModel):
    EmployeeId: int
    AttendanceDate: date
    PunchIn: time
    PunchOut: time


app = FastAPI(
    title="Salary Management API",
    description="Backend API for Salary Management Dashboard",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    # Vite can use either hostname and may select another port when 5173 is busy.
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def ensure_attendance_table(connection):
    connection.execute(text("""
        IF OBJECT_ID(N'dbo.Attendance', N'U') IS NULL
        BEGIN
            CREATE TABLE dbo.Attendance (
                AttendanceId INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
                EmployeeId INT NOT NULL,
                AttendanceDate DATE NOT NULL,
                PunchIn TIME(0) NOT NULL,
                PunchOut TIME(0) NOT NULL,
                CONSTRAINT FK_Attendance_Employees FOREIGN KEY (EmployeeId)
                    REFERENCES dbo.Employees(EmployeeId),
                CONSTRAINT UQ_Attendance_Employee_Date UNIQUE (EmployeeId, AttendanceDate)
            );
        END
    """))
    connection.execute(text("""
        IF NOT EXISTS (
            SELECT 1 FROM sys.indexes
            WHERE name = N'UQ_Attendance_Employee_Date'
              AND object_id = OBJECT_ID(N'dbo.Attendance')
        )
        CREATE UNIQUE INDEX UQ_Attendance_Employee_Date
            ON dbo.Attendance (EmployeeId, AttendanceDate);
    """))


@app.post("/employees")
def create_employee(employee: EmployeeCreate):
    query = text("""
        INSERT INTO Employees
        (FirstName, LastName, Department, Designation, MonthlySalary)
        OUTPUT INSERTED.EmployeeId
        VALUES
        (:FirstName, :LastName, :Department, :Designation, :MonthlySalary)
    """)

    try:
        with engine.begin() as connection:
            employee_id = connection.execute(query, employee.model_dump()).scalar_one()
            employee_code = f"EMP{employee_id:03d}"
            connection.execute(
                text("UPDATE Employees SET EmployeeCode = :code WHERE EmployeeId = :employee_id"),
                {"code": employee_code, "employee_id": employee_id},
            )
        return {
            "message": "Employee created successfully",
            "EmployeeId": employee_id,
            "EmployeeCode": employee_code,
        }
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.get("/employees")
def get_employees():
    with engine.connect() as connection:
        result = connection.execute(text("""
            SELECT EmployeeId, EmployeeCode, FirstName, LastName
            FROM Employees
            WHERE IsActive = 1
            ORDER BY FirstName, LastName
        """))
        return [dict(row) for row in result.mappings().all()]


@app.post("/attendance", status_code=201)
def create_attendance(attendance: AttendanceCreate):
    try:
        with engine.begin() as connection:
            ensure_attendance_table(connection)
            employee_exists = connection.execute(
                text("SELECT 1 FROM Employees WHERE EmployeeId = :employee_id AND IsActive = 1"),
                {"employee_id": attendance.EmployeeId},
            ).scalar_one_or_none()
            if employee_exists is None:
                raise HTTPException(status_code=404, detail="Active employee not found")

            duplicate = connection.execute(text("""
                SELECT 1 FROM dbo.Attendance
                WHERE EmployeeId = :employee_id AND AttendanceDate = :attendance_date
            """), {
                "employee_id": attendance.EmployeeId,
                "attendance_date": attendance.AttendanceDate,
            }).scalar_one_or_none()
            if duplicate:
                raise HTTPException(status_code=409, detail="Attendance is already recorded for this employee and date")

            connection.execute(text("""
                INSERT INTO dbo.Attendance (EmployeeId, AttendanceDate, PunchIn, PunchOut)
                VALUES (:employee_id, :attendance_date, :punch_in, :punch_out)
            """), {
                "employee_id": attendance.EmployeeId,
                "attendance_date": attendance.AttendanceDate,
                "punch_in": attendance.PunchIn,
                "punch_out": attendance.PunchOut,
            })
        return {"message": "Attendance saved successfully"}
    except HTTPException:
        raise
    except Exception as error:
        # The unique database constraint also protects against concurrent duplicate requests.
        if "UQ_Attendance_Employee_Date" in str(error) or "2627" in str(error) or "2601" in str(error):
            raise HTTPException(status_code=409, detail="Attendance is already recorded for this employee and date")
        raise HTTPException(status_code=400, detail=str(error))


@app.put("/attendance/{attendance_id}")
def update_attendance(attendance_id: int, attendance: AttendanceCreate):
    try:
        with engine.begin() as connection:
            ensure_attendance_table(connection)
            current = connection.execute(text("""
                SELECT AttendanceId
                FROM dbo.Attendance
                WHERE AttendanceId = :attendance_id
            """), {"attendance_id": attendance_id}).scalar_one_or_none()
            if current is None:
                raise HTTPException(status_code=404, detail="Attendance record not found")

            employee_exists = connection.execute(
                text("SELECT 1 FROM Employees WHERE EmployeeId = :employee_id AND IsActive = 1"),
                {"employee_id": attendance.EmployeeId},
            ).scalar_one_or_none()
            if employee_exists is None:
                raise HTTPException(status_code=404, detail="Active employee not found")

            duplicate = connection.execute(text("""
                SELECT 1 FROM dbo.Attendance
                WHERE EmployeeId = :employee_id
                  AND AttendanceDate = :attendance_date
                  AND AttendanceId <> :attendance_id
            """), {
                "employee_id": attendance.EmployeeId,
                "attendance_date": attendance.AttendanceDate,
                "attendance_id": attendance_id,
            }).scalar_one_or_none()
            if duplicate:
                raise HTTPException(status_code=409, detail="Attendance is already recorded for this employee and date")

            connection.execute(text("""
                UPDATE dbo.Attendance
                SET EmployeeId = :employee_id,
                    AttendanceDate = :attendance_date,
                    PunchIn = :punch_in,
                    PunchOut = :punch_out
                WHERE AttendanceId = :attendance_id
            """), {
                "employee_id": attendance.EmployeeId,
                "attendance_date": attendance.AttendanceDate,
                "punch_in": attendance.PunchIn,
                "punch_out": attendance.PunchOut,
                "attendance_id": attendance_id,
            })
        return {"message": "Attendance updated successfully"}
    except HTTPException:
        raise
    except Exception as error:
        if "UQ_Attendance_Employee_Date" in str(error) or "2627" in str(error) or "2601" in str(error):
            raise HTTPException(status_code=409, detail="Attendance is already recorded for this employee and date")
        raise HTTPException(status_code=400, detail=str(error))


def format_sql_time(value):
    if isinstance(value, time):
        return value.strftime("%H:%M:%S")
    return str(value)


@app.get("/attendance")
def get_attendance(attendance_date: date | None = Query(default=None)):
    with engine.begin() as connection:
        ensure_attendance_table(connection)
        employees = connection.execute(text("""
            SELECT EmployeeId, EmployeeCode, FirstName, LastName,
                   Department, MonthlySalary
            FROM dbo.Employees
            WHERE IsActive = 1
            ORDER BY TRY_CONVERT(int, SUBSTRING(EmployeeCode, 4, LEN(EmployeeCode))),
                     EmployeeCode
        """)).mappings().all()
        saved_attendance_rows = connection.execute(text("""
            SELECT a.AttendanceId, a.EmployeeId, a.AttendanceDate,
                   a.PunchIn, a.PunchOut,
                   e.EmployeeCode, e.FirstName, e.LastName, e.Department,
                   e.MonthlySalary
            FROM dbo.Attendance AS a
            INNER JOIN dbo.Employees AS e ON e.EmployeeId = a.EmployeeId
            WHERE e.IsActive = 1
            ORDER BY a.AttendanceDate DESC, e.FirstName, e.LastName
        """)).mappings().all()

    attendance_records = []
    for row in saved_attendance_rows:
        punch_in = format_sql_time(row["PunchIn"])
        punch_out = format_sql_time(row["PunchOut"])
        work_in, work_out = WORK_SCHEDULES.get(row["EmployeeCode"], DEFAULT_WORK_SCHEDULE)

        calculated_times = calculate_log_times(punch_in, punch_out)
        work_in_24hr = datetime.strptime(work_in, "%I:%M %p").strftime("%H:%M:%S")
        late_time = calculate_late_time(calculated_times["LogIn"], work_in_24hr)
        late_deduction = calculate_late_deduction(float(row["MonthlySalary"]), late_time, row["AttendanceDate"])
        work_out_24hr = datetime.strptime(work_out, "%I:%M %p").strftime("%H:%M:%S")
        ot_time = calculate_ot_time(calculated_times["LogOut"], work_out_24hr)
        ot_credit = calculate_ot_credit(float(row["MonthlySalary"]), ot_time, row["AttendanceDate"])

        daily_salary = calculate_daily_salary(
            row["MonthlySalary"],
            row["AttendanceDate"],
            late_deduction,
            ot_credit,
        )
        attendance_records.append({
            "AttendanceId": row["AttendanceId"],
            "AttendanceDate": row["AttendanceDate"],
            "EmployeeId": row["EmployeeId"],
            "EmployeeCode": row["EmployeeCode"],
            "FirstName": row["FirstName"],
            "LastName": row["LastName"],
            "Department": row["Department"],
            "MonthlySalary": float(row["MonthlySalary"]),
            "DailySalary": daily_salary,
            "PunchIn": punch_in,
            "PunchOut": punch_out,
            "WorkIn": work_in,
            "WorkOut": work_out,
            **calculated_times,
            "LateTime": str(late_time).zfill(8),
            "LateDeduction": late_deduction,
            "OTTime": str(ot_time).zfill(8),
            "OTCredit": ot_credit,
        })

    monthly_totals = calculate_monthly_to_date_totals(attendance_records)
    attendance_by_employee = {}
    for record in attendance_records:
        record_date = record["AttendanceDate"]
        month_key = (record["EmployeeId"], record_date.year, record_date.month)
        record["AttendanceDate"] = record_date.isoformat()
        record["DailySalary"] = float(record["DailySalary"])
        record["TotalSalary"] = float(monthly_totals[month_key])
        attendance_by_employee.setdefault(record["EmployeeId"], []).append(record)

    result = []
    for employee in employees:
        employee_records = attendance_by_employee.get(employee["EmployeeId"], [])
        if attendance_date is not None:
            selected_date = attendance_date.isoformat()
            employee_records = [
                record for record in employee_records
                if record["AttendanceDate"] == selected_date
            ]

        if employee_records:
            result.extend(employee_records)
            continue

        # This is a response-only placeholder, not a stored attendance record.
        work_in, work_out = WORK_SCHEDULES.get(
            employee["EmployeeCode"],
            DEFAULT_WORK_SCHEDULE,
        )
        result.append({
            "AttendanceId": None,
            "AttendanceDate": attendance_date.isoformat() if attendance_date is not None else None,
            "EmployeeId": employee["EmployeeId"],
            "EmployeeCode": employee["EmployeeCode"],
            "FirstName": employee["FirstName"],
            "LastName": employee["LastName"],
            "Department": employee["Department"],
            "MonthlySalary": (
                float(employee["MonthlySalary"])
                if employee["MonthlySalary"] is not None else None
            ),
            "PunchIn": "-",
            "PunchOut": "-",
            "WorkIn": work_in,
            "WorkOut": work_out,
            "LogIn": "-",
            "LogOut": "-",
            "LateTime": "-",
            "LateDeduction": "-",
            "OTTime": "-",
            "OTCredit": "-",
            "DailySalary": "-",
            "TotalSalary": "-",
        })

    return result
