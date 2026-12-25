import json

from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone
from django.views import View
from django.views.generic import (
    ListView, CreateView, UpdateView, DeleteView, FormView
)
from django.urls import reverse_lazy, reverse
from django.db.models import F, Q, Case, When, IntegerField
from .models import Task, Update, TaskType, LifePrinciple, Document, LifePrincipleTopic, Prayer, Todo, Symbol, Note, PenColor
from .forms import TaskForm, UpdateForm, DocumentFormSet, TaskFromTemplateForm, MultipleUpdateForm, TodoForm
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from .models import UpdateTemplate
from datetime import datetime
from datetime import datetime, date, timedelta
from calendar import monthrange
from django.db import transaction
from copy import copy
from django.utils.dateparse import parse_date
from django.http import HttpResponse
import markdown
from django.views.decorators.http import require_POST
import calendar
from datetime import date
from collections import Counter

from django.db.models import Q
from django.contrib import messages
from django.shortcuts import redirect
from django.utils import timezone
from django.views.generic import ListView
from django.contrib.auth.mixins import LoginRequiredMixin


class HomeView(LoginRequiredMixin, View):
    def get(self, request):
        return render(request, 'tracker/home.html')
    
# -------------------------
# TASK VIEWS
# -------------------------

class TaskListView(LoginRequiredMixin, ListView):

    model = Task
    template_name = 'tracker/task_list.html'
    context_object_name = 'tasks'

    # --------------------------------------------------
    # MAIN TASK QUERYSET
    # --------------------------------------------------

    def get_queryset(self):

        request = self.request

        view_mode = request.GET.get('view', 'public')

        if view_mode not in ['public', 'private']:
            view_mode = 'public'

        queryset = Task.objects.exclude(
            status__in=['Completed', 'Cancelled', 'Hold']
        ).exclude(
            is_bookmark=True
        ).exclude(
            is_template=True
        )

        # ----------------------------------------------
        # PRIVATE ACCESS LOCK
        # ----------------------------------------------

        if view_mode == "private":

            user_profile = getattr(request.user, "userprofile", None)

            if user_profile is None or not user_profile.special_privilege_password:

                messages.error(
                    request,
                    "You do not have access to private tasks."
                )

                return Task.objects.none()

            if not request.session.get("private_access"):

                raise PermissionError("PRIVATE_ACCESS_REQUIRED")

            queryset = queryset.filter(is_private=True)

        # ----------------------------------------------
        # PUBLIC ACCESS
        # ----------------------------------------------

        else:

            request.session['private_access'] = False

            queryset = queryset.filter(is_private=False)

        # ----------------------------------------------
        # SEARCH
        # ----------------------------------------------

        search_query = request.GET.get('search', '').strip()

        if search_query:

            queryset = queryset.filter(
                Q(name__icontains=search_query) |
                Q(updates__description__icontains=search_query)
            ).distinct()

        # ----------------------------------------------
        # TASK TYPE FILTER
        # ----------------------------------------------

        task_type_id = request.GET.get('task_type')

        if task_type_id:

            queryset = queryset.filter(
                task_type_id=task_type_id
            )

        # ----------------------------------------------
        # CUSTOM SORTING
        # ----------------------------------------------

        tasks = list(queryset)

        # Remove today's tasks from upcoming tasks

        tasks = [
            task for task in tasks
            if task.days_till_upcoming != 0
        ]

        tasks.sort(
            key=lambda t: (
                t.days_till_upcoming is None,
                t.days_till_upcoming or 0,
                t.target_date is None,
                t.target_date,
                t.name.lower()
            )
        )

        return tasks

    # --------------------------------------------------
    # CONTEXT DATA
    # --------------------------------------------------

    def get_context_data(self, **kwargs):

        context = super().get_context_data(**kwargs)

        request = self.request

        today = timezone.localdate()

        # ----------------------------------------------
        # BASIC FILTERS
        # ----------------------------------------------

        view_mode = request.GET.get('view', 'public')

        if view_mode not in ['public', 'private']:
            view_mode = 'public'

        display_mode = request.GET.get('display', 'list')

        if display_mode not in ['list', 'calendar']:
            display_mode = 'list'

        task_type_id = request.GET.get('task_type')

        search_query = request.GET.get('search', '').strip()

        context['task_types'] = TaskType.objects.all()

        context['selected_type'] = (
            int(task_type_id) if task_type_id and task_type_id.isdigit()
            else None
        )

        context['search_query'] = search_query
        context['view_mode'] = view_mode
        context['display_mode'] = display_mode

        # ----------------------------------------------
        # COMMON FILTERS
        # ----------------------------------------------

        common_filters = {}

        if view_mode == 'private':
            common_filters['is_private'] = True
        else:
            common_filters['is_private'] = False

        if task_type_id:
            common_filters['task_type_id'] = task_type_id

        if search_query:
            common_filters['name__icontains'] = search_query

        # ----------------------------------------------
        # BASE TASK QUERYSET
        # ----------------------------------------------

        base_queryset = Task.objects.filter(
            **common_filters
        ).exclude(
            status__in=['Completed', 'Cancelled', 'Hold']
        ).exclude(
            is_bookmark=True
        ).exclude(
            is_template=True
        ).order_by('name')

        # ----------------------------------------------
        # TODAY'S TASKS
        # ----------------------------------------------

        today_tasks = [
            task for task in base_queryset
            if task.days_till_upcoming == 0
        ]

        context['today_tasks'] = today_tasks

        # ----------------------------------------------
        # HELD TASKS
        # ----------------------------------------------

        held_tasks = Task.objects.filter(
            status='Hold',
            **common_filters
        ).exclude(
            is_template=True
        ).order_by('name')

        context['held_tasks'] = held_tasks

        # ----------------------------------------------
        # BOOKMARKED TASKS
        # ----------------------------------------------

        bookmarked_tasks = Task.objects.filter(
            is_bookmark=True,
            status__in=['Opened', 'InProgress'],
            **common_filters
        ).exclude(
            is_template=True
        ).order_by('name')

        context['bookmarked_tasks'] = bookmarked_tasks

        # ----------------------------------------------
        # TEMPLATE TASKS
        # ----------------------------------------------

        template_tasks = Task.objects.filter(
            is_template=True,
            **common_filters
        ).order_by('name')

        context['template_tasks'] = template_tasks

        # ----------------------------------------------
        # CALENDAR MONTH AND YEAR
        # ----------------------------------------------

        try:
            selected_month = int(request.GET.get('month', today.month))
            selected_year = int(request.GET.get('year', today.year))

            if not 1 <= selected_month <= 12:
                raise ValueError

            if not 1900 <= selected_year <= 2100:
                raise ValueError

        except (ValueError, TypeError):
            selected_month = today.month
            selected_year = today.year

        first_day = date(selected_year, selected_month, 1)

        last_day_number = calendar.monthrange(
            selected_year,
            selected_month
        )[1]

        last_day = date(
            selected_year,
            selected_month,
            last_day_number
        )

        # ----------------------------------------------
        # CALENDAR UPDATES
        # ----------------------------------------------

        update_queryset = Update.objects.filter(
            date__range=(first_day, last_day),
            task__is_private=(view_mode == 'private')
        ).select_related(
            'task'
        )

        if task_type_id:
            update_queryset = update_queryset.filter(
                task__task_type_id=task_type_id
            )

        if search_query:
            update_queryset = update_queryset.filter(
                Q(task__name__icontains=search_query) |
                Q(description__icontains=search_query)
            )

        update_queryset = update_queryset.order_by(
            'date',
            'id'
        )

        # Count updates for each date

        update_counts = Counter(
            update_queryset.values_list('date', flat=True)
        )

        # ----------------------------------------------
        # SELECTED CALENDAR DATE
        # ----------------------------------------------

        selected_date = None

        date_parameter = request.GET.get('date')

        if date_parameter:

            try:
                selected_date = date.fromisoformat(date_parameter)

                if (
                    selected_date.month != selected_month or
                    selected_date.year != selected_year
                ):
                    selected_date = None

            except (ValueError, TypeError):
                selected_date = None

        if selected_date is None and (
            selected_month == today.month and
            selected_year == today.year
        ):
            selected_date = today

        # ----------------------------------------------
        # UPDATES FOR SELECTED DATE
        # ----------------------------------------------

        selected_updates = []

        if selected_date:

            selected_updates = update_queryset.filter(
                date=selected_date
            ).select_related(
                'task'
            ).order_by(
                '-status',
                '-date'
            )

        # ----------------------------------------------
        # BUILD CALENDAR WEEKS
        # ----------------------------------------------

        calendar_object = calendar.Calendar(
            firstweekday=0
        )

        calendar_weeks = []

        for week in calendar_object.monthdayscalendar(
            selected_year,
            selected_month
        ):

            week_data = []

            for day_number in week:

                if day_number == 0:

                    week_data.append(None)

                else:

                    current_date = date(
                        selected_year,
                        selected_month,
                        day_number
                    )

                    week_data.append({
                        'day': day_number,
                        'date': current_date,
                        'count': update_counts.get(current_date, 0),
                        'is_today': current_date == today,
                        'is_selected': current_date == selected_date,
                    })

            calendar_weeks.append(week_data)

        # ----------------------------------------------
        # CALENDAR CONTEXT
        # ----------------------------------------------

        context['calendar_weeks'] = calendar_weeks

        context['calendar_month'] = calendar.month_name[selected_month]

        context['calendar_month_number'] = selected_month

        context['calendar_year'] = selected_year

        context['calendar_month_value'] = selected_month

        context['calendar_years'] = range(
            today.year - 5,
            today.year + 6
        )

        context['selected_date'] = selected_date

        context['selected_updates'] = selected_updates

        context['calendar_total_updates'] = sum(
            update_counts.values()
        )

        return context

    # --------------------------------------------------
    # PRIVATE ACCESS REDIRECT
    # --------------------------------------------------

    def dispatch(self, request, *args, **kwargs):

        try:

            return super().dispatch(
                request,
                *args,
                **kwargs
            )

        except PermissionError as e:

            if str(e) == "PRIVATE_ACCESS_REQUIRED":

                return redirect(
                    "private_access",
                    "tracker:task_list"
                )

            raise

