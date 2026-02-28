from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Sum, Count
from django.utils import timezone
from django.http import HttpResponse, JsonResponse
from django.contrib.auth.models import User
from datetime import datetime, timedelta
import csv
import os
from openpyxl import Workbook

from .models import (
    Client, Case, Task, Appointment, Document,
    Invoice, Payment, Expense, TimeEntry
)
from .forms import (
    ClientForm, CaseForm, TaskForm, AppointmentForm,
    DocumentForm, InvoiceForm, QuickCaseForm, QuickTaskForm
)
from hello.decorators import staff_required


# ==================== ГЛАВНАЯ ПАНЕЛЬ ====================

@staff_required
@login_required
def dashboard(request):
    """Главная панель управления"""
    # Основная статистика
    total_cases = Case.objects.count()
    active_cases = Case.objects.filter(status__in=['new', 'in_progress', 'in_court']).count()
    total_clients = Client.objects.count()
    total_invoices = Invoice.objects.count()

    # Мои задачи
    my_tasks = Task.objects.filter(
        assigned_to=request.user,
        completed=False
    ).select_related('case').order_by('due_date')[:10]

    # Предстоящие встречи
    upcoming_appointments = Appointment.objects.filter(
        participants=request.user,
        start_time__gte=timezone.now()
    ).select_related('client', 'case').order_by('start_time')[:10]

    # Срочные дела
    urgent_cases = Case.objects.filter(
        status__in=['new', 'in_progress'],
        tasks__completed=False,
        tasks__priority='urgent'
    ).distinct().select_related('client', 'responsible')[:5]

    # Последние клиенты
    recent_clients = Client.objects.all().order_by('-created_at')[:5]

    # Статистика на сегодня
    today = timezone.now().date()
    today_appointments = Appointment.objects.filter(start_time__date=today).count()
    overdue_tasks = Task.objects.filter(due_date__lt=today, completed=False).count()

    context = {
        'total_cases': total_cases,
        'active_cases': active_cases,
        'total_clients': total_clients,
        'total_invoices': total_invoices,
        'my_tasks': my_tasks,
        'upcoming_appointments': upcoming_appointments,
        'urgent_cases': urgent_cases,
        'recent_clients': recent_clients,
        'today_appointments': today_appointments,
        'overdue_tasks': overdue_tasks,
    }

    return render(request, 'dashboard.html', context)


# ==================== КЛИЕНТЫ ====================

@staff_required
@login_required
def client_list(request):
    """Список клиентов"""
    search_query = request.GET.get('search', '')
    sort_by = request.GET.get('sort', '-created_at')

    clients = Client.objects.all()

    if search_query:
        clients = clients.filter(
            Q(first_name__icontains=search_query) |
            Q(last_name__icontains=search_query) |
            Q(phone__icontains=search_query) |
            Q(email__icontains=search_query)
        )

    # Сортировка
    if sort_by in ['last_name', 'first_name', 'created_at', '-created_at']:
        clients = clients.order_by(sort_by)

    # Аннотируем количество дел
    clients = clients.annotate(cases_count=Count('cases'))

    context = {
        'clients': clients,
        'search_query': search_query,
        'sort_by': sort_by,
    }
    return render(request, 'clients/list.html', context)


@staff_required
@login_required
def client_detail(request, pk):
    """Детальная информация о клиенте"""
    client = get_object_or_404(Client, pk=pk)

    cases = client.cases.all().select_related('responsible').order_by('-created_at')
    documents = client.documents.all().order_by('-created_at')
    appointments = client.appointments.all().select_related('case').order_by('-start_time')[:10]
    invoices = client.invoices.all().order_by('-issued_date')

    context = {
        'client': client,
        'cases': cases,
        'documents': documents,
        'appointments': appointments,
        'invoices': invoices,
    }
    return render(request, 'clients/detail.html', context)


@staff_required
@login_required
def client_create(request):
    """Создание нового клиента"""
    if request.method == 'POST':
        form = ClientForm(request.POST)
        if form.is_valid():
            client = form.save()
            messages.success(request, f'Клиент {client} успешно создан')
            return redirect('client_detail', pk=client.pk)
    else:
        form = ClientForm()

    context = {
        'form': form,
        'title': 'Добавление нового клиента'
    }
    return render(request, 'clients/form.html', context)


