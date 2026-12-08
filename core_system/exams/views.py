import csv
import io
from functools import wraps

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render

from .models import Choice, Exam, Question, StudentAnswer, Submission


def is_principal_or_provider(user):
    return user.is_authenticated and (
        user.is_superuser or user.is_staff or user.is_question_provider
    )


def principal_required(view_func):
    """Restrict access to school principals (staff/superuser) and question providers."""
    @wraps(view_func)
    @login_required
    def _wrapped(request, *args, **kwargs):
        if not is_principal_or_provider(request.user):
            messages.error(request, "You do not have permission to access the Principal Dashboard.")
            return redirect('exam_list')
        return view_func(request, *args, **kwargs)
    return _wrapped


def login_view(request):
    if request.user.is_authenticated:
        if is_principal_or_provider(request.user):
            return redirect('principal_dashboard')
        return redirect('exam_list')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            next_url = request.GET.get('next')
            if next_url:
                return redirect(next_url)
            if is_principal_or_provider(user):
                return redirect('principal_dashboard')
            return redirect('exam_list')
        messages.error(request, "Invalid username or password.")

    return render(request, 'exams/login.html')


def logout_view(request):
    logout(request)
    messages.success(request, "You have been logged out.")
    return redirect('login')


def exam_list(request):
    exams = Exam.objects.all().order_by('-created_at')
    return render(request, 'exams/exam_list.html', {'exams': exams})


def exam_detail(request, exam_id):
    exam = get_object_or_404(Exam, id=exam_id)
    return render(request, 'exams/exam_detail.html', {'exam': exam})


@login_required
def take_exam(request, exam_id):
    exam = get_object_or_404(Exam, id=exam_id)

    if Submission.objects.filter(user=request.user, exam=exam, is_completed=True).exists():
        return render(request, 'exams/already_submitted.html', {'exam': exam})

    questions = exam.questions.prefetch_related('choices').all()

    if request.method == 'POST':
        score = 0
        has_descriptive = False

        submission = Submission.objects.create(
            user=request.user,
            exam=exam,
            score=0,
            is_completed=True,
            is_evaluated=False,
        )

        for q in questions:
            if q.question_type == 'MCQ':
                selected_choice_id = request.POST.get(f'question_{q.id}')
                selected_choice = None
                marks_awarded = 0
                if selected_choice_id:
                    try:
                        selected_choice = Choice.objects.get(id=selected_choice_id, question=q)
                        if selected_choice.is_correct:
                            marks_awarded = q.marks
                            score += q.marks
                    except Choice.DoesNotExist:
                        pass
                StudentAnswer.objects.create(
                    submission=submission,
                    question=q,
                    selected_choice=selected_choice,
                    marks_awarded=marks_awarded,
                    is_evaluated=True,
                )
            else:
                has_descriptive = True
                answer_text = request.POST.get(f'question_{q.id}', '').strip()
                StudentAnswer.objects.create(
                    submission=submission,
                    question=q,
                    descriptive_answer=answer_text,
                    marks_awarded=0,
                    is_evaluated=False,
                )

        submission.score = score
        submission.is_evaluated = not has_descriptive
        submission.save()

        messages.success(request, f"Exam '{exam.title}' submitted successfully!")
        return redirect('exam_list')

    return render(request, 'exams/take_exam.html', {
        'exam': exam,
        'questions': questions,
    })


# ==========================================
# MODULE 1: PRINCIPAL / QUESTION PROVIDER
# ==========================================

@principal_required
def principal_dashboard(request):
    exams = Exam.objects.annotate(
        question_count=Count('questions', distinct=True),
        submission_count=Count('submissions', distinct=True),
    ).order_by('-created_at')

    total_exams = exams.count()
    total_questions = Question.objects.count()
    total_submissions = Submission.objects.filter(is_completed=True).count()
    pending_evaluations = Submission.objects.filter(is_completed=True, is_evaluated=False).count()

    recent_submissions = (
        Submission.objects.filter(is_completed=True)
        .select_related('user', 'exam')
        .order_by('-submitted_at')[:10]
    )

    return render(request, 'exams/principal_dashboard.html', {
        'exams': exams,
        'total_exams': total_exams,
        'total_questions': total_questions,
        'total_submissions': total_submissions,
        'pending_evaluations': pending_evaluations,
        'recent_submissions': recent_submissions,
    })