class TaskFromTemplateCreateView(LoginRequiredMixin, FormView):
    template_name = 'tracker/task_form.html'
    form_class = TaskFromTemplateForm
    success_url = reverse_lazy('tracker:task_list')

    def form_valid(self, form):
        template_task = form.cleaned_data['template']

        with transaction.atomic():
            # Create new Task
            new_task = Task.objects.create(
                name=form.cleaned_data['name'],
                task_type=template_task.task_type,
                started_date=form.cleaned_data.get('started_date'),
                target_date=form.cleaned_data.get('target_date'),
                status='Opened',
                is_template=False,
                is_bookmark=template_task.is_bookmark,
                is_private=template_task.is_private,
                is_important=template_task.is_important
            )

            # Clone Updates
            updates = template_task.updates.all()
            Update.objects.bulk_create([
                Update(
                    task=new_task,
                    name=upd.name,
                    description=upd.description,
                    date=upd.date,
                    is_check_box=upd.is_check_box,
                    status='Opened',
                    reminder_type=upd.reminder_type,
                    date_to_remind=upd.date_to_remind
                )
                for upd in updates
            ])

        return super().form_valid(form)
    
class TaskHistoryView(LoginRequiredMixin, ListView):
    model = Task
    template_name = 'tracker/task_history.html'
    context_object_name = 'tasks'

    def get_queryset(self):
        queryset = Task.objects.filter(status__in=['Completed', 'Cancelled']).exclude(is_template=True).order_by('-completed_date')
        search = self.request.GET.get('search', '').strip()
        start_date = self.request.GET.get('start_date')
        end_date = self.request.GET.get('end_date')

        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) |
                Q(updates__description__icontains=search)
            ).distinct()

        if start_date and end_date:
            queryset = queryset.filter(
                Q(started_date__range=[start_date, end_date]) |
                Q(completed_date__range=[start_date, end_date])
            )

        return queryset

    def render_to_response(self, context, **response_kwargs):
        if self.request.headers.get('HX-Request'):
            return render(self.request, 'tracker/task_history_rows.html', context)
        return super().render_to_response(context, **response_kwargs)

