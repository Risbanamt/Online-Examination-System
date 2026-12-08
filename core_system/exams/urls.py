from django.urls import path
from . import views

urlpatterns = [
    # Authentication
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # Student Portal
    path('', views.exam_list, name='exam_list'),
    path('<int:exam_id>/', views.exam_detail, name='exam_detail'),
    path('<int:exam_id>/take/', views.take_exam, name='take_exam'),

    # Module 1: Principal / Question Provider Dashboard
    path('principal/', views.principal_dashboard, name='principal_dashboard'),
    path('principal/exams/create/', views.exam_create, name='exam_create'),
    path('principal/exams/<int:exam_id>/edit/', views.exam_edit, name='exam_edit'),
    path('principal/exams/<int:exam_id>/delete/', views.exam_delete, name='exam_delete'),
    path('principal/exams/<int:exam_id>/questions/', views.exam_questions, name='exam_questions'),
    path('principal/questions/<int:question_id>/edit/', views.question_edit, name='question_edit'),
    path('principal/questions/<int:question_id>/delete/', views.question_delete, name='question_delete'),
    path('principal/exams/<int:exam_id>/attendees/', views.exam_attendees, name='exam_attendees'),
    path('principal/submissions/<int:submission_id>/evaluate/', views.evaluate_submission, name='evaluate_submission'),
]