@principal_required
def exam_create(request):
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        description = request.POST.get('description', '').strip()
        duration = request.POST.get('duration_minutes', '30')
        total_marks = request.POST.get('total_marks', '100')

        if not title:
            messages.error(request, "Exam title is required.")
        else:
            try:
                exam = Exam.objects.create(
                    title=title,
                    description=description,
                    duration_minutes=max(1, int(duration)),
                    total_marks=max(1, int(total_marks)),
                )
                messages.success(request, f"Exam '{exam.title}' created. Now add your questions!")
                return redirect('exam_questions', exam_id=exam.id)
            except ValueError:
                messages.error(request, "Duration and Total Marks must be valid numbers.")

    return render(request, 'exams/exam_form.html', {'mode': 'Create'})


@principal_required
def exam_edit(request, exam_id):
    exam = get_object_or_404(Exam, id=exam_id)
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        description = request.POST.get('description', '').strip()
        duration = request.POST.get('duration_minutes', str(exam.duration_minutes))
        total_marks = request.POST.get('total_marks', str(exam.total_marks))

        if not title:
            messages.error(request, "Exam title is required.")
        else:
            try:
                exam.title = title
                exam.description = description
                exam.duration_minutes = max(1, int(duration))
                exam.total_marks = max(1, int(total_marks))
                exam.save()
                messages.success(request, f"Exam '{exam.title}' updated.")
                return redirect('principal_dashboard')
            except ValueError:
                messages.error(request, "Duration and Total Marks must be valid numbers.")

    return render(request, 'exams/exam_form.html', {'mode': 'Edit', 'exam': exam})


@principal_required
def exam_delete(request, exam_id):
    exam = get_object_or_404(Exam, id=exam_id)
    if request.method == 'POST':
        title = exam.title
        exam.delete()
        messages.success(request, f"Exam '{title}' deleted.")
    return redirect('principal_dashboard')


def _save_mcq_choices(question, post_data):
    """Create Choice records for an MCQ question from form POST data."""
    correct_idx = post_data.get('correct_choice', '1')
    for idx in range(1, 5):
        choice_text = post_data.get(f'choice_{idx}', '').strip()
        if choice_text:
            Choice.objects.create(
                question=question,
                text=choice_text,
                is_correct=(str(idx) == correct_idx),
            )


@principal_required
def exam_questions(request, exam_id):
    exam = get_object_or_404(Exam, id=exam_id)

    if request.method == 'POST':
        action = request.POST.get('action', 'add_single')

        if action == 'upload_csv':
            csv_file = request.FILES.get('csv_file')
            if not csv_file:
                messages.error(request, "Please select a CSV file to upload.")
            else:
                try:
                    decoded = csv_file.read().decode('utf-8-sig')
                    reader = csv.DictReader(io.StringIO(decoded))
                    added = 0
                    for row in reader:
                        q_text = (row.get('question') or '').strip()
                        q_type = (row.get('type') or 'MCQ').strip().upper()
                        if not q_text or q_type not in ('MCQ', 'DESC'):
                            continue
                        try:
                            q_marks = max(1, int(row.get('marks') or 1))
                        except ValueError:
                            q_marks = 1

                        question = Question.objects.create(
                            exam=exam,
                            text=q_text,
                            question_type=q_type,
                            marks=q_marks,
                        )
                        if q_type == 'MCQ':
                            correct_opt = (row.get('correct') or '1').strip()
                            for i in range(1, 5):
                                opt_text = (row.get(f'option{i}') or '').strip()
                                if opt_text:
                                    Choice.objects.create(
                                        question=question,
                                        text=opt_text,
                                        is_correct=(str(i) == correct_opt),
                                    )
                        added += 1
                    messages.success(request, f"Successfully imported {added} question(s) from CSV.")
                except Exception as exc:
                    messages.error(request, f"Failed to parse CSV: {exc}")
            return redirect('exam_questions', exam_id=exam.id)

        # Single question creation
        q_text = request.POST.get('text', '').strip()
        q_type = request.POST.get('question_type', 'MCQ')
        marks = request.POST.get('marks', '1')

        if not q_text:
            messages.error(request, "Question text cannot be empty.")
        else:
            try:
                q_marks = max(1, int(marks))
            except ValueError:
                q_marks = 1

            question = Question.objects.create(
                exam=exam,
                text=q_text,
                question_type=q_type if q_type in ('MCQ', 'DESC') else 'MCQ',
                marks=q_marks,
            )
            if question.question_type == 'MCQ':
                _save_mcq_choices(question, request.POST)
            messages.success(request, "Question added successfully.")
            return redirect('exam_questions', exam_id=exam.id)

    questions = exam.questions.prefetch_related('choices').all()
    return render(request, 'exams/exam_questions.html', {
        'exam': exam,
        'questions': questions,
    })


