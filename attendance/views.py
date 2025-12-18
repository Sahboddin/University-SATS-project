from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Count, Q, ExpressionWrapper, F, FloatField
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from .models import Student, Teacher, Course, Attendance, Enrollment
from .forms import (
    StudentForm, TeacherForm, CourseForm, 
    EnrollmentForm, BulkAttendanceForm, ReportForm
)
from datetime import date, timedelta


# ------------------------------------------------------------------
# NOTE: This file is the original runtime code with only comments/docstrings
# added. I intentionally did NOT change any logic, imports, function
# signatures, or decorators so nothing should affect the running project.
# I have added a brief comment above each view describing purpose,
# inputs, outputs and a couple of small recommendations where appropriate.
# ------------------------------------------------------------------

@login_required
def dashboard(request):
    """
    Dashboard view

    Purpose:
        - Render the main dashboard with totals (students, courses, teachers),
          today's attendance percentage, weekly attendance data for a small
          chart, recent attendance records and top performing students.

    Inputs:
        - request: Django HttpRequest (user must be authenticated via decorator)

    Outputs:
        - Renders 'attendance/dashboard.html' with context that includes:
            total_students, total_courses, total_teachers,
            today_attendance_percentage, weekly_data, recent_attendances,
            top_students

    Side-effects:
        - None (read-only queries)

    Notes:
        - Uses date.today() for the 'today' reference (left as-is so behavior
          matches the running project).
        - The top_students annotation filters attendance_count__gt=0 before
          calculating percentage which prevents division-by-zero in this view.
    """
    total_students = Student.objects.count()
    total_courses = Course.objects.count()
    total_teachers = Teacher.objects.count()
    
    # Today's attendance
    today = date.today()
    today_attendances = Attendance.objects.filter(date=today)
    total_attendance_records = today_attendances.count()
    if total_attendance_records > 0:
        present_count = today_attendances.filter(status='P').count()
        today_attendance_percentage = (present_count / total_attendance_records) * 100
    else:
        today_attendance_percentage = 0
    
    # Get weekly attendance data for chart
    weekly_data = []
    for i in range(4, -1, -1):
        day = today - timedelta(days=i)
        attendances = Attendance.objects.filter(date=day)
        total = attendances.count()
        if total > 0:
            present = attendances.filter(status='P').count()
            percentage = (present / total) * 100
        else:
            percentage = 0
        weekly_data.append({
            'day': day.strftime('%a'),
            'percentage': percentage
        })
    
    # Get recent attendance records
    recent_attendances = Attendance.objects.select_related('student', 'course').order_by('-marked_at')[:5]
    
    # Get top performing students - FIX: Rename the annotation to avoid conflict
    top_students = Student.objects.annotate(
        attendance_count=Count('attendance'),
        present_count=Count('attendance', filter=Q(attendance__status='P'))
    ).filter(attendance_count__gt=0).annotate(
        calculated_attendance_percentage=ExpressionWrapper(  # Renamed to avoid conflict
            F('present_count') * 100.0 / F('attendance_count'),
            output_field=FloatField()
        )
    ).order_by('-calculated_attendance_percentage')[:5]  # Use the renamed field
    
    context = {
        'total_students': total_students,
        'total_courses': total_courses,
        'total_teachers': total_teachers,
        'today_attendance_percentage': today_attendance_percentage,
        'weekly_data': weekly_data,
        'recent_attendances': recent_attendances,
        'top_students': top_students,
    }
    return render(request, 'attendance/dashboard.html', context)


# Keep only the essential views - remove enrollment management and detail views
@login_required
def courses(request):
    """
    Courses list and create handler

    Purpose:
        - Show a list of courses and handle creation when POSTed a CourseForm.

    Inputs:
        - request: HttpRequest (authenticated via decorator)

    Outputs:
        - Renders 'attendance/courses.html' with 'courses' queryset and 'form'

    Side-effects:
        - Creates a Course on valid POST and redirects back to the courses list.

    Notes:
        - The view annotates student_count=Count('enrollment'). If you want
          unique student counts per course use distinct on the student field.
    """
    if request.method == 'POST':
        form = CourseForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Course created successfully.')
            return redirect('attendance:courses')
    else:
        form = CourseForm()
    
    courses = Course.objects.all().annotate(
        student_count=Count('enrollment')
    )
    context = {'courses': courses, 'form': form}
    return render(request, 'attendance/courses.html', context)