class TaskCreateView(LoginRequiredMixin, CreateView):
    model = Task
    form_class = TaskForm
    template_name = 'tracker/task_form.html'
    success_url = reverse_lazy('tracker:task_list')


class TaskUpdateView(LoginRequiredMixin, UpdateView):
    model = Task
    form_class = TaskForm
    template_name = 'tracker/task_form.html'
    success_url = reverse_lazy('tracker:task_list')


class TaskDeleteView(LoginRequiredMixin, DeleteView):
    model = Task
    template_name = 'tracker/task_confirm_delete.html'
    success_url = reverse_lazy('tracker:task_list')

@login_required
def update_filter(request):

    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')
    task_type_id = request.GET.get('task_type')
    status = request.GET.get('status')

    updates = Update.objects.none()

    if start_date or end_date or task_type_id or status:
        updates = (
            Update.objects
            .select_related('task', 'task__task_type')
            .filter(
                task__is_private=False,
                task__is_template=False
            )
            .order_by(F('date').asc(nulls_last=True))
        )

        if start_date:
            updates = updates.filter(date__gte=parse_date(start_date))

        if end_date:
            updates = updates.filter(date__lte=parse_date(end_date))

        if task_type_id:
            updates = updates.filter(task__task_type_id=task_type_id)

        if status:
            updates = updates.filter(status=status)

    context = {
        'updates': updates,
        'start_date': start_date or '',
        'end_date': end_date or '',
        'task_types': TaskType.objects.all(),
        'selected_task_type': task_type_id or '',
        'statuses': Update.STATUS_CHOICES,
        'selected_status': status or '',
    }

    return render(request, 'tracker/update_filter.html', context)

