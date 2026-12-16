const API_BASE_URL = "http://127.0.0.1:8000";

// export async function checkBackend() {
//     try {
//         const response = await fetch(`${API_BASE_URL}/health`);

//         if (!response.ok) {
//             throw new Error("Backend request failed");
//         }

//         return await response.json();

//     } catch (error) {
//         console.error("Backend connection error:", error);
//         throw error;
//     }
// }

// export async function getEmployees() {
//     const response = await fetch(`${API_BASE_URL}/employees`);

//     if (!response.ok) {
//         throw new Error("Failed to fetch employees");
//     }

//     return await response.json();
// }

export async function addEmployee(employee) {
    const response = await fetch(`${API_BASE_URL}/employees`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify(employee)
    });

    if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || "Failed to add employee");
    }

    return await response.json();
}

export async function getAttendance(attendanceDate = "") {
    const query = attendanceDate
        ? `?attendance_date=${encodeURIComponent(attendanceDate)}`
        : "";
    const response = await fetch(`${API_BASE_URL}/attendance${query}`);

    if (!response.ok) {
        throw new Error("Failed to fetch attendance");
    }

    return await response.json();
}

export async function getEmployees() {
    const response = await fetch(`${API_BASE_URL}/employees`);

    if (!response.ok) {
        throw new Error("Failed to fetch employees");
    }

    return await response.json();
}

export async function saveAttendance(attendance) {
    const response = await fetch(`${API_BASE_URL}/attendance`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify(attendance)
    });

    if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || "Failed to save attendance");
    }

    return await response.json();
}

export async function updateAttendance(attendanceId, attendance) {
    const response = await fetch(`${API_BASE_URL}/attendance/${attendanceId}`, {
        method: "PUT",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify(attendance)
    });

    if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || "Failed to update attendance");
    }

    return await response.json();
}
