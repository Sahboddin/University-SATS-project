# attendance/urls.py
# This file defines all URL routes for the attendance app.

from django.urls import path
from . import views

# App namespace for URL reversing
app_name = 'attendance'

urlpatterns = [
    # =======================
    # Dashboard
    # =======================
    # Main dashboard page
    path('', views.dashboard, name='dashboard'),
    
    # =======================
    # Course Management
    # =======================
    # View all courses
    path('courses/', views.courses, name='courses'),
    
    # Create a new course
    path('courses/create/', views.course_create, name='course_create'),
    
    # Update an existing course using primary key
    path('courses/update/<int:pk>/', views.course_update, name='course_update'),
    
    # Delete a course using primary key
    path('courses/delete/<int:pk>/', views.course_delete, name='course_delete'),
    
    # =======================
    # Attendance Management
    # =======================
    # Attendance main page
    path('attendance/', views.attendance, name='attendance'),
    
    # API endpoint to fetch students by selected course (used in AJAX)
    path(
        'api/students-by-course/<int:course_id>/',
        views.students_by_course,
        name='students_by_course'
    ),
    
    # Save attendance records
    path('save-attendance/', views.save_attendance, name='save_attendance'),
    
    # =======================
    # Reports
    # =======================
    # Attendance reports page
    path('reports/', views.reports, name='reports'),
    
    # =======================
    # Student Management
    # =======================
    # View all students
    path('students/', views.students, name='students'),
    
    # View details of a single student
    path('students/<int:pk>/', views.student_detail, name='student_detail'),
    
    # Create a new student
    path('students/create/', views.student_create, name='student_create'),
    
    # Update student information
    path('students/update/<int:pk>/', views.student_update, name='student_update'),
    
    # Delete a student
    path('students/delete/<int:pk>/', views.student_delete, name='student_delete'),
    
    # =======================
    # Teacher Management
    # =======================
    # View all teachers
    path('teachers/', views.teachers, name='teachers'),
    
    # Create a new teacher
    path('teachers/create/', views.teacher_create, name='teacher_create'),
    
    # Update teacher information
    path('teachers/update/<int:pk>/', views.teacher_update, name='teacher_update'),
    
    # Delete a teacher
    path('teachers/delete/<int:pk>/', views.teacher_delete, name='teacher_delete'),
]
