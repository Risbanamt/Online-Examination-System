import io
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from .models import Choice, Exam, Question, StudentAnswer, Submission

User = get_user_model()


class Module1PrincipalTests(TestCase):
    def setUp(self):
        self.principal = User.objects.create_user(
            username='principal',
            password='password123',
            is_question_provider=True,
        )
        self.student = User.objects.create_user(
            username='student1',
            password='password123',
            is_student=True,
        )

    def test_student_cannot_access_principal_dashboard(self):
        self.client.login(username='student1', password='password123')
        resp = self.client.get(reverse('principal_dashboard'))
        self.assertEqual(resp.status_code, 302)

    def test_principal_crud_and_evaluation_flow(self):
        self.client.login(username='principal', password='password123')

        # 1. Create Exam
        resp = self.client.post(reverse('exam_create'), {
            'title': 'Science Quiz',
            'description': 'Basic Science',
            'duration_minutes': 20,
            'total_marks': 15,
        })
        exam = Exam.objects.get(title='Science Quiz')
        self.assertRedirects(resp, reverse('exam_questions', args=[exam.id]))

        # 2. Add MCQ Question
        self.client.post(reverse('exam_questions', args=[exam.id]), {
            'action': 'add_single',
            'text': 'Water formula?',
            'question_type': 'MCQ',
            'marks': 5,
            'choice_1': 'H2O',
            'choice_2': 'CO2',
            'correct_choice': '1',
        })
        mcq = Question.objects.get(exam=exam, question_type='MCQ')
        self.assertEqual(mcq.choices.count(), 2)

        # 3. Upload CSV Question (Descriptive)
        csv_content = "question,type,marks,option1,option2,option3,option4,correct\nExplain photosynthesis.,DESC,10,,,,,\n"
        csv_file = SimpleUploadedFile("questions.csv", csv_content.encode('utf-8'), content_type="text/csv")
        self.client.post(reverse('exam_questions', args=[exam.id]), {
            'action': 'upload_csv',
            'csv_file': csv_file,
        })
        desc = Question.objects.get(exam=exam, question_type='DESC')

        # 4. Edit Question
        self.client.post(reverse('question_edit', args=[desc.id]), {
            'text': 'Explain photosynthesis in detail.',
            'question_type': 'DESC',
            'marks': 10,
        })
        desc.refresh_from_db()
        self.assertEqual(desc.text, 'Explain photosynthesis in detail.')

        # 5. Student takes exam
        self.client.logout()
        self.client.login(username='student1', password='password123')
        correct_choice = mcq.choices.get(is_correct=True)
        self.client.post(reverse('take_exam', args=[exam.id]), {
            f'question_{mcq.id}': str(correct_choice.id),
            f'question_{desc.id}': 'Plants convert sunlight into energy.',
        })

        sub = Submission.objects.get(user=self.student, exam=exam)
        self.assertEqual(sub.score, 5)
        self.assertFalse(sub.is_evaluated)
        self.assertEqual(StudentAnswer.objects.filter(submission=sub).count(), 2)

        # 6. Principal evaluates submission
        self.client.logout()
        self.client.login(username='principal', password='password123')
        desc_ans = StudentAnswer.objects.get(submission=sub, question=desc)
        resp = self.client.post(reverse('evaluate_submission', args=[sub.id]), {
            f'marks_{desc_ans.id}': '8',
        })
        self.assertRedirects(resp, reverse('exam_attendees', args=[exam.id]))

        sub.refresh_from_db()
        self.assertEqual(sub.score, 13)
        self.assertTrue(sub.is_evaluated)

        # 7. Delete Question
        self.client.post(reverse('question_delete', args=[mcq.id]))
        self.assertFalse(Question.objects.filter(id=mcq.id).exists())
