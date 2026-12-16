import { useCallback, useEffect, useState } from "react";
import {
  addEmployee,
  getAttendance,
  getEmployees,
  saveAttendance,
  updateAttendance,
} from "./services/api";

function localDateValue(date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function localTimeValue(date) {
  const hours = String(date.getHours()).padStart(2, "0");
  const minutes = String(date.getMinutes()).padStart(2, "0");
  return `${hours}:${minutes}`;
}

function yesterdayDateValue() {
  const yesterday = new Date();
  yesterday.setDate(yesterday.getDate() - 1);
  return localDateValue(yesterday);
}

function createInitialAttendanceForm() {
  const now = new Date();
  const currentTime = localTimeValue(now);
  return {
    AttendanceDate: localDateValue(now),
    EmployeeId: "",
    PunchIn: currentTime,
    PunchOut: currentTime,
  };
}

function employeeCodeNumber(employeeCode) {
  const digits = String(employeeCode || "").match(/\d+/)?.[0];
  return digits ? Number(digits) : Number.POSITIVE_INFINITY;
}

function compareAttendanceRows(first, second) {
  const codeOrder =
    employeeCodeNumber(first.EmployeeCode) - employeeCodeNumber(second.EmployeeCode);
  return (
    codeOrder ||
    (first.EmployeeCode || "").localeCompare(second.EmployeeCode || "") ||
    (second.AttendanceDate || "").localeCompare(first.AttendanceDate || "") ||
    Number(second.AttendanceId) - Number(first.AttendanceId)
  );
}

function formatCurrency(value, fixedDecimals = false) {
  if (value === null || value === undefined || value === "" || value === "-") {
    return "-";
  }
  const amount = Number(value);
  if (!Number.isFinite(amount)) {
    return "-";
  }
  return `₹${fixedDecimals ? amount.toFixed(2) : value}`;
}

function App() {
  const [employees, setEmployees] = useState([]);
  const [attendanceRows, setAttendanceRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [attendanceError, setAttendanceError] = useState("");
  const [attendanceMessage, setAttendanceMessage] = useState("");
  const [savingAttendance, setSavingAttendance] = useState(false);
  const [editingAttendanceId, setEditingAttendanceId] = useState(null);
  const [employeeSearch, setEmployeeSearch] = useState("");
  const [attendanceDateFilter, setAttendanceDateFilter] =
    useState(yesterdayDateValue);
  const [departmentFilter, setDepartmentFilter] = useState("");

  const [form, setForm] = useState({
    FirstName: "",
    LastName: "",
    Department: "",
    Designation: "",
    MonthlySalary: "",
  });
  const [attendanceForm, setAttendanceForm] = useState(
    createInitialAttendanceForm,
  );

  const loadDashboard = useCallback(async () => {
    try {
      const [employeeData, attendanceData] = await Promise.all([
        getEmployees(),
        getAttendance(attendanceDateFilter),
      ]);
      setEmployees(employeeData);
      setAttendanceRows([...attendanceData].sort(compareAttendanceRows));
    } catch (err) {
      setError(err.message || "Unable to load dashboard data");
    } finally {
      setLoading(false);
    }
  }, [attendanceDateFilter]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  function handleChange(event) {
    const { name, value } = event.target;
    setForm((previousForm) => ({ ...previousForm, [name]: value }));
  }

  function handleAttendanceChange(event) {
    const { name, value } = event.target;
    setAttendanceForm((previousForm) => ({ ...previousForm, [name]: value }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setMessage("");

    try {
      await addEmployee({ ...form, MonthlySalary: Number(form.MonthlySalary) });
      setMessage("Employee added successfully");
      setForm({
        FirstName: "",
        LastName: "",
        Department: "",
        Designation: "",
        MonthlySalary: "",
      });
      await loadDashboard();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleAttendanceSubmit(event) {
    event.preventDefault();
    setAttendanceError("");
    setAttendanceMessage("");
    setSavingAttendance(true);

    try {
      const attendanceData = {
        ...attendanceForm,
        EmployeeId: Number(attendanceForm.EmployeeId),
      };
      if (editingAttendanceId !== null) {
        await updateAttendance(editingAttendanceId, attendanceData);
        setAttendanceMessage("Attendance updated successfully");
      } else {
        await saveAttendance(attendanceData);
        setAttendanceMessage("Attendance saved successfully");
      }
      setEditingAttendanceId(null);
      setAttendanceForm(createInitialAttendanceForm());
      await loadDashboard();
    } catch (err) {
      setAttendanceError(err.message);
    } finally {
      setSavingAttendance(false);
    }
  }

  function handleEditAttendance(row) {
    setAttendanceError("");
    setAttendanceMessage("");
    setEditingAttendanceId(row.AttendanceId);
    setAttendanceForm({
      AttendanceDate: row.AttendanceDate,
      EmployeeId: String(row.EmployeeId),
      PunchIn: row.PunchIn.slice(0, 5),
      PunchOut: row.PunchOut.slice(0, 5),
    });
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function handleCancelEdit() {
    setEditingAttendanceId(null);
    setAttendanceForm(createInitialAttendanceForm());
    setAttendanceError("");
    setAttendanceMessage("");
  }

  const departmentsByKey = new Map();
  attendanceRows.forEach((row) => {
    const displayName = (row.Department || "").trim();
    const key = displayName.toLocaleLowerCase();
    if (key && !departmentsByKey.has(key)) {
      departmentsByKey.set(key, { key, displayName });
    }
  });
  const departments = [...departmentsByKey.values()].sort((first, second) =>
    first.displayName.localeCompare(second.displayName),
  );
  const normalizedSearch = employeeSearch.trim().toLocaleLowerCase();
  const filteredAttendanceRows = attendanceRows.filter((row) => {
    const employeeName = `${row.FirstName || ""} ${row.LastName || ""}`
      .trim()
      .toLocaleLowerCase();
    const employeeCode = (row.EmployeeCode || "").toLocaleLowerCase();
    return (
      (!normalizedSearch ||
        employeeName.includes(normalizedSearch) ||
        employeeCode.includes(normalizedSearch)) &&
      (!departmentFilter ||
        (row.Department || "").trim().toLocaleLowerCase() === departmentFilter)
    );
  });

  return (
    <main className="dashboard">
      <h1>Salary Management Dashboard</h1>

      <section className="dashboard-section">
        <h2>Add Employee</h2>
        <form className="employee-form" onSubmit={handleSubmit}>
          <input
            name="FirstName"
            placeholder="First Name"
            value={form.FirstName}
            onChange={handleChange}
            required
          />
          <input
            name="LastName"
            placeholder="Last Name"
            value={form.LastName}
            onChange={handleChange}
          />
          <input
            name="Department"
            placeholder="Department"
            value={form.Department}
            onChange={handleChange}
          />
          <input
            name="Designation"
            placeholder="Designation"
            value={form.Designation}
            onChange={handleChange}
          />
          <input
            name="MonthlySalary"
            type="number"
            min="0"
            step="0.01"
            placeholder="Monthly Salary"
            value={form.MonthlySalary}
            onChange={handleChange}
            required
          />
          <button type="submit">Save Employee</button>
        </form>
        {message && (
          <p className="success-message" role="status">
            {message}
          </p>
        )}
        {error && (
          <p className="error-message" role="alert">
            {error}
          </p>
        )}
      </section>

      <section className="dashboard-section">
        <h2>{editingAttendanceId !== null ? "Edit Attendance" : "Daily Attendance Entry"}</h2>
        <form className="attendance-form" onSubmit={handleAttendanceSubmit}>
          <label>
            <span>Attendance Date</span>
            <input
              name="AttendanceDate"
              type="date"
              value={attendanceForm.AttendanceDate}
              onChange={handleAttendanceChange}
              required
            />
          </label>
          <label>
            <span>Employee</span>
            <select
              name="EmployeeId"
              value={attendanceForm.EmployeeId}
              onChange={handleAttendanceChange}
              required
            >
              <option value="">Select employee</option>
              {employees.map((employee) => (
                <option key={employee.EmployeeId} value={employee.EmployeeId}>
                  {employee.EmployeeCode} — {employee.FirstName}{" "}
                  {employee.LastName || ""}
                </option>
              ))}
            </select>
          </label>
          <label>
            <span>Punch In</span>
            <input
              name="PunchIn"
              type="time"
              value={attendanceForm.PunchIn}
              onChange={handleAttendanceChange}
              required
            />
          </label>
          <label>
            <span>Punch Out</span>
            <input
              name="PunchOut"
              type="time"
              value={attendanceForm.PunchOut}
              onChange={handleAttendanceChange}
              required
            />
          </label>
          <button
            type="submit"
            disabled={savingAttendance || employees.length === 0}
          >
            {savingAttendance
              ? editingAttendanceId !== null ? "Updating…" : "Saving…"
              : editingAttendanceId !== null ? "Update Attendance" : "Save Attendance"}
          </button>
          {editingAttendanceId !== null && (
            <button type="button" onClick={handleCancelEdit} disabled={savingAttendance}>
              Cancel Edit
            </button>
          )}
        </form>
        {employees.length === 0 && !loading && (
          <p className="helper-message">
            Add an employee before entering attendance.
          </p>
        )}
        {attendanceMessage && (
          <p className="success-message" role="status">
            {attendanceMessage}
          </p>
        )}
        {attendanceError && (
          <p className="error-message" role="alert">
            {attendanceError}
          </p>
        )}
      </section>

      <section className="dashboard-section attendance-details">
        <h2>Employee Attendance Details</h2>
        <div
          className="attendance-filters"
          role="search"
          aria-label="Filter attendance records"
        >
          <label>
            <span>Search by Name or Employee Code</span>
            <input
              type="search"
              aria-label="Search by employee name or code"
              placeholder="Search name or employee code"
              value={employeeSearch}
              onChange={(event) => setEmployeeSearch(event.target.value)}
            />
          </label>
          <label>
            <span>Attendance Date</span>
            <input
              type="date"
              aria-label="Filter by attendance date"
              value={attendanceDateFilter}
              onChange={(event) => setAttendanceDateFilter(event.target.value)}
            />
          </label>
          <label>
            <span>Department</span>
            <select
              aria-label="Filter by department"
              value={departmentFilter}
              onChange={(event) => setDepartmentFilter(event.target.value)}
            >
              <option value="">All departments</option>
              {departments.map((department) => (
                <option key={department.key} value={department.key}>
                  {department.displayName}
                </option>
              ))}
            </select>
          </label>
        </div>
        {loading ? (
          <p>Loading attendance records...</p>
        ) : attendanceRows.length === 0 ? (
          <p className="helper-message">
            No attendance records have been entered yet.
          </p>
        ) : filteredAttendanceRows.length === 0 ? (
          <p className="helper-message">
            No attendance records match these filters.
          </p>
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Attendance Date</th>
                  <th>Employee Code</th>
                  <th>Employee Name</th>
                  <th>Department</th>
                  <th>Monthly Salary</th>
                  <th>Punch In</th>
                  <th>Punch Out</th>
                  <th>Work In</th>
                  <th>Work Out</th>
                  <th>Log In</th>
                  <th>Log Out</th>
                  <th>Late Time</th>
                  <th>Late Deduction</th>
                  <th>OT Time</th>
                  <th>OT Credit</th>
                  <th>Daily Salary</th>
                  <th>Total Salary</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredAttendanceRows.map((row) => (
                  <tr
                    key={
                      row.AttendanceId ??
                      `employee-${row.EmployeeId}-no-attendance`
                    }
                  >
                    <td>{row.AttendanceDate || "-"}</td>
                    <td>{row.EmployeeCode}</td>
                    <td>
                      {row.FirstName} {row.LastName}
                    </td>
                    <td>{row.Department}</td>
                    <td>{formatCurrency(row.MonthlySalary)}</td>
                    <td>{row.PunchIn}</td>
                    <td>{row.PunchOut}</td>
                    <td>{row.WorkIn}</td>
                    <td>{row.WorkOut}</td>
                    <td>{row.LogIn}</td>
                    <td>{row.LogOut}</td>
                    <td>{row.LateTime}</td>
                    <td>{formatCurrency(row.LateDeduction)}</td>
                    <td>{row.OTTime}</td>
                    <td>{formatCurrency(row.OTCredit)}</td>
                    <td>{formatCurrency(row.DailySalary, true)}</td>
                    <td>{formatCurrency(row.TotalSalary)}</td>
                    <td>
                      {row.AttendanceId !== null ? (
                        <button type="button" onClick={() => handleEditAttendance(row)}>
                          Edit
                        </button>
                      ) : "-"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </main>
  );
}

export default App;
