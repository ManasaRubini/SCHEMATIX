package com.schematix.sample;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public class EnrollmentRepository {
    private final Connection connection;

    public EnrollmentRepository(Connection connection) {
        this.connection = connection;
    }

    public ResultSet findEnrollmentsByStudent(int studentId) throws SQLException {
        String sql = "SELECT e.enrollment_id, s.student_name, c.course_code, e.grade "
                   + "FROM enrollments e "
                   + "JOIN students s ON e.student_id = s.student_id "
                   + "JOIN courses c ON e.course_id = c.course_id "
                   + "WHERE e.student_id = ?";
        PreparedStatement ps = connection.prepareStatement(sql);
        ps.setInt(1, studentId);
        return ps.executeQuery();
    }

    public int recordAttendance(int enrollmentId, String status) throws SQLException {
        String sql = "INSERT INTO attendance (enrollment_id, attendance_date, status) VALUES (?, CURRENT_DATE, ?)";
        PreparedStatement ps = connection.prepareStatement(sql);
        ps.setInt(1, enrollmentId);
        ps.setString(2, status);
        return ps.executeUpdate();
    }
}
