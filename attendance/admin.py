# attendance/admin.py
# This file configures how models appear and behave in Django Admin Panel.

from django.contrib import admin
from django.db.models import Count
from .models import Student, Teacher, Course, Attendance, Enrollment


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    """
    Admin configuration for Student model.
    Controls how students are displayed and managed in Django admin.
    """
    list_display = (
        'student_id',
        'user',
        'phone',
        'get_enrolled_courses',
        'attendance_percentage'
    )
    search_fields = (
        'student_id',
        'user__first_name',
        'user__last_name',
        'user__email'
    )
    list_filter = ('user__date_joined',)
    readonly_fields = ('attendance_percentage',)
    
    def get_enrolled_courses(self, obj):
        """
        Display all enrolled course codes for a student.
        """
        courses = obj.enrolled_courses
        if courses:
            return ", ".join([f"{course.course_code}" for course in courses])
        return "No courses"
    get_enrolled_courses.short_description = 'Enrolled Courses'
    
    def attendance_percentage(self, obj):
        """
        Display attendance percentage with % sign.
        """
        return f"{obj.attendance_percentage}%"
    attendance_percentage.short_description = 'Attendance %'


@admin.register(Teacher)
class TeacherAdmin(admin.ModelAdmin):
    """
    Admin configuration for Teacher model.
    Shows assigned courses and total students handled by teacher.
    """
    list_display = (
        'teacher_id',
        'user',
        'department',
        'get_assigned_courses',
        'total_students'
    )
    search_fields = (
        'teacher_id',
        'user__first_name',
        'user__last_name',
        'user__email',
        'department'
    )
    list_filter = ('department', 'user__date_joined')
    readonly_fields = ('total_students',)
    
    def get_assigned_courses(self, obj):
        """
        Display course codes assigned to the teacher.
        """
        courses = obj.assigned_courses
        if courses:
            return ", ".join([f"{course.course_code}" for course in courses])
        return "No courses"
    get_assigned_courses.short_description = 'Assigned Courses'
    
    def total_students(self, obj):
        """
        Display total number of students taught by this teacher.
        """
        return obj.total_students
    total_students.short_description = 'Total Students'


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    """
    Admin configuration for Course model.
    Displays enrollment and attendance statistics.
    """
    list_display = (
        'course_code',
        'course_name',
        'instructor',
        'schedule',
        'enrolled_students_count',
        'attendance_percentage'
    )
    search_fields = (
        'course_code',
        'course_name',
        'instructor__user__first_name',
        'instructor__user__last_name'
    )
    list_filter = ('instructor',)
    readonly_fields = ('enrolled_students_count', 'attendance_percentage')
    
    def enrolled_students_count(self, obj):
        """
        Display number of students enrolled in the course.
        """
        return obj.enrolled_students_count
    enrolled_students_count.short_description = 'Enrolled Students'
    
    def attendance_percentage(self, obj):
        """
        Display overall attendance percentage for the course.
        """
        return f"{obj.attendance_percentage}%"
    attendance_percentage.short_description = 'Attendance %'


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    """
    Admin configuration for Enrollment model.
    Shows which student is enrolled in which course.
    """
    list_display = ('student', 'course', 'enrollment_date')
    search_fields = (
        'student__student_id',
        'student__user__first_name',
        'student__user__last_name',
        'course__course_code',
        'course__course_name'
    )
    list_filter = ('enrollment_date', 'course')
    date_hierarchy = 'enrollment_date'


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    """
    Admin configuration for Attendance model.
    Allows viewing and filtering attendance records.
    """
    list_display = (
        'student',
        'course',
        'date',
        'status',
        'marked_by',
        'marked_at'
    )
    search_fields = (
        'student__student_id',
        'student__user__first_name',
        'student__user__last_name',
        'course__course_code',
        'course__course_name'
    )
    list_filter = ('status', 'date', 'course', 'marked_by')
    date_hierarchy = 'date'
    readonly_fields = ('marked_at',)
    
    def save_model(self, request, obj, form, change):
        """
        Automatically set marked_by when a new attendance record is created.
        """
        if not change:  # Only on creation
            obj.marked_by = request.user.teacher if hasattr(request.user, 'teacher') else None
        super().save_model(request, obj, form, change)