@login_required
def toggle_hold(request, pk):
    task = get_object_or_404(Task, pk=pk)
    task.status = "Hold" if task.status == "Opened" else "Opened"
    task.save()
    if task.status == "Hold":
        messages.warning(request, "Task moved to Hold.")
    else:
        messages.success(request, "Task Activated.")
    return redirect('tracker:task_list')

def mark_task_complete(request, pk):
    task = get_object_or_404(Task, pk=pk)
    task.status = 'Completed'
    task.completed_date = timezone.localdate()
    task.save()
    messages.success(request, f'🎉 Congratulations! Task "{task.name}" has been marked as completed.')
    return redirect('tracker:task_list')

def mark_task_cancel(request, pk):
    task = get_object_or_404(Task, id=pk)

    if task.status not in ['Completed', 'Cancelled']:
        task.status = 'Cancelled'
        task.save()
        messages.success(request, "Task marked as Cancelled.")
    else:
        messages.warning(request, "Task is already Completed or Cancelled.")

    return redirect('tracker:task_list')


# -------------------------
# UPDATE VIEWS
# -------------------------

def get_template_description(request, template_id):
    template = get_object_or_404(UpdateTemplate, pk=template_id)
    return JsonResponse({'description': template.description})

class UpdateListView(LoginRequiredMixin, View):
    def get(self, request, task_id):
        task = get_object_or_404(Task, pk=task_id)
        if task.is_private:
            if not self.request.session.get("private_access"):
                raise PermissionError("PRIVATE_ACCESS_REQUIRED")

        checkbox_updates_count = task.updates.filter(
            is_check_box=True
        ).exclude(
            status__in=['Completed', 'Cancelled']
        ).count()
        normal_updates_count = task.updates.filter(
            is_check_box=False
        ).exclude(
            status__in=['Completed', 'Cancelled']
        ).count()

        checkbox_updates = task.updates.filter(
            is_check_box=True
        ).exclude(
            status__in=['Completed', 'Cancelled']
        ).annotate(
            status_priority=Case(
                When(status='In Progress', then=0),
                default=1,
                output_field=IntegerField(),
            )
        ).order_by(
            'status_priority',
            F('date').asc(nulls_last=True),
            F('start_time').asc(nulls_first=True),
            'description'
        )

        completed_checkbox_updates = task.updates.filter(
            is_check_box=True,
            status__in=['Completed', 'Cancelled']
        ).order_by('-date')

        normal_updates   = task.updates.filter(is_check_box=False).order_by(F('date').asc(nulls_first=True),F('start_time').asc(nulls_first=True),)

        form = MultipleUpdateForm()
        formset = DocumentFormSet(queryset=Document.objects.none())

        symbols = Symbol.objects.filter(is_active=True)

        return render(request, 'tracker/update_list.html', {
            'task': task,
            'checkbox_updates': checkbox_updates,
            'completed_checkbox_updates': completed_checkbox_updates,
            'updates': normal_updates,
            'checkbox_updates_count': checkbox_updates_count,
            'normal_updates_count': normal_updates_count,
            'form': form,
            'formset': formset,
            'symbols': symbols
        })

    def post(self, request, task_id):
        task = get_object_or_404(Task, pk=task_id)
        if task.is_private:
            if not self.request.session.get("private_access"):
                raise PermissionError("PRIVATE_ACCESS_REQUIRED")
        form = MultipleUpdateForm(request.POST)
        formset = DocumentFormSet(request.POST, queryset=Document.objects.none())

        if form.is_valid() and formset.is_valid():
            dates_str = form.cleaned_data.get('dates')
            if dates_str == "":
                update = Update(
                    task=task,
                    date=None,
                    name=form.cleaned_data['name'],
                    description=form.cleaned_data['description'],
                    is_check_box=form.cleaned_data['is_check_box'],
                    status=form.cleaned_data['status'],
                    reminder_type=form.cleaned_data['reminder_type'],
                    date_to_remind=form.cleaned_data['date_to_remind'],
                    can_store_reminder=form.cleaned_data['can_store_reminder'],
                )
                update.save()
                for doc_form in formset:
                    if doc_form.cleaned_data and not doc_form.cleaned_data.get('DELETE', False):
                        doc = doc_form.save(commit=False)
                        doc.update = update
                        doc.save()
                return redirect('tracker:update_list', task_id=task_id)
            
            dates = [
                datetime.strptime(d, "%Y-%m-%d").date()
                for d in dates_str.split(',')
            ]
            
            updates = []

            for date in dates:
                update = Update(
                    task=task,
                    name=form.cleaned_data['name'],
                    date=date,
                    start_time = form.cleaned_data['start_time'],
                    end_time = form.cleaned_data['end_time'],
                    description=form.cleaned_data['description'],
                    is_check_box=form.cleaned_data['is_check_box'],
                    status=form.cleaned_data['status'],
                    reminder_type=form.cleaned_data['reminder_type'],
                    can_store_reminder=form.cleaned_data['can_store_reminder'],
                    date_to_remind=form.cleaned_data['date_to_remind'],
                    auto_reminder_handle=form.cleaned_data['auto_reminder_handle'],
                )
                update.save()
                updates.append(update)

                for doc_form in formset:
                    if doc_form.cleaned_data and not doc_form.cleaned_data.get('DELETE', False):
                        doc = doc_form.save(commit=False)
                        doc.update = update
                        doc.save()
            return redirect('tracker:update_list', task_id=task_id)

        updates = task.updates.order_by('-date')
        symbols = Symbol.objects.filter(is_active=True)

        return render(request, 'tracker/update_list.html', {
            'task': task,
            'updates': updates,
            'form': form,
            'formset': formset,
            'symbols': symbols
        })
    
    def dispatch(self, request, *args, **kwargs):
        try:
            return super().dispatch(request, *args, **kwargs)
        except PermissionError as e:
            if str(e) == "PRIVATE_ACCESS_REQUIRED":
                return redirect("private_access", "tracker:task_list") 
            raise