@staff_required
@login_required
def client_update(request, pk):
    """Редактирование клиента"""
    client = get_object_or_404(Client, pk=pk)

    if request.method == 'POST':
        form = ClientForm(request.POST, instance=client)
        if form.is_valid():
            form.save()
            messages.success(request, f'Данные клиента {client} обновлены')
            return redirect('client_detail', pk=client.pk)
    else:
        form = ClientForm(instance=client)

    context = {
        'form': form,
        'client': client,
        'title': f'Редактирование: {client}'
    }
    return render(request, 'clients/form.html', context)


@staff_required
@login_required
def client_delete(request, pk):
    """Удаление клиента"""
    client = get_object_or_404(Client, pk=pk)

    if request.method == 'POST':
        client_name = str(client)
        client.delete()
        messages.success(request, f'Клиент "{client_name}" успешно удален')
        return redirect('client_list')

    context = {
        'client': client,
    }
    return render(request, 'clients/confirm_delete.html', context)


# ==================== ДЕЛА ====================

@staff_required
@login_required
def case_list(request):
    """Список дел"""
    status_filter = request.GET.get('status', '')
    responsible_filter = request.GET.get('responsible', '')
    search_query = request.GET.get('search', '')

    cases = Case.objects.all().select_related('client', 'responsible')

    if status_filter:
        cases = cases.filter(status=status_filter)

    if responsible_filter:
        cases = cases.filter(responsible_id=responsible_filter)

    if search_query:
        cases = cases.filter(
            Q(title__icontains=search_query) |
            Q(case_number__icontains=search_query) |
            Q(client__first_name__icontains=search_query) |
            Q(client__last_name__icontains=search_query)
        )

    # Статистика по статусам
    status_stats = Case.objects.values('status').annotate(count=Count('id'))
    status_display = dict(Case.STATUS_CHOICES)
    for stat in status_stats:
        stat['status_display'] = status_display.get(stat['status'], stat['status'])

    context = {
        'cases': cases,
        'status_stats': status_stats,
        'status_filter': status_filter,
        'responsible_filter': responsible_filter,
        'search_query': search_query,
        'users': User.objects.filter(is_active=True),
        'Case': Case,
    }
    return render(request, 'cases/list.html', context)


@staff_required
@login_required
def case_detail(request, pk):
    """Детальная информация о деле"""
    case = get_object_or_404(Case.objects.select_related('client', 'responsible'), pk=pk)

    tasks = case.tasks.all().select_related('assigned_to').order_by('priority', 'due_date')
    documents = case.documents.all().order_by('-created_at')
    appointments = case.appointments.all().select_related('client').order_by('start_time')
    time_entries = case.time_entries.all().select_related('user').order_by('-date')
    expenses = case.expenses.all().order_by('-expense_date')
    invoices = case.invoices.all().order_by('-issued_date')

    total_hours = time_entries.aggregate(Sum('hours'))['hours__sum'] or 0
    total_expenses = expenses.aggregate(Sum('amount'))['amount__sum'] or 0
    total_invoiced = invoices.aggregate(Sum('total_amount'))['total_amount__sum'] or 0
    total_paid = invoices.aggregate(Sum('paid_amount'))['paid_amount__sum'] or 0

    context = {
        'case': case,
        'tasks': tasks,
        'documents': documents,
        'appointments': appointments,
        'time_entries': time_entries,
        'expenses': expenses,
        'invoices': invoices,
        'total_hours': total_hours,
        'total_expenses': total_expenses,
        'total_invoiced': total_invoiced,
        'total_paid': total_paid,
    }
    return render(request, 'cases/detail.html', context)