@login_required
def course_create(request):
    """
    Course creation page (separate form page)

    Purpose:
        - Render a dedicated form page to add a course and process POST to create it.

    Notes:
        - This overlaps with the POST handling in `courses` which also creates
          a course. Both are left in place since removing either would change
          routes/behavior — comments only.
    """
    if request.method == 'POST':
        form = CourseForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Course created successfully.')
            return redirect('attendance:courses')
    else:
        form = CourseForm()
    
    context = {'form': form, 'title': 'Add Course'}
    return render(request, 'attendance/course_form.html', context)


@login_required
def course_update(request, pk):
    """
    Update an existing course

    Inputs:
        - request, pk of Course
    Outputs:
        - Renders course_form.html and updates Course on valid POST

    Notes:
        - Uses get_object_or_404 to fail-fast when course doesn't exist.
        - No permission checks beyond login are enforced here (left as-is).
    """
    course = get_object_or_404(Course, pk=pk)
    if request.method == 'POST':
        form = CourseForm(request.POST, instance=course)
        if form.is_valid():
            form.save()
            messages.success(request, 'Course updated successfully.')
            return redirect('attendance:courses')
    else:
        form = CourseForm(instance=course)
    
    context = {'form': form, 'course': course, 'title': 'Update Course'}
    return render(request, 'attendance/course_form.html', context)


@login_required
def course_delete(request, pk):
    """
    Delete a course after confirmation

    Purpose:
        - Confirm and delete a course when POSTed.

    Notes:
        - Removing a course may cascade to enrollments and attendance records
          depending on your models; that behavior is preserved and not changed.
    """
    course = get_object_or_404(Course, pk=pk)
    if request.method == 'POST':
        course.delete()
        messages.success(request, 'Course deleted successfully.')
        return redirect('attendance:courses')
    context = {'course': course}
    return render(request, 'attendance/course_confirm_delete.html', context)


# attendance/views.py (attendance function)

@login_required
def attendance(request):
    """
    Bulk attendance view

    Purpose:
        - Display a bulk attendance form (BulkAttendanceForm) and record
          attendance for enrolled students when POSTed.

    Inputs:
        - request (authenticated). If request.user has a related Teacher object
          it is used as the 'marked_by' field when saving Attendance.

    Outputs:
        - Renders 'attendance/attendance.html' containing counts and the form.

    Side-effects:
        - Creates or updates Attendance objects based on POST data.

    Notes:
        - The implementation reads dynamic status fields from request.POST
          using the pattern 'status_<student.id>'. Keep this in sync with the
          template naming.
    """
    teacher = None
    if hasattr(request.user, 'teacher'):
        teacher = request.user.teacher
    
    if request.method == 'POST':
        form = BulkAttendanceForm(request.POST, teacher=teacher)
        if form.is_valid():
            course = form.cleaned_data['course']
            attendance_date = form.cleaned_data['date']  # Changed variable name
            
            enrolled_students = Student.objects.filter(enrollment__course=course)
            
            for student in enrolled_students:
                status_key = f'status_{student.id}'
                if status_key in request.POST:
                    Attendance.objects.update_or_create(
                        student=student,
                        course=course,
                        date=attendance_date,  # Use the renamed variable
                        defaults={
                            'status': request.POST[status_key],
                            'marked_by': teacher
                        }
                    )
            
            messages.success(request, 'Attendance saved successfully.')
            return redirect('attendance:attendance')
    else:
        form = BulkAttendanceForm(teacher=teacher)
    
    today = date.today()  # This uses the imported date function
    today_attendances = Attendance.objects.filter(date=today)
    if teacher:
        today_attendances = today_attendances.filter(course__instructor=teacher)
    
    present_count = today_attendances.filter(status='P').count()
    absent_count = today_attendances.filter(status='A').count()
    late_count = today_attendances.filter(status='L').count()
    total_count = today_attendances.count()
    
    context = {
        'form': form,
        'present_count': present_count,
        'absent_count': absent_count,
        'late_count': late_count,
        'total_count': total_count,
        'teacher': teacher
    }
    return render(request, 'attendance/attendance.html', context)