def update_status(update, status, on_day=False):
    today = timezone.localdate()

    current_time = timezone.localtime().time().replace(
        second=0,
        microsecond=0
    )

    # -------------------------------------------------
    # Store completed copy
    # -------------------------------------------------
    if update.can_store_reminder:
        update_copy = copy(update)
        update_copy.pk = None

        if not on_day:
            update_copy.date = today

            if status == 'Completed' and update.status == 'InProgress':
                update_copy.end_time = current_time

            elif status == 'InProgress' and update.status == 'Opened':
                update_copy.start_time = current_time

        update_copy.is_check_box = False
        update_copy.status = status
        update_copy.save()

    # -------------------------------------------------
    # Calculate next reminder date
    # -------------------------------------------------
    if update.reminder_type == 'Monthly':
        year = update.date.year
        month = update.date.month + 1

        if month == 13:
            month = 1
            year += 1

        day = update.date_to_remind
        if update.clear_time_on_reminder:
            update.start_time = None
            update.end_time = None
        update.status = 'Opened'

        try:
            update.date = date(year, month, day)
        except ValueError:
            update.date = date(
                year,
                month,
                monthrange(year, month)[1]
            )

    elif update.reminder_type == 'Yearly':
        year = update.date.year + 1
        month = update.date.month
        day = update.date_to_remind or update.date.day

        update.date_to_remind = day
        if update.clear_time_on_reminder:
            update.start_time = None
            update.end_time = None
        update.status = 'Opened'

        try:
            update.date = date(year, month, day)
        except ValueError:
            update.date = date(
                year,
                month,
                monthrange(year, month)[1]
            )

    elif update.reminder_type == 'Weekly':
        current_weekday = (update.date.weekday() + 1) % 7
        target_weekday = update.date_to_remind

        days_ahead = target_weekday - current_weekday

        if days_ahead <= 0:
            days_ahead += 7

        if update.clear_time_on_reminder:
            update.start_time = None
            update.end_time = None
        update.status = 'Opened'

        update.date += timedelta(days=days_ahead)

    elif update.reminder_type == 'Workweek':
        next_date = update.date + timedelta(days=1)

        if next_date.weekday() == 5:
            next_date += timedelta(days=2)
        elif next_date.weekday() == 6:
            next_date += timedelta(days=1)

        if update.clear_time_on_reminder:
            update.start_time = None
            update.end_time = None
        update.status = 'Opened'
        update.date = next_date

    elif update.reminder_type == 'Days':
        update.date += timedelta(days=update.date_to_remind)
        if update.clear_time_on_reminder:
            update.start_time = None
            update.end_time = None
        update.status = 'Opened'

    else:
        if not on_day:
            update.date = today

            if update.status == 'InProgress':
                update.end_time = current_time

            elif update.status == 'Opened':
                update.start_time = current_time

        update.status = status

    update.save()