@staff_required
@login_required
def case_create(request):
    """Создание нового дела"""
    client_id = request.GET.get('client')

    if request.method == 'POST':
        form = CaseForm(request.POST)
        if form.is_valid():
            case = form.save()
            messages.success(request, f'Дело "{case.title}" успешно создано')
            return redirect('case_detail', pk=case.pk)
    else:
        initial = {}
        if client_id:
            try:
                client = Client.objects.get(pk=client_id)
                initial['client'] = client
            except Client.DoesNotExist:
                pass
        form = CaseForm(initial=initial)

    context = {
        'form': form,
        'title': 'Создание нового дела'
    }
    return render(request, 'cases/form.html', context)


@staff_required
@login_required
def case_update(request, pk):
    """Редактирование дела"""
    case = get_object_or_404(Case, pk=pk)

    if request.method == 'POST':
        form = CaseForm(request.POST, instance=case)
        if form.is_valid():
            form.save()
            messages.success(request, f'Дело "{case.title}" обновлено')
            return redirect('case_detail', pk=case.pk)
    else:
        form = CaseForm(instance=case)

    context = {
        'form': form,
        'case': case,
        'title': f'Редактирование дела: {case.title}'
    }
    return render(request, 'cases/form_update.html', context)


@staff_required
@login_required
def case_delete(request, pk):
    """Удаление дела"""
    case = get_object_or_404(Case, pk=pk)

    if request.method == 'POST':
        case_title = case.title
        case.delete()
        messages.success(request, f'Дело "{case_title}" удалено')
        return redirect('case_list')

    context = {
        'case': case,
    }
    return render(request, 'cases/confirm_delete.html', context)


# ==================== ЗАДАЧИ ====================

@staff_required
@login_required
def task_list(request):
    """Список задач"""
    filter_completed = request.GET.get('completed', '')
    filter_priority = request.GET.get('priority', '')
    filter_assigned_to = request.GET.get('assigned_to', '')

    tasks = Task.objects.all().select_related('case', 'assigned_to', 'created_by')

    if filter_completed:
        tasks = tasks.filter(completed=(filter_completed == 'true'))

    if filter_priority:
        tasks = tasks.filter(priority=filter_priority)

    if filter_assigned_to:
        tasks = tasks.filter(assigned_to_id=filter_assigned_to)

    my_tasks = Task.objects.filter(
        assigned_to=request.user,
        completed=False
    ).select_related('case').order_by('due_date')

    today = timezone.now().date()
    overdue_tasks = Task.objects.filter(
        due_date__lt=today,
        completed=False
    ).select_related('case', 'assigned_to')

    active_tasks_count = tasks.filter(completed=False).count()
    urgent_tasks_count = tasks.filter(priority='urgent', completed=False).count()

    context = {
        'tasks': tasks,
        'my_tasks': my_tasks,
        'overdue_tasks': overdue_tasks,
        'users': User.objects.filter(is_active=True),
        'active_tasks_count': active_tasks_count,
        'urgent_tasks_count': urgent_tasks_count,
        'filter_completed': filter_completed,
        'filter_priority': filter_priority,
        'filter_assigned_to': filter_assigned_to,
        'today': today,
        'priority_choices': Task.PRIORITY_CHOICES,
    }
    return render(request, 'tasks/list.html', context)


@staff_required
@login_required
def task_create(request):
    """Создание новой задачи"""
    case_id = request.GET.get('case')

    if request.method == 'POST':
        form = TaskForm(request.POST)
        if form.is_valid():
            task = form.save(commit=False)
            task.created_by = request.user
            task.save()

            messages.success(request, f'Задача "{task.title}" успешно создана')

            if case_id:
                return redirect('case_detail', pk=case_id)
            return redirect('task_list')
    else:
        initial = {
            'assigned_to': request.user,
            'scheduled_time': timezone.now(),
        }
        if case_id:
            try:
                case = Case.objects.get(pk=case_id)
                initial['case'] = case
            except Case.DoesNotExist:
                pass

        form = TaskForm(initial=initial)

    context = {
        'form': form,
        'title': 'Создание задачи',
    }
    return render(request, 'tasks/form.html', context)


@staff_required
@login_required
def task_update(request, pk):
    """Редактирование задачи"""
    task = get_object_or_404(Task, pk=pk)

    if request.method == 'POST':
        form = TaskForm(request.POST, instance=task)
        if form.is_valid():
            form.save()
            messages.success(request, f'Задача "{task.title}" обновлена')
            return redirect('task_list')
    else:
        form = TaskForm(instance=task)

    context = {
        'form': form,
        'task': task,
        'title': f'Редактирование задачи: {task.title}',
    }
    return render(request, 'tasks/form.html', context)