@require_http_methods(["GET"])
def students_by_course(request, course_id):
    """
    AJAX endpoint: list students for a given course (first occurrence)

    Purpose:
        - Return JSON with students enrolled in the requested course.

    Inputs:
        - request (GET), course_id path parameter

    Outputs:
        - JsonResponse({'students': [...]}) on success
        - JsonResponse({'error': ...}, status=403/404) on error

    Notes:
        - This function is duplicated later in the file. The later definition
          will override this one at runtime. Both are left in place here to
          avoid changing runtime behavior; consider removing one copy when
          you are ready to refactor.
        - No @login_required decorator is present in the original; the view
          performs a manual authorization check. I did not add the decorator
          to avoid changing behavior.
    """
    try:
        course = Course.objects.get(id=course_id)
        if not (request.user.is_staff or 
                (hasattr(request.user, 'teacher') and course.instructor == request.user.teacher)):
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        students = Student.objects.filter(enrollment__course=course)
        student_list = []
        for student in students:
            student_list.append({
                'id': student.id,
                'student_id': student.student_id,
                'name': f"{student.user.first_name} {student.user.last_name}"
            })
        return JsonResponse({'students': student_list})
    except Course.DoesNotExist:
        return JsonResponse({'error': 'Course not found'}, status=404)


@require_http_methods(["POST"])
def save_attendance(request):
    """
    AJAX endpoint: save attendance for multiple students

    Purpose:
        - Accept POST data containing 'course', 'date' and dynamic status
          fields like 'status_<student_id>' and create/update Attendance
          records accordingly.

    Inputs:
        - request.POST with keys: 'course', 'date', and 'status_{id}' pairs.

    Outputs:
        - JsonResponse({'success': True}) on success, or a JSON error.

    Notes:
        - The view parses date with date.fromisoformat and returns an error
          when the date format is invalid.
        - The view performs an authorization check (staff or course instructor).
        - This function is duplicated later as well; the later copy will
          overwrite the earlier one at runtime. Both copies are retained in
          this file to preserve identical runtime behavior.
    """
    try:
        data = request.POST
        course_id = data.get('course')
        date_str = data.get('date')
        
        # Convert string to date object
        try:
            attendance_date = date.fromisoformat(date_str)
        except ValueError:
            return JsonResponse({'success': False, 'error': 'Invalid date format'})
        
        course = Course.objects.get(id=course_id)
        
        if not (request.user.is_staff or 
                (hasattr(request.user, 'teacher') and course.instructor == request.user.teacher)):
            return JsonResponse({'success': False, 'error': 'Unauthorized'}, status=403)
        
        teacher = request.user.teacher if hasattr(request.user, 'teacher') else None
        
        # Fix: Change 'student_' to 'status_' to match the form field names
        for key, value in data.items():
            if key.startswith('status_'):  # This was 'student_' before
                student_id = key.split('_')[1]
                student = Student.objects.get(id=student_id)
                
                if not Enrollment.objects.filter(student=student, course=course).exists():
                    continue
                
                attendance, created = Attendance.objects.get_or_create(
                    student=student,
                    course=course,
                    date=attendance_date,
                    defaults={
                        'status': value,
                        'marked_by': teacher
                    }
                )
                
                if not created:
                    attendance.status = value
                    attendance.marked_by = teacher
                    attendance.save()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


# attendance/views.py (reports function)

@login_required
def reports(request):
    """
    Reports view

    Purpose:
        - Generate monthly, student, and course reports based on GET params
          submitted via ReportForm.

    Inputs:
        - request (authenticated). Query parameters accepted by ReportForm.

    Outputs:
        - Renders 'attendance/reports.html' with form and report data.

    Notes:
        - This view delegates heavy lifting to model methods like
          Attendance.get_monthly_report() and Attendance.get_student_performance().
    """
    form = ReportForm(request.GET or None)
    monthly_report = None
    student_performance = None
    course_report = None
    
    if form.is_valid():
        report_type = form.cleaned_data.get('report_type')
        month = form.cleaned_data.get('month')
        year = form.cleaned_data.get('year')
        course = form.cleaned_data.get('course')
        
        if report_type == 'monthly' or not report_type:
            if not year:
                year = date.today().year
            if not month:
                month = date.today().month
            monthly_report = Attendance.get_monthly_report(year, month)
        
        if report_type == 'student' or not report_type:
            student_performance = Attendance.get_student_performance()
        
        if report_type == 'course' or course:
            if course:
                course_report = {
                    'course': course,
                    'attendance_percentage': course.attendance_percentage,
                    'enrolled_students': course.enrolled_students_count
                }
            else:
                course_report = []
                for c in Course.objects.all():
                    course_report.append({
                        'course': c,
                        'attendance_percentage': c.attendance_percentage,
                        'enrolled_students': c.enrolled_students_count
                    })
    else:
        # Default reports
        monthly_report = Attendance.get_monthly_report()
        student_performance = Attendance.get_student_performance()
    
    context = {
        'form': form,
        'monthly_report': monthly_report,
        'student_performance': student_performance,
        'course_report': course_report,
    }
    return render(request, 'attendance/reports.html', context)


