import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core_system.settings')
django.setup()

from exams.models import Exam, Question, Choice

def populate():
    # Create Exam
    exam, created = Exam.objects.get_or_create(
        title="Sample Python Exam",
        defaults={
            'description': "This is a sample exam to test the interface. Please answer all questions carefully.",
            'duration_minutes': 5,
            'total_marks': 10
        }
    )
    
    if created:
        print("Created Exam:", exam.title)
        
        # Question 1 (MCQ)
        q1 = Question.objects.create(
            exam=exam,
            text="What is the output of print(2 ** 3)?",
            question_type='MCQ',
            marks=5
        )
        Choice.objects.create(question=q1, text="6", is_correct=False)
        Choice.objects.create(question=q1, text="8", is_correct=True)
        Choice.objects.create(question=q1, text="9", is_correct=False)
        
        # Question 2 (Descriptive)
        q2 = Question.objects.create(
            exam=exam,
            text="Explain the difference between a list and a tuple in Python.",
            question_type='DESC',
            marks=5
        )
        print("Added questions to the exam.")
    else:
        print("Sample exam already exists.")

if __name__ == '__main__':
    populate()