@principal_required
def question_edit(request, question_id):
    question = get_object_or_404(Question, id=question_id)
    exam = question.exam
    existing_choices = list(question.choices.all())

    if request.method == 'POST':
        q_text = request.POST.get('text', '').strip()
        q_type = request.POST.get('question_type', question.question_type)
        marks = request.POST.get('marks', str(question.marks))

        if not q_text:
            messages.error(request, "Question text cannot be empty.")
        else:
            try:
                question.marks = max(1, int(marks))
            except ValueError:
                pass
            question.text = q_text
            question.question_type = q_type if q_type in ('MCQ', 'DESC') else 'MCQ'
            question.save()

            question.choices.all().delete()
            if question.question_type == 'MCQ':
                _save_mcq_choices(question, request.POST)

            messages.success(request, "Question updated successfully.")
            return redirect('exam_questions', exam_id=exam.id)

    # Pad up to 4 slots for the edit form
    choice_slots = []
    for idx in range(4):
        if idx < len(existing_choices):
            choice_slots.append({
                'index': idx + 1,
                'text': existing_choices[idx].text,
                'is_correct': existing_choices[idx].is_correct,
            })
        else:
            choice_slots.append({
                'index': idx + 1,
                'text': '',
                'is_correct': False,
            })

    return render(request, 'exams/question_edit.html', {
        'exam': exam,
        'question': question,
        'choice_slots': choice_slots,
    })


@principal_required
def question_delete(request, question_id):
    question = get_object_or_404(Question, id=question_id)
    exam_id = question.exam.id
    if request.method == 'POST':
        question.delete()
        messages.success(request, "Question deleted.")
    return redirect('exam_questions', exam_id=exam_id)


@principal_required
def exam_attendees(request, exam_id):
    exam = get_object_or_404(Exam, id=exam_id)
    submissions = (
        Submission.objects.filter(exam=exam, is_completed=True)
        .select_related('user')
        .order_by('-submitted_at')
    )
    return render(request, 'exams/exam_attendees.html', {
        'exam': exam,
        'submissions': submissions,
    })


@principal_required
def evaluate_submission(request, submission_id):
    submission = get_object_or_404(
        Submission.objects.select_related('user', 'exam'),
        id=submission_id,
    )
    answers = submission.answers.select_related('question', 'selected_choice').prefetch_related(
        'question__choices'
    ).all()

    if request.method == 'POST':
        total_score = 0
        for ans in answers:
            if ans.question.question_type == 'MCQ':
                total_score += ans.marks_awarded
            else:
                raw_marks = request.POST.get(f'marks_{ans.id}', '0')
                try:
                    awarded = int(raw_marks)
                except ValueError:
                    awarded = 0
                awarded = max(0, min(awarded, ans.question.marks))
                ans.marks_awarded = awarded
                ans.is_evaluated = True
                ans.save()
                total_score += awarded

        submission.score = total_score
        submission.is_evaluated = True
        submission.save()

        messages.success(
            request,
            f"Evaluation saved for {submission.user.username}. Total Score: {total_score}/{submission.exam.total_marks}",
        )
        return redirect('exam_attendees', exam_id=submission.exam.id)

    return render(request, 'exams/evaluate_submission.html', {
        'submission': submission,
        'answers': answers,
    })
