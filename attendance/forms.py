# attendance/forms.py
# This file contains all Django forms used in the attendance app.
# Forms handle validation and interaction between HTML forms and models.

from django import forms
from django.contrib.auth.models import User
from django.db.models import Q
from .models import Student, Teacher, Course, Attendance, Enrollment


class StudentForm(forms.ModelForm):
    """
    Form for creating and updating Student records.
    This form also manages the related Django User object.
    """
    first_name = forms.CharField(max_length=100)
    last_name = forms.CharField(max_length=100)
    email = forms.EmailField()
    username = forms.CharField(max_length=100)
    password = forms.CharField(widget=forms.PasswordInput(), required=False)
    
    class Meta:
        # Only student-specific fields from Student model
        model = Student
        fields = ['student_id', 'phone']
    
    def __init__(self, *args, **kwargs):
        """
        Initialize the form.
        If updating an existing student, preload User data.
        """
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            # Editing an existing student
            self.fields['first_name'].initial = self.instance.user.first_name
            self.fields['last_name'].initial = self.instance.user.last_name
            self.fields['email'].initial = self.instance.user.email
            self.fields['username'].initial = self.instance.user.username
            self.fields['password'].required = False
        else:
            # Creating a new student
            self.fields['password'].required = True
    
    def save(self, commit=True):
        """
        Save Student and related User object.
        Creates a new User if student does not exist.
        """
        student = super().save(commit=False)
        if not student.pk:
            # Create new user for new student
            user = User.objects.create_user(
                username=self.cleaned_data['username'],
                email=self.cleaned_data['email'],
                password=self.cleaned_data['password'],
                first_name=self.cleaned_data['first_name'],
                last_name=self.cleaned_data['last_name']
            )
            student.user = user
        else:
            # Update existing user data
            user = student.user
            user.first_name = self.cleaned_data['first_name']
            user.last_name = self.cleaned_data['last_name']
            user.email = self.cleaned_data['email']
            user.username = self.cleaned_data['username']
            if self.cleaned_data['password']:
                user.set_password(self.cleaned_data['password'])
            user.save()
        
        if commit:
            student.save()
        return student


class TeacherForm(forms.ModelForm):
    """
    Form for creating and updating Teacher records.
    Also manages the related Django User object.
    """
    first_name = forms.CharField(max_length=100)
    last_name = forms.CharField(max_length=100)
    email = forms.EmailField()
    username = forms.CharField(max_length=100)
    password = forms.CharField(widget=forms.PasswordInput(), required=False)
    
    class Meta:
        model = Teacher
        fields = ['teacher_id', 'department']
    
    def __init__(self, *args, **kwargs):
        """
        Initialize the form.
        Pre-fill User data when editing a teacher.
        """
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields['first_name'].initial = self.instance.user.first_name
            self.fields['last_name'].initial = self.instance.user.last_name
            self.fields['email'].initial = self.instance.user.email
            self.fields['username'].initial = self.instance.user.username
            self.fields['password'].required = False
        else:
            self.fields['password'].required = True
    
    def save(self, commit=True):
        """
        Save Teacher and related User object.
        """
        teacher = super().save(commit=False)
        if not teacher.pk:
            # Create user for new teacher
            user = User.objects.create_user(
                username=self.cleaned_data['username'],
                email=self.cleaned_data['email'],
                password=self.cleaned_data['password'],
                first_name=self.cleaned_data['first_name'],
                last_name=self.cleaned_data['last_name']
            )
            teacher.user = user
        else:
            # Update existing teacher's user
            user = teacher.user
            user.first_name = self.cleaned_data['first_name']
            user.last_name = self.cleaned_data['last_name']
            user.email = self.cleaned_data['email']
            user.username = self.cleaned_data['username']
            if self.cleaned_data['password']:
                user.set_password(self.cleaned_data['password'])
            user.save()
        
        if commit:
            teacher.save()
        return teacher


class CourseForm(forms.ModelForm):
    """
    Form for creating and updating Course records.
    """
    class Meta:
        model = Course
        fields = ['course_code', 'course_name', 'instructor', 'schedule']
        widgets = {
            'schedule': forms.TextInput(attrs={'placeholder': 'e.g., Mon, Wed 9:00 AM'}),
        }
    
    def __init__(self, *args, **kwargs):
        """
        Initialize form and load all teachers into instructor dropdown.
        """
        super().__init__(*args, **kwargs)
        self.fields['instructor'].queryset = Teacher.objects.all()


