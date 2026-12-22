from django.urls import re_path

from backend.views import all_apps_func, app_details_func

urlpatterns = [
    re_path(r'^all_apps$', all_apps_func),
    re_path(r'^app/(\w{1,100})$', app_details_func),
]
