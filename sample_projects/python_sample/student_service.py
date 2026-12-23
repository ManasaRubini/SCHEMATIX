"""Sample Python repository service for SchemaTix Phase 2 testing."""


class StudentRepository:
    def __init__(self, conn):
        self.conn = conn

    def get_student_profile(self, student_id: int):
        query = """
            SELECT s.student_id, s.student_name, s.email, d.department_name
            FROM students s
            JOIN departments d ON s.department_id = d.department_id
            WHERE s.student_id = %s
        """
        return self.conn.execute(query, (student_id,))

    def update_student_name(self, student_id: int, new_name: str):
        query = "UPDATE students SET student_name = %s WHERE student_id = %s"
        return self.conn.execute(query, (new_name, student_id))

    def delete_attendance_record(self, attendance_id: int):
        query = "DELETE FROM attendance WHERE attendance_id = %s"
        return self.conn.execute(query, (attendance_id,))

    def search_students_dynamic(self, filter_col: str, value: str):
        # Intentionally dynamic SQL to verify "uncertain / manual review" detection
        query = f"SELECT student_id, student_name FROM students WHERE {filter_col} = '{value}'"
        return self.conn.execute(query)