@login_required
def students(request):
    """
    Student list and create handler

    Purpose:
        - List students with annotations (attendance_count, present_count,
          enrollment_count) and handle creation via StudentForm POST.

    Notes:
        - The calculated_attendance_percentage expression divides by
          attendance_count; this view keeps the existing behavior and does
        not alter or filter zero-attendance students, matching the running
        project. If you need to avoid division-by-zero, consider adding a
        filter or a conditional expression (left as a future improvement).
    """
    if request.method == 'POST':
        form = StudentForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Student created successfully.')
            return redirect('attendance:students')
    else:
        form = StudentForm()
    
    # Fix: Count distinct courses instead of enrollment records
    students = Student.objects.annotate(
        attendance_count=Count('attendance'),
        present_count=Count('attendance', filter=Q(attendance__status='P')),
        enrollment_count=Count('enrollment__course', distinct=True)  # Count distinct courses
    ).annotate(
        calculated_attendance_percentage=ExpressionWrapper(
            F('present_count') * 100.0 / F('attendance_count'),
            output_field=FloatField()
        )
    )
    
    query = request.GET.get('q')
    if query:
        students = students.filter(
            Q(student_id__icontains=query) |
            Q(user__first_name__icontains=query) |
            Q(user__last_name__icontains=query) |
            Q(user__email__icontains=query)
        )
    
    context = {'students': students, 'form': form}
    return render(request, 'attendance/students.html', context)


@login_required
def student_detail(request, pk):
    """
    Student detail

    Purpose:
        - Show student profile and last 10 attendance records sorted by date.

    Notes:
        - Uses get_object_or_404 for safety. No changes applied to behavior.
    """
    student = get_object_or_404(Student, pk=pk)
    # Get attendance records for this student
    attendances = Attendance.objects.filter(student=student).order_by('-date')[:10]  # Last 10 records
    
    context = {
        'student': student,
        'attendances': attendances,
    }
    return render(request, 'attendance/student_detail.html', context)


@login_required
def student_create(request):
    """
    Create a new student

    Purpose:
        - Render and process StudentForm to create a new Student.
    """
    if request.method == 'POST':
        form = StudentForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Student created successfully.')
            return redirect('attendance:students')
    else:
        form = StudentForm()
    
    context = {'form': form, 'title': 'Add Student'}
    return render(request, 'attendance/student_form.html', context)


@login_required
def student_update(request, pk):
    """
    Update an existing student
    """
    student = get_object_or_404(Student, pk=pk)
    if request.method == 'POST':
        form = StudentForm(request.POST, instance=student)
        if form.is_valid():
            form.save()
            messages.success(request, 'Student updated successfully.')
            return redirect('attendance:students')
    else:
        form = StudentForm(instance=student)
    
    context = {'form': form, 'student': student, 'title': 'Update Student'}
    return render(request, 'attendance/student_form.html', context)


@login_required
def student_delete(request, pk):
    """
    Delete a student and their related user account

    Notes:
        - This view deletes both the Student instance and the linked User.
          That behavior is preserved exactly as in the original file.
    """
    student = get_object_or_404(Student, pk=pk)
    if request.method == 'POST':
        user = student.user
        student.delete()
        user.delete()
        messages.success(request, 'Student deleted successfully.')
        return redirect('attendance:students')
    context = {'student': student}
    return render(request, 'attendance/student_confirm_delete.html', context)


@login_required
def teachers(request):
    """
    Teachers list and create handler

    Purpose:
        - List teachers with an annotated course_count and allow creation via POST.
    """
    if request.method == 'POST':
        form = TeacherForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Teacher created successfully.')
            return redirect('attendance:teachers')
    else:
        form = TeacherForm()
    
    teachers = Teacher.objects.all().annotate(
        course_count=Count('courses')
    )
    query = request.GET.get('q')
    if query:
        teachers = teachers.filter(
            Q(teacher_id__icontains=query) |
            Q(user__first_name__icontains=query) |
            Q(user__last_name__icontains=query) |
            Q(user__email__icontains=query) |
            Q(department__icontains=query)
        )
    
    context = {'teachers': teachers, 'form': form}
    return render(request, 'attendance/teachers.html', context)


