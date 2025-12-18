# attendance/models.py (complete fixed version)

from django.db import models
from django.contrib.auth.models import User
from django.db.models import Count, Avg
from django.db.models import F, ExpressionWrapper, FloatField
from datetime import date

class Student(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    student_id = models.CharField(max_length=20, unique=True)
    phone = models.CharField(max_length=15, blank=True, null=True)
    
    def __str__(self):
        return f"{self.user.first_name} {self.user.last_name} ({self.student_id})"
    
    @property
    def enrolled_courses(self):
        return [enrollment.course for enrollment in self.enrollment_set.all()]
    
    @property
    def attendance_percentage(self):
        attendances = Attendance.objects.filter(student=self)
        total = attendances.count()
        if total > 0:
            present = attendances.filter(status='P').count()
            return round((present / total) * 100, 2)
        return 0

class Teacher(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    teacher_id = models.CharField(max_length=20, unique=True)
    department = models.CharField(max_length=100, blank=True, null=True)
    
    def __str__(self):
        return f"{self.user.first_name} {self.user.last_name} ({self.teacher_id})"
    
    @property
    def assigned_courses(self):
        return Course.objects.filter(instructor=self)
    
    @property
    def total_students(self):
        enrollments = Enrollment.objects.filter(course__instructor=self)
        return enrollments.values('student').distinct().count()

class Course(models.Model):
    course_code = models.CharField(max_length=20, unique=True)
    course_name = models.CharField(max_length=100)
    instructor = models.ForeignKey(Teacher, on_delete=models.SET_NULL, null=True, related_name='courses')
    schedule = models.CharField(max_length=100, blank=True, null=True)
    
    def __str__(self):
        return f"{self.course_code} - {self.course_name}"
    
    @property
    def enrolled_students(self):
        return [enrollment.student for enrollment in self.enrollment_set.all()]
    
    @property
    def enrolled_students_count(self):
        return self.enrollment_set.count()
    
    @property
    def attendance_percentage(self):
        attendances = Attendance.objects.filter(course=self)
        total = attendances.count()
        if total > 0:
            present = attendances.filter(status='P').count()
            return round((present / total) * 100, 2)
        return 0

class Enrollment(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    course = models.ForeignKey(Course, on_delete=models.CASCADE)
    enrollment_date = models.DateField(auto_now_add=True)
    
    class Meta:
        unique_together = ('student', 'course')
    
    def __str__(self):
        return f"{self.student} enrolled in {self.course}"

class Attendance(models.Model):
    STATUS_CHOICES = [
        ('P', 'Present'),
        ('A', 'Absent'),
        ('L', 'Late'),
    ]
    
    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    course = models.ForeignKey(Course, on_delete=models.CASCADE)
    date = models.DateField()
    status = models.CharField(max_length=1, choices=STATUS_CHOICES)
    marked_by = models.ForeignKey(Teacher, on_delete=models.SET_NULL, null=True, blank=True)
    marked_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ('student', 'course', 'date')
        ordering = ['-date']
    
    def __str__(self):
        return f"{self.student} - {self.course} - {self.date} - {self.get_status_display()}"
    
    @classmethod
    def get_monthly_report(cls, year=None, month=None):
        from datetime import date as date_func  # Rename imported date to avoid conflict
        
        if year is None:
            year = date_func.today().year
        if month is None:
            month = date_func.today().month
        
        attendances = cls.objects.filter(date__year=year, date__month=month)
        total_records = attendances.count()
        
        if total_records > 0:
            present_count = attendances.filter(status='P').count()
            attendance_percentage = round((present_count / total_records) * 100, 2)
        else:
            attendance_percentage = 0
            present_count = 0
        
        return {
            'total_records': total_records,
            'attendance_percentage': attendance_percentage,
            'present_count': present_count,
            'absent_count': attendances.filter(status='A').count(),
            'late_count': attendances.filter(status='L').count(),
        }
    
    @classmethod
    def get_student_performance(cls):
        students = Student.objects.all()
        performance = {
            'excellent': 0,  # 90-100%
            'good': 0,      # 75-89%
            'average': 0,   # 60-74%
            'poor': 0       # <60%
        }
        
        for student in students:
            percentage = student.attendance_percentage
            if percentage >= 90:
                performance['excellent'] += 1
            elif percentage >= 75:
                performance['good'] += 1
            elif percentage >= 60:
                performance['average'] += 1
            else:
                performance['poor'] += 1
        
        return performance