@staff_required
@login_required
def task_delete(request, pk):
    """Удаление задачи"""
    task = get_object_or_404(Task, pk=pk)

    if request.method == 'POST':
        task_title = task.title
        task.delete()
        messages.success(request, f'Задача "{task_title}" удалена')
        return redirect('task_list')

    context = {
        'task': task,
    }
    return render(request, 'tasks/confirm_delete.html', context)


@staff_required
@login_required
def task_toggle_complete(request, pk):
    """Отметка задачи как выполненной/невыполненной"""
    task = get_object_or_404(Task, pk=pk)

    if request.method == 'POST':
        task.completed = not task.completed
        if task.completed:
            task.completed_at = timezone.now()
        else:
            task.completed_at = None
        task.save()

        action = "завершена" if task.completed else "возобновлена"
        messages.success(request, f'Задача "{task.title}" {action}')

        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'success': True,
                'completed': task.completed,
                'completed_at': task.completed_at.strftime('%d.%m.%Y %H:%M') if task.completed_at else None
            })

        return redirect(request.META.get('HTTP_REFERER', 'task_list'))

    return redirect('task_list')


# ==================== ВСТРЕЧИ И КАЛЕНДАРЬ ====================

@staff_required
@login_required
def appointment_list(request):
    """Список встреч"""
    appointment_type = request.GET.get('type', '')
    status = request.GET.get('status', '')
    client_id = request.GET.get('client', '')
    user_id = request.GET.get('user', '')

    appointments = Appointment.objects.all().select_related('client', 'case').prefetch_related('participants')

    if appointment_type:
        appointments = appointments.filter(appointment_type=appointment_type)

    if status:
        appointments = appointments.filter(status=status)

    if client_id:
        appointments = appointments.filter(client_id=client_id)

    if user_id:
        appointments = appointments.filter(participants__id=user_id)

    appointments = appointments.order_by('-start_time')

    context = {
        'appointments': appointments,
        'appointment_types': Appointment.APPOINTMENT_TYPES,
        'status_choices': Appointment.STATUS_CHOICES,
        'clients': Client.objects.all().order_by('last_name'),
        'users': User.objects.filter(is_active=True),
    }
    return render(request, 'appointments/list.html', context)


@staff_required
@login_required
def appointment_detail(request, pk):
    """Детальная информация о встрече"""
    appointment = get_object_or_404(
        Appointment.objects.select_related('client', 'case').prefetch_related('participants'),
        pk=pk
    )

    context = {
        'appointment': appointment,
    }
    return render(request, 'appointments/detail.html', context)


@staff_required
@login_required
def appointment_create(request):
    """Создание встречи"""
    case_id = request.GET.get('case')
    client_id = request.GET.get('client')

    now = timezone.now()
    start_time = now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    end_time = start_time + timedelta(hours=1)

    if request.method == 'POST':
        form = AppointmentForm(request.POST, user=request.user)
        if form.is_valid():
            appointment = form.save(commit=False)
            appointment.save()
            form.save_m2m()

            messages.success(request, f'Встреча "{appointment.title}" успешно создана')

            if case_id:
                return redirect('case_detail', pk=case_id)
            elif client_id:
                return redirect('client_detail', pk=client_id)
            else:
                return redirect('appointment_list')
    else:
        initial = {
            'start_time': start_time,
            'end_time': end_time,
            'status': 'scheduled',
        }

        if case_id:
            try:
                case = Case.objects.get(pk=case_id)
                initial['case'] = case
                initial['client'] = case.client
                initial['title'] = f'Встреча по делу: {case.title}'
            except Case.DoesNotExist:
                pass
        elif client_id:
            try:
                client = Client.objects.get(pk=client_id)
                initial['client'] = client
                initial['title'] = f'Встреча с клиентом: {client}'
            except Client.DoesNotExist:
                pass

        form = AppointmentForm(initial=initial, user=request.user)

    selected_participants = [request.user.id] if not form.instance.pk else []

    context = {
        'form': form,
        'title': 'Создание встречи',
        'selected_participants': selected_participants,
    }
    return render(request, 'calendar/create.html', context)


@staff_required
@login_required
def appointment_update(request, pk):
    """Редактирование встречи"""
    appointment = get_object_or_404(Appointment, pk=pk)

    if request.method == 'POST':
        form = AppointmentForm(request.POST, instance=appointment, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, f'Встреча "{appointment.title}" обновлена')
            return redirect('appointment_detail', pk=pk)
    else:
        form = AppointmentForm(instance=appointment, user=request.user)

    selected_participants = list(appointment.participants.values_list('id', flat=True))

    context = {
        'form': form,
        'appointment': appointment,
        'title': f'Редактирование: {appointment.title}',
        'selected_participants': selected_participants,
    }
    return render(request, 'calendar/create.html', context)


@staff_required
@login_required
def appointment_delete(request, pk):
    """Удаление встречи"""
    appointment = get_object_or_404(Appointment, pk=pk)

    if request.method == 'POST':
        appointment_title = appointment.title
        appointment.delete()
        messages.success(request, f'Встреча "{appointment_title}" удалена')
        return redirect('appointment_list')

    context = {
        'appointment': appointment,
    }
    return render(request, 'appointments/confirm_delete.html', context)


@staff_required
@login_required
def update_appointment_status(request, pk):
    """Обновление статуса встречи"""
    appointment = get_object_or_404(Appointment, pk=pk)

    if request.method == 'POST':
        new_status = request.POST.get('status')
        if new_status in dict(Appointment.STATUS_CHOICES):
            appointment.status = new_status
            appointment.save()

            messages.success(request, f'Статус встречи обновлен на "{appointment.get_status_display()}"')

            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': True,
                    'status': new_status,
                    'status_display': appointment.get_status_display(),
                })

    return redirect('appointment_detail', pk=pk)


@staff_required
@login_required
def calendar_view(request):
    """Представление календаря"""
    users = User.objects.filter(is_active=True)
    clients = Client.objects.all().order_by('last_name')
    cases = Case.objects.all().order_by('-created_at')

    today = timezone.now().date()
    total_appointments = Appointment.objects.count()
    upcoming_appointments = Appointment.objects.filter(
        start_time__gte=timezone.now()
    ).order_by('start_time')[:5]

    context = {
        'title': 'Календарь встреч',
        'users': users,
        'clients': clients,
        'cases': cases,
        'appointment_types': Appointment.APPOINTMENT_TYPES,
        'status_choices': Appointment.STATUS_CHOICES,
        'total_appointments': total_appointments,
        'upcoming_appointments': upcoming_appointments,
        'today': today,
    }
    return render(request, 'calendar/calendar.html', context)