class EnrollmentForm(forms.ModelForm):
    """
    Form for enrolling a student into a course.
    Prevents duplicate enrollments.
    """
    class Meta:
        model = Enrollment
        fields = ['student', 'course']
    
    def __init__(self, *args, **kwargs):
        """
        Filter students and courses to avoid duplicate enrollment.
        """
        super().__init__(*args, **kwargs)
        
        if 'course' in self.initial:
            course = self.initial['course']
            enrolled_students = Enrollment.objects.filter(
                course=course
            ).values_list('student_id', flat=True)
            self.fields['student'].queryset = Student.objects.exclude(
                id__in=enrolled_students
            )
        
        if 'student' in self.initial:
            student = self.initial['student']
            enrolled_courses = Enrollment.objects.filter(
                student=student
            ).values_list('course_id', flat=True)
            self.fields['course'].queryset = Course.objects.exclude(
                id__in=enrolled_courses
            )


class BulkAttendanceForm(forms.Form):
    """
    Form for marking attendance for multiple students at once.
    """
    course = forms.ModelChoiceField(queryset=Course.objects.all(), empty_label="Select Course")
    date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}))
    
    def __init__(self, *args, **kwargs):
        """
        Limit courses to the logged-in teacher if provided.
        """
        self.teacher = kwargs.pop('teacher', None)
        super().__init__(*args, **kwargs)
        
        if self.teacher:
            self.fields['course'].queryset = Course.objects.filter(
                instructor=self.teacher
            )


class AttendanceForm(forms.ModelForm):
    """
    Form for creating or updating a single attendance record.
    """
    class Meta:
        model = Attendance
        fields = ['student', 'course', 'date', 'status', 'marked_by']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}),
        }
    
    def __init__(self, *args, **kwargs):
        """
        Filter courses and students based on teacher and course selection.
        """
        self.teacher = kwargs.pop('teacher', None)
        super().__init__(*args, **kwargs)
        
        if self.teacher:
            self.fields['course'].queryset = Course.objects.filter(
                instructor=self.teacher
            )
        
        if 'course' in self.data:
            try:
                course_id = int(self.data.get('course'))
                self.fields['student'].queryset = Student.objects.filter(
                    enrollment__course_id=course_id
                )
            except (ValueError, TypeError):
                self.fields['student'].queryset = Student.objects.none()
        elif self.instance and self.instance.course:
            self.fields['student'].queryset = Student.objects.filter(
                enrollment__course=self.instance.course
            )
        else:
            self.fields['student'].queryset = Student.objects.none()
        
        # marked_by is set automatically in the view
        self.fields['marked_by'].widget = forms.HiddenInput()
    
    def clean(self):
        """
        Custom validation for enrollment and duplicate attendance.
        """
        cleaned_data = super().clean()
        student = cleaned_data.get('student')
        course = cleaned_data.get('course')
        date = cleaned_data.get('date')
        
        if student and course:
            if not Enrollment.objects.filter(student=student, course=course).exists():
                raise forms.ValidationError(
                    "Student is not enrolled in this course."
                )
        
        if student and course and date:
            existing_attendance = Attendance.objects.filter(
                student=student, course=course, date=date
            ).exclude(pk=self.instance.pk if self.instance.pk else None)
            if existing_attendance.exists():
                raise forms.ValidationError(
                    "Attendance for this student, course, and date already exists."
                )
        
        return cleaned_data


class ReportForm(forms.Form):
    """
    Form for selecting different types of attendance reports.
    """
    REPORT_TYPE_CHOICES = [
        ('monthly', 'Monthly Attendance Report'),
        ('course', 'Course-wise Report'),
        ('student', 'Student-wise Report'),
    ]
    
    report_type = forms.ChoiceField(choices=REPORT_TYPE_CHOICES)
    month = forms.ChoiceField(
        choices=[(i, i) for i in range(1, 13)],
        required=False
    )
    year = forms.ChoiceField(
        choices=[(i, i) for i in range(2020, 2031)],
        required=False
    )
    course = forms.ModelChoiceField(
        queryset=Course.objects.all(),
        required=False,
        empty_label="All Courses"
    )
    student = forms.ModelChoiceField(
        queryset=Student.objects.all(),
        required=False,
        empty_label="All Students"
    )