class UpdateCancelledView(LoginRequiredMixin, View):
    def post(self, request, update_id):
        update = get_object_or_404(Update, pk=update_id)

        update_status(update, 'Cancelled')

        update.refresh_from_db()

        if request.headers.get("HX-Request"):
            return render(
                request,
                "tracker/partials/update_row.html",
                {"u": update}
            )

        return redirect(
            'tracker:update_list',
            task_id=update.task.id
        )

class UpdateCompleteView(LoginRequiredMixin, View):
    def post(self, request, update_id):
        update = get_object_or_404(Update, pk=update_id)
        update_status(update, 'Completed')
        update.refresh_from_db()
        if request.headers.get("HX-Request"):
            return render(
                request,
                "tracker/partials/update_row.html",
                {"u": update}
            )
        return redirect(
            'tracker:update_list',
            task_id=update.task.id
        )

@login_required(login_url='login')
@require_POST
def start_update(request, update_id):
    update = get_object_or_404(Update, id=update_id)
    if update.status == 'Opened':
        update_status(update, 'InProgress')
        update.refresh_from_db()
        if request.headers.get("HX-Request"):
            return render(
                request,
                "tracker/partials/update_row.html",
                {"u": update}
            )
    return redirect(
        'tracker:update_list',
        task_id=update.task.id
    )


class UpdateOnDayCompleteView(LoginRequiredMixin, View):
    def post(self, request, update_id):
        update = get_object_or_404(Update, pk=update_id)
        update_status(update, 'Completed', on_day=True)
        update.refresh_from_db()
        if request.headers.get("HX-Request"):
            return render(
                request,
                "tracker/partials/update_row.html",
                {"u": update}
            )
        return redirect(
            'tracker:update_list',
            task_id=update.task.id
        )
    
class TodayTaskUpdatesCompleteView(LoginRequiredMixin, View):
    def post(self, request, pk):
        today = timezone.localdate()
        task = get_object_or_404(Task, pk=pk)
        updates = Update.objects.filter(
            task=task,
            date=today,
            status__in=['Opened', 'InProgress'],
        )
        if not updates.exists():
            messages.warning(
                request,
                f'No updates found for task "{task.name}" for today.'
            )
            return redirect('tracker:update_list', task_id=task.id)
        with transaction.atomic():
            for update in updates:
                update_status(update, 'Completed')
        return redirect('tracker:update_list', task_id=task.id)

class UpdateEditView(LoginRequiredMixin, View):
    def get(self, request, pk):
        update = get_object_or_404(Update, pk=pk)
        form = UpdateForm(instance=update)
        formset = DocumentFormSet(queryset=update.documents.all())
        symbols = Symbol.objects.filter(is_active=True)
        
        return render(request, 'tracker/update_form.html', {
            'form': form,
            'formset': formset,
            'update': update,
            'symbols': symbols
        })

    def post(self, request, pk):
        update = get_object_or_404(Update, pk=pk)
        form = UpdateForm(request.POST, instance=update)
        formset = DocumentFormSet(request.POST, queryset=update.documents.all())

        if form.is_valid() and formset.is_valid():
            form.save()
            for doc_form in formset:
                if doc_form.cleaned_data:
                    if doc_form.cleaned_data.get('DELETE') and doc_form.instance.pk:
                        doc_form.instance.delete()
                    else:
                        doc = doc_form.save(commit=False)
                        doc.update = update
                        doc.save()
            return redirect('tracker:update_list', task_id=update.task.id)

        symbols = Symbol.objects.filter(is_active=True)
        
        return render(request, 'tracker/update_form.html', {
            'form': form,
            'formset': formset,
            'update': update,
            'symbols': symbols
        })