@staff_required
@login_required
def calendar_events(request):
    """API для календаря"""
    try:
        start_str = request.GET.get('start')
        end_str = request.GET.get('end')

        appointment_type = request.GET.get('type', '')
        status = request.GET.get('status', '')
        client_id = request.GET.get('client', '')
        user_id = request.GET.get('user', '')

        appointments = Appointment.objects.all().select_related('client', 'case')

        if appointment_type:
            appointments = appointments.filter(appointment_type=appointment_type)

        if status:
            appointments = appointments.filter(status=status)

        if client_id:
            appointments = appointments.filter(client_id=client_id)

        if user_id:
            appointments = appointments.filter(participants__id=user_id)

        if start_str and end_str:
            try:
                start_date = datetime.fromisoformat(start_str.replace('Z', '+00:00'))
                end_date = datetime.fromisoformat(end_str.replace('Z', '+00:00'))

                start_date = timezone.make_aware(start_date) if timezone.is_naive(start_date) else start_date
                end_date = timezone.make_aware(end_date) if timezone.is_naive(end_date) else end_date

                appointments = appointments.filter(
                    start_time__gte=start_date,
                    end_time__lte=end_date
                )
            except Exception as e:
                print(f"Date parsing error: {e}")

        color_map = {
            'meeting': '#3498db',
            'court_session': '#e74c3c',
            'consultation': '#2ecc71',
            'phone_call': '#f39c12',
            'other': '#9b59b6',
        }

        events = []
        for appointment in appointments:
            color = color_map.get(appointment.appointment_type, '#3498db')

            if appointment.status == 'completed':
                color = '#95a5a6'
            elif appointment.status == 'cancelled':
                color = '#7f8c8d'

            event_data = {
                'id': appointment.id,
                'title': appointment.title,
                'start': appointment.start_time.isoformat(),
                'end': appointment.end_time.isoformat(),
                'url': f"/manage/appointments/{appointment.id}/",
                'color': color,
                'extendedProps': {
                    'type': appointment.get_appointment_type_display(),
                    'client': str(appointment.client) if appointment.client else 'Не указан',
                    'location': appointment.location or 'Не указано',
                    'status': appointment.get_status_display(),
                    'description': appointment.description or '',
                }
            }

            if appointment.status == 'completed':
                event_data['classNames'] = ['fc-event-completed']
            elif appointment.status == 'cancelled':
                event_data['classNames'] = ['fc-event-cancelled']

            events.append(event_data)

        return JsonResponse(events, safe=False)

    except Exception as e:
        print(f"Error in calendar_events: {e}")
        return JsonResponse({'error': str(e)}, status=500)


# ==================== ДОКУМЕНТЫ ====================

@staff_required
@login_required
def document_list(request):
    """Список документов"""
    search_query = request.GET.get('search', '')
    doc_type = request.GET.get('type', '')

    documents = Document.objects.all().select_related('uploaded_by', 'client', 'case')

    if search_query:
        documents = documents.filter(
            Q(title__icontains=search_query) |
            Q(description__icontains=search_query)
        )

    if doc_type:
        documents = documents.filter(document_type=doc_type)

    documents = documents.order_by('-created_at')

    context = {
        'documents': documents,
        'search_query': search_query,
        'doc_type': doc_type,
        'document_types': Document.DOCUMENT_TYPES,
    }
    return render(request, 'documents/list.html', context)


@staff_required
@login_required
def document_create(request):
    """Загрузка документа"""
    case_id = request.GET.get('case')
    client_id = request.GET.get('client')

    if request.method == 'POST':
        form = DocumentForm(request.POST, request.FILES)
        if form.is_valid():
            document = form.save(commit=False)
            document.uploaded_by = request.user
            document.save()

            messages.success(request, f'Документ "{document.title}" успешно загружен')

            if case_id:
                return redirect('case_detail', pk=case_id)
            elif client_id:
                return redirect('client_detail', pk=client_id)
            else:
                return redirect('document_list')
    else:
        initial = {}
        if case_id:
            try:
                case = Case.objects.get(pk=case_id)
                initial['case'] = case
                initial['client'] = case.client
            except Case.DoesNotExist:
                pass
        elif client_id:
            try:
                client = Client.objects.get(pk=client_id)
                initial['client'] = client
            except Client.DoesNotExist:
                pass

        form = DocumentForm(initial=initial)

    context = {
        'form': form,
        'title': 'Загрузка документа',
    }
    return render(request, 'documents/form.html', context)


@staff_required
@login_required
def document_delete(request, pk):
    """Удаление документа"""
    document = get_object_or_404(Document, pk=pk)

    if request.method == 'POST':
        document_title = document.title
        if document.file and os.path.isfile(document.file.path):
            os.remove(document.file.path)
        document.delete()
        messages.success(request, f'Документ "{document_title}" удален')
        return redirect('document_list')

    context = {
        'document': document,
    }
    return render(request, 'documents/confirm_delete.html', context)


# ==================== СЧЕТА ====================

