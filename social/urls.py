from django.urls import path

from . import views

app_name = 'social'

urlpatterns = [
    path('', views.PostListView.as_view(), name='post_list'),
    path('images/encrypt/', views.encrypt_image, name='encrypt_image'),
    path('images/decrypt/', views.decrypt_image, name='decrypt_image'),
    path('posts/create/', views.PostCreateView.as_view(), name='post_create'),
    path('posts/<int:pk>/', views.PostDetailView.as_view(), name='post_detail'),
    path('posts/<int:pk>/edit/', views.PostUpdateView.as_view(), name='post_update'),
    path('posts/<int:pk>/delete/', views.PostDeleteView.as_view(), name='post_delete'),
    path('documents/', views.DocumentDraftListView.as_view(), name='document_draft_list'),
    path('documents/create/', views.DocumentDraftCreateView.as_view(), name='document_draft_create'),
    path('documents/<int:pk>/edit/', views.DocumentDraftUpdateView.as_view(), name='document_draft_update'),
    path('documents/<int:pk>/delete/', views.DocumentDraftDeleteView.as_view(), name='document_draft_delete'),
    path('posts/<int:pk>/like/', views.like_post, name='like_post'),
    path('posts/<int:pk>/comment/', views.comment_post, name='comment_post'),
    path('comments/<int:pk>/delete/', views.comment_delete, name='comment_delete'),
    path('members/', views.MemberListView.as_view(), name='member_list'),
    path('members/create/', views.MemberCreateView.as_view(), name='member_create'),
    path('members/<int:pk>/', views.MemberProfileView.as_view(), name='member_profile'),
    path('members/<int:pk>/edit/', views.MemberUpdateView.as_view(), name='member_update'),
    path('members/<int:pk>/delete/', views.MemberDeleteView.as_view(), name='member_delete'),
]