@login_required
def teacher_create(request):
    """
    Create a teacher
    """
    if request.method == 'POST':
        form = TeacherForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Teacher created successfully.')
            return redirect('attendance:teachers')
    else:
        form = TeacherForm()
    
    context = {'form': form, 'title': 'Add Teacher'}
    return render(request, 'attendance/teacher_form.html', context)


@login_required
def teacher_update(request, pk):
    """
    Update a teacher
    """
    teacher = get_object_or_404(Teacher, pk=pk)
    if request.method == 'POST':
        form = TeacherForm(request.POST, instance=teacher)
        if form.is_valid():
            form.save()
            messages.success(request, 'Teacher updated successfully.')
            return redirect('attendance:teachers')
    else:
        form = TeacherForm(instance=teacher)
    
    context = {'form': form, 'teacher': teacher, 'title': 'Update Teacher'}
    return render(request, 'attendance/teacher_form.html', context)


@login_required
def teacher_delete(request, pk):
    """
    Delete a teacher and their related user

    Notes:
        - This deletes both teacher and linked user, preserved from original.
    """
    teacher = get_object_or_404(Teacher, pk=pk)
    if request.method == 'POST':
        user = teacher.user
        teacher.delete()
        user.delete()
        messages.success(request, 'Teacher deleted successfully.')
        return redirect('attendance:teachers')
    context = {'teacher': teacher}
    return render(request, 'attendance/teacher_confirm_delete.html', context)


@require_http_methods(["GET"])
def students_by_course(request, course_id):
    """
    AJAX endpoint: list students for a given course (second occurrence)

    Purpose:
        - Return JSON with students enrolled in the requested course.

    Notes:
        - This is a duplicate of the earlier students_by_course definition.
          The later definition overwrites the earlier one at runtime. Both
          copies are intentionally left in place to avoid changing runtime
          behavior. If you plan to refactor, remove one copy and keep the
          version you prefer.
    """
    try:
        course = Course.objects.get(id=course_id)
        
        # Check if user is authorized to view this course
        if not (request.user.is_staff or 
                (hasattr(request.user, 'teacher') and course.instructor == request.user.teacher)):
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        students = Student.objects.filter(enrollment__course=course)
        student_list = []
        for student in students:
            student_list.append({
                'id': student.id,
                'student_id': student.student_id,
                'name': f"{student.user.first_name} {student.user.last_name}"
            })
        return JsonResponse({'students': student_list})
    except Course.DoesNotExist:
        return JsonResponse({'error': 'Course not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)
    
    
@require_http_methods(["POST"])
def save_attendance(request):
    """
    AJAX endpoint: save attendance (second occurrence)

    Purpose:
        - Accept POSTed attendance form data and create/update Attendance
          records.

    Notes:
        - Duplicate of earlier save_attendance definition; the later one
          overrides the earlier one at runtime. Kept unchanged aside from
          comments so project behavior remains identical.
    """
    try:
        data = request.POST
        course_id = data.get('course')
        date_str = data.get('date')
        
        # Convert string to date object
        try:
            attendance_date = date.fromisoformat(date_str)
        except ValueError:
            return JsonResponse({'success': False, 'error': 'Invalid date format'})
        
        course = Course.objects.get(id=course_id)
        
        # Check if user is authorized
        if not (request.user.is_staff or 
                (hasattr(request.user, 'teacher') and course.instructor == request.user.teacher)):
            return JsonResponse({'success': False, 'error': 'Unauthorized'}, status=403)
        
        teacher = request.user.teacher if hasattr(request.user, 'teacher') else None
        
        # Process attendance data
        for key, value in data.items():
            if key.startswith('status_'):
                student_id = key.split('_')[1]
                student = Student.objects.get(id=student_id)
                
                # Check if student is enrolled in the course
                if not Enrollment.objects.filter(student=student, course=course).exists():
                    continue
                
                # Create or update attendance record
                attendance, created = Attendance.objects.get_or_create(
                    student=student,
                    course=course,
                    date=attendance_date,
                    defaults={
                        'status': value,
                        'marked_by': teacher
                    }
                )
                
                if not created:
                    attendance.status = value
                    attendance.marked_by = teacher
                    attendance.save()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})