@staff_required
@login_required
def invoice_list(request):
    """Список счетов"""
    status_filter = request.GET.get('status', '')

    invoices = Invoice.objects.all().select_related('client', 'case', 'created_by')

    if status_filter:
        invoices = invoices.filter(status=status_filter)

    invoices = invoices.order_by('-issued_date')

    total_amount = invoices.aggregate(Sum('total_amount'))['total_amount__sum'] or 0
    total_paid = invoices.aggregate(Sum('paid_amount'))['paid_amount__sum'] or 0

    context = {
        'invoices': invoices,
        'status_filter': status_filter,
        'total_amount': total_amount,
        'total_paid': total_paid,
        'total_due': total_amount - total_paid,
    }
    return render(request, 'invoices/list.html', context)


@staff_required
@login_required
def invoice_detail(request, pk):
    """Детальная информация о счете"""
    invoice = get_object_or_404(
        Invoice.objects.select_related('client', 'case', 'created_by'),
        pk=pk
    )
    payments = invoice.payments.all().order_by('-payment_date')

    context = {
        'invoice': invoice,
        'payments': payments,
    }
    return render(request, 'invoices/detail.html', context)


@staff_required
@login_required
def invoice_create(request):
    """Создание счета"""
    if request.method == 'POST':
        form = InvoiceForm(request.POST)
        if form.is_valid():
            invoice = form.save(commit=False)
            invoice.created_by = request.user
            invoice.save()
            messages.success(request, f'Счет #{invoice.invoice_number} создан')
            return redirect('invoice_detail', pk=invoice.pk)
    else:
        last_invoice = Invoice.objects.order_by('-id').first()
        if last_invoice and last_invoice.invoice_number:
            try:
                last_number = int(last_invoice.invoice_number.split('-')[-1])
                new_number = f"INV-{timezone.now().year}-{last_number + 1:04d}"
            except:
                new_number = f"INV-{timezone.now().year}-0001"
        else:
            new_number = f"INV-{timezone.now().year}-0001"

        initial = {
            'invoice_number': new_number,
            'issued_date': timezone.now().date(),
            'due_date': timezone.now().date() + timedelta(days=30),
            'status': 'draft',
            'paid_amount': 0,
        }
        form = InvoiceForm(initial=initial)

    context = {
        'form': form,
        'title': 'Создание счета'
    }
    return render(request, 'invoices/form.html', context)


# ==================== ОТЧЕТЫ ====================

@staff_required
@login_required
def report_financial(request):
    """Финансовый отчет"""
    year = request.GET.get('year', timezone.now().year)

    try:
        year = int(year)
    except ValueError:
        year = timezone.now().year

    invoices = Invoice.objects.filter(
        issued_date__year=year,
        status__in=['sent', 'paid']
    ).values('issued_date__month').annotate(
        total=Sum('total_amount'),
        paid=Sum('paid_amount')
    ).order_by('issued_date__month')

    expenses = Expense.objects.filter(
        expense_date__year=year
    ).values('expense_date__month').annotate(
        total=Sum('amount')
    ).order_by('expense_date__month')

    client_stats = Invoice.objects.filter(
        issued_date__year=year
    ).values('client__last_name', 'client__first_name', 'client__id').annotate(
        total=Sum('total_amount'),
        count=Count('id')
    ).order_by('-total')[:10]

    years = Invoice.objects.dates('issued_date', 'year', order='DESC')
    years = [d.year for d in years]
    if not years:
        years = [timezone.now().year]

    months = ['Янв', 'Фев', 'Мар', 'Апр', 'Май', 'Июн',
              'Июл', 'Авг', 'Сен', 'Окт', 'Ноя', 'Дек']

    income_data = [0] * 12
    expense_data = [0] * 12

    for inv in invoices:
        month = inv['issued_date__month'] - 1
        income_data[month] = float(inv['total'] or 0)

    for exp in expenses:
        month = exp['expense_date__month'] - 1
        expense_data[month] = float(exp['total'] or 0)

    context = {
        'year': year,
        'years': years,
        'invoices': invoices,
        'expenses': expenses,
        'client_stats': client_stats,
        'months': months,
        'income_data': income_data,
        'expense_data': expense_data,
        'total_income': sum(income_data),
        'total_expense': sum(expense_data),
        'profit': sum(income_data) - sum(expense_data),
    }
    return render(request, 'reports/financial.html', context)


# ==================== ЭКСПОРТ ДАННЫХ ====================

