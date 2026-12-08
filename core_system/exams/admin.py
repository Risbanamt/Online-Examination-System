from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, Exam, Question, Choice, Submission, StudentAnswer

class CustomUserAdmin(UserAdmin):
    model = User
    list_display = ['username', 'email', 'is_student', 'is_question_provider', 'is_staff']
    fieldsets = UserAdmin.fieldsets + (
        ('Role Configuration', {'fields': ('is_student', 'is_question_provider')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Role Configuration', {'fields': ('is_student', 'is_question_provider')}),
    )

class ChoiceInline(admin.TabularInline):
    model = Choice
    extra = 4

class QuestionAdmin(admin.ModelAdmin):
    inlines = [ChoiceInline]
    list_display = ('text', 'exam', 'question_type', 'marks')
    list_filter = ('exam', 'question_type')

class ExamAdmin(admin.ModelAdmin):
    list_display = ('title', 'duration_minutes', 'total_marks', 'created_at')

class SubmissionAdmin(admin.ModelAdmin):
    list_display = ('user', 'exam', 'score', 'is_completed', 'is_evaluated', 'submitted_at')
    list_filter = ('exam', 'is_completed', 'is_evaluated')

admin.site.register(User, CustomUserAdmin)
admin.site.register(Exam, ExamAdmin)
admin.site.register(Question, QuestionAdmin)
admin.site.register(Choice)
admin.site.register(Submission, SubmissionAdmin)
admin.site.register(StudentAnswer)
