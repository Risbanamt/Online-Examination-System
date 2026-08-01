from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from .models import Exam, Question, Choice, Submission

def exam_list(request):
    exams = Exam.objects.all().order_by('-created_at')
    return render(request, 'exams/exam_list.html', {'exams': exams})

def exam_detail(request, exam_id):
    exam = get_object_or_404(Exam, id=exam_id)
    return render(request, 'exams/exam_detail.html', {'exam': exam})

@login_required
def take_exam(request, exam_id):
    exam = get_object_or_404(Exam, id=exam_id)
    
    # Simple check if already submitted
    if Submission.objects.filter(user=request.user, exam=exam, is_completed=True).exists():
        return render(request, 'exams/already_submitted.html', {'exam': exam})

    if request.method == 'POST':
        score = 0
        questions = exam.questions.all()
        for q in questions:
            if q.question_type == 'MCQ':
                selected_choice_id = request.POST.get(f'question_{q.id}')
                if selected_choice_id:
                    try:
                        choice = Choice.objects.get(id=selected_choice_id)
                        if choice.is_correct:
                            score += q.marks
                    except Choice.DoesNotExist:
                        pass
        
        # Save submission
        Submission.objects.create(
            user=request.user,
            exam=exam,
            score=score,
            is_completed=True
        )
        return redirect('exam_list') # Redirect to results later

    questions = exam.questions.prefetch_related('choices').all()
    return render(request, 'exams/take_exam.html', {
        'exam': exam,
        'questions': questions
    })