@staff_required
@login_required
def export_clients_csv(request):
    """Экспорт клиентов в CSV"""
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="clients_{timezone.now().strftime("%Y%m%d")}.csv"'

    writer = csv.writer(response, delimiter=';')
    writer.writerow(['ID', 'Имя', 'Фамилия', 'Телефон', 'Email', 'Адрес', 'Заметки', 'Дата создания'])

    for client in Client.objects.all():
        writer.writerow([
            client.id,
            client.first_name,
            client.last_name,
            client.phone,
            client.email,
            client.address,
            client.notes,
            client.created_at.strftime('%d.%m.%Y %H:%M')
        ])

    return response


@staff_required
@login_required
def export_cases_csv(request):
    """Экспорт дел в CSV"""
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="cases_{timezone.now().strftime("%Y%m%d")}.csv"'

    writer = csv.writer(response, delimiter=';')
    writer.writerow(['ID', 'Номер дела', 'Название', 'Клиент', 'Тип', 'Статус',
                     'Ответственный', 'Дата начала', 'Дата окончания', 'Суд', 'Дата создания'])

    for case in Case.objects.all().select_related('client', 'responsible'):
        writer.writerow([
            case.id,
            case.case_number,
            case.title,
            str(case.client),
            case.get_case_type_display(),
            case.get_status_display(),
            case.responsible.get_full_name() if case.responsible else '',
            case.start_date.strftime('%d.%m.%Y') if case.start_date else '',
            case.end_date.strftime('%d.%m.%Y') if case.end_date else '',
            case.court,
            case.created_at.strftime('%d.%m.%Y %H:%M')
        ])

    return response


@staff_required
@login_required
def export_cases_excel(request):
    """Экспорт дел в Excel"""
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="cases_{timezone.now().strftime("%Y%m%d")}.xlsx"'

    wb = Workbook()
    ws = wb.active
    ws.title = "Дела"

    headers = ['ID', 'Номер дела', 'Название', 'Клиент', 'Тип', 'Статус',
               'Ответственный', 'Дата начала', 'Дата окончания', 'Суд', 'Дата создания']
    ws.append(headers)

    for case in Case.objects.all().select_related('client', 'responsible'):
        ws.append([
            case.id,
            case.case_number,
            case.title,
            str(case.client),
            case.get_case_type_display(),
            case.get_status_display(),
            case.responsible.get_full_name() if case.responsible else '',
            case.start_date.strftime('%d.%m.%Y') if case.start_date else '',
            case.end_date.strftime('%d.%m.%Y') if case.end_date else '',
            case.court,
            case.created_at.strftime('%d.%m.%Y %H:%M')
        ])

    for column in ws.columns:
        max_length = 0
        column_letter = column[0].column_letter
        for cell in column:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = min(max_length + 2, 50)
        ws.column_dimensions[column_letter].width = adjusted_width

    wb.save(response)
    return response


# ==================== БЫСТРЫЕ ДЕЙСТВИЯ ====================

@staff_required
@login_required
def quick_case_create(request):
    """Быстрое создание дела"""
    if request.method == 'POST':
        form = QuickCaseForm(request.POST)
        if form.is_valid():
            case = form.save()
            messages.success(request, f'Дело "{case.title}" создано')
            return redirect('case_detail', pk=case.pk)
    else:
        form = QuickCaseForm()

    context = {
        'form': form,
        'title': 'Быстрое создание дела'
    }
    return render(request, 'cases/quick_form.html', context)


@staff_required
@login_required
def quick_task_create(request):
    """Быстрое создание задачи"""
    if request.method == 'POST':
        form = QuickTaskForm(request.POST)
        if form.is_valid():
            task = form.save(commit=False)
            task.created_by = request.user
            task.scheduled_time = timezone.now()
            task.save()
            messages.success(request, f'Задача "{task.title}" создана')
            return redirect('task_list')
    else:
        form = QuickTaskForm(initial={
            'assigned_to': request.user,
            'due_date': timezone.now().date() + timedelta(days=3)
        })

    context = {
        'form': form,
        'title': 'Быстрое создание задачи'
    }
    return render(request, 'tasks/quick_form.html', context)