class UpdateDeleteView(LoginRequiredMixin, View):

    def post(self, request, pk):
        update = get_object_or_404(Update, pk=pk)

        task_id = update.task.id
        update.delete()

        if request.headers.get("HX-Request"):
            return HttpResponse("")

        return redirect(
            "tracker:update_list",
            task_id=task_id
        )

# -------------------------
# OTHER STATIC VIEWS
# -------------------------

@login_required(login_url='login')
def prayer_list(request):
    prayers = Prayer.objects.all().order_by('god_id')
    return render(request, 'tracker/prayer_list.html', {'prayers': prayers})

@login_required(login_url='login')
def prayer_detail(request, pk):
    prayer = get_object_or_404(Prayer, pk=pk)
    return render(request, 'tracker/prayer_detail.html', {'prayer': prayer})

@login_required(login_url='login')
def quotes(request):
    topics = LifePrincipleTopic.objects.prefetch_related(
        "principle_topic"
    ).all().order_by("topic") 

    for topic in topics:
        topic.sorted_principles = topic.principle_topic.all().order_by("principle")

    return render(request, "tracker/quotes.html", {
        "topics": topics
    })

@login_required(login_url='login')
def document_view(request, pk):
    doc = get_object_or_404(Document, pk=pk)
    return render(request, 'tracker/document_view.html', {
        'doc': doc,
        "preview_html": doc.render_preview(),
    })

@login_required(login_url='login')
def todo_list(request):
    todos = Todo.objects.all().order_by("-date")
    form = TodoForm()
    if request.method == "POST":
        form = TodoForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("tracker:todo_list")
    return render(request, "tracker/todo_list.html", {
        "todos": todos,
        "form": form
    })

@login_required(login_url='login')
def todo_edit(request, pk):
    todo = get_object_or_404(Todo, pk=pk)
    if request.method == "POST":
        form = TodoForm(request.POST, instance=todo)
        if form.is_valid():
            form.save()
            return redirect("tracker:todo_list")
    else:
        form = TodoForm(instance=todo)
    return render(request, "tracker/todo_form.html", {"form": form})

@login_required(login_url='login')
def todo_delete(request, pk):
    todo = get_object_or_404(Todo, pk=pk)
    todo.delete()
    return redirect("tracker:todo_list")

@login_required(login_url='login')
def todo_toggle(request, pk):
    todo = get_object_or_404(Todo, pk=pk)
    todo.is_completed = not todo.is_completed
    todo.save()
    return redirect('tracker:todo_list')

@login_required(login_url='login')
def note_view(request):
    note = Note.objects.first()

    if not note:
        note = Note.objects.create()

    rendered_content = markdown.markdown(
        note.content,
        extensions=[
            "fenced_code",
            "tables",
        ],
    )

    return render(
        request,
        "tracker/note.html",
        {
            "note": note,
            "rendered_content": rendered_content,
            "pen_colors": PenColor.objects.filter(is_active=True),
        },
    )


@login_required(login_url='login')
def save_note(request):
    if request.method != "POST":
        return HttpResponse(status=405)

    drawing = request.POST.get("drawing")
    if drawing is not None:
        if len(drawing) > 2_000_000:
            return HttpResponse(status=413)
        try:
            parsed_drawing = json.loads(drawing)
        except json.JSONDecodeError:
            return HttpResponse(status=400)
        if not isinstance(parsed_drawing, list):
            return HttpResponse(status=400)

    note = Note.objects.first()

    if not note:
        note = Note.objects.create()

    if drawing is not None:
        note.handwritten_content = drawing
    else:
        note.content = request.POST.get("content", "")
    note.save()

    return HttpResponse(
        '<span class="text-success">✓ Saved</span>'
    )

@login_required(login_url='login')
@require_POST
def start_update(request, update_id):
    update = get_object_or_404(Update, id=update_id)

    if update.status == 'Opened':
        current_time = timezone.localtime().time().replace(
            second=0,
            microsecond=0
        )

        update.start_time = current_time
        update.status = 'InProgress'
        update.save(update_fields=['start_time', 'status'])

    return redirect(
        'tracker:update_list',
        task_id=update.task.id
    )

