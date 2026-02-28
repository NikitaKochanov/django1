from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.db.models import Q
from django.utils import timezone
from datetime import datetime, timedelta
from .models import *
from .forms import *
from hello.models import Case, Document, Invoice


from django.db import models
from .models import ClientProfile, ConsultationRequest, ClientMessage, CaseUpdate
from hello.models import Case, Document, Invoice, Appointment, Client

def home(request):
    """Главная страница"""
    return render(request, 'client_portal/home.html')


def services(request):
    """Страница услуг"""
    services_list = [
        {
            'title': 'Гражданские дела',
            'icon': 'fas fa-balance-scale',
            'description': 'Защита ваших гражданских прав, взыскание долгов, защита прав потребителей',
            'details': ['Взыскание долгов', 'Защита прав потребителей', 'Жилищные споры', 'Трудовые споры']
        },
        {
            'title': 'Уголовные дела',
            'icon': 'fas fa-gavel',
            'description': 'Защита на всех стадиях уголовного процесса, адвокат по уголовным делам',
            'details': ['Защита подозреваемых', 'Защита потерпевших', 'Апелляционные жалобы', 'УДО']
        },
        {
            'title': 'Семейные дела',
            'icon': 'fas fa-heart',
            'description': 'Расторжение брака, раздел имущества, алименты, определение места жительства детей',
            'details': ['Развод', 'Раздел имущества', 'Алименты', 'Определение порядка общения с детьми']
        },
        {
            'title': 'Наследственные дела',
            'icon': 'fas fa-landmark',
            'description': 'Оформление наследства, оспаривание завещания, раздел наследственного имущества',
            'details': ['Оформление наследства', 'Оспаривание завещания', 'Признание наследника недостойным']
        },
        {
            'title': 'Банкротство',
            'icon': 'fas fa-chart-line',
            'description': 'Банкротство физических и юридических лиц, защита от кредиторов',
            'details': ['Банкротство физических лиц', 'Банкротство ИП', 'Банкротство ООО']
        },
        {
            'title': 'Недвижимость',
            'icon': 'fas fa-home',
            'description': 'Сопровождение сделок с недвижимостью, земельные споры, разрешение строительства',
            'details': ['Купля-продажа', 'Ипотека', 'Дарение', 'Наследование недвижимости']
        },
    ]

    return render(request, 'client_portal/services.html', {'services': services_list})


def about(request):
    """О компании"""
    team = [
        {'name': 'Иванов Иван', 'position': 'Управляющий партнер', 'experience': '15 лет'},
        {'name': 'Петрова Анна', 'position': 'Старший юрист', 'experience': '10 лет'},
        {'name': 'Сидоров Алексей', 'position': 'Юрист по уголовным делам', 'experience': '8 лет'},
        {'name': 'Кузнецова Мария', 'position': 'Семейный юрист', 'experience': '12 лет'},
    ]

    stats = {
        'cases_won': 1500,
        'years_experience': 10,
        'clients': 2500,
        'success_rate': 95,
    }

    return render(request, 'client_portal/about.html', {'team': team, 'stats': stats})


def contact(request):
    """Контакты"""
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            # Здесь можно добавить отправку email
            messages.success(request, 'Ваше сообщение отправлено! Мы свяжемся с вами в ближайшее время.')
            return redirect('contact')
    else:
        form = ContactForm()

    contacts = {
        'address': 'г. Москва, ул. Тверская, д. 10, офис 305',
        'phone': '+7 (495) 123-45-67',
        'email': 'info@jurist-help.ru',
        'work_hours': 'Пн-Пт: 9:00-18:00, Сб: 10:00-15:00',
    }

    return render(request, 'client_portal/contact.html', {'form': form, 'contacts': contacts})


def consultation(request):
    """Заявка на консультацию"""
    if request.method == 'POST':
        form = ConsultationForm(request.POST)
        if form.is_valid():
            consultation_request = form.save()
            messages.success(request, 'Ваша заявка принята! Мы свяжемся с вами в течение 24 часов.')
            return redirect('consultation')
    else:
        form = ConsultationForm()
    return render(request, 'client_portal/consultation.html', {'form': form})


# client_portal/views.py
def client_login(request):
    """Вход в личный кабинет"""
    if request.user.is_authenticated:
        if request.user.is_staff or request.user.is_superuser:
            return redirect('dashboard')
        else:
            return redirect('client_dashboard')

    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        from django.contrib.auth import authenticate, login
        user = authenticate(request, username=username, password=password)

        if user is not None:
            # Если это админ, отправляем на админский вход
            if user.is_staff or user.is_superuser:
                messages.error(request, 'Для входа в панель управления используйте админский вход')
                return redirect('admin_login')

            # Проверяем, есть ли у пользователя профиль клиента
            try:
                ClientProfile.objects.get(user=user)
                login(request, user)
                return redirect('client_dashboard')
            except ClientProfile.DoesNotExist:
                messages.error(request, 'Доступ запрещен. Обратитесь к администратору.')
        else:
            messages.error(request, 'Неверное имя пользователя или пароль.')

    return render(request, '/auth/login.html')

def client_register(request):
    """Регистрация клиента"""
    if request.method == 'POST':
        form = ClientRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()

            # Создаем профиль клиента
            client = Client.objects.filter(
                email=user.email,
                first_name=user.first_name,
                last_name=user.last_name
            ).first()

            if not client:
                client = Client.objects.create(
                    first_name=user.first_name,
                    last_name=user.last_name,
                    email=user.email,
                    phone=form.cleaned_data['phone']
                )

            ClientProfile.objects.create(user=user, client=client)

            # Автоматический вход
            login(request, user)
            messages.success(request, 'Регистрация успешна! Добро пожаловать в личный кабинет.')
            return redirect('client_dashboard')
    else:
        form = ClientRegistrationForm()

    return render(request, 'client_portal/auth/register.html', {'form': form})


def client_logout(request):
    """Выход из личного кабинета"""
    logout(request)
    return redirect('client_home')

# client_portal/views.py - обновите функцию client_dashboard
@login_required
@login_required
def client_dashboard(request):
    """Личный кабинет клиента"""
    if request.user.is_staff or request.user.is_superuser:
        return redirect('dashboard')

    try:
        profile = ClientProfile.objects.get(user=request.user)
        client = profile.client

        # Получаем дела клиента
        cases = Case.objects.filter(client=client)
        active_cases = cases.filter(status__in=['new', 'in_progress', 'awaiting_documents', 'in_court'])

        # Статистика
        total_cases = cases.count()
        active_count = active_cases.count()
        completed_count = cases.filter(status='completed').count()

        # Последние документы
        recent_documents = Document.objects.filter(client=client).order_by('-created_at')[:5]

        # Предстоящие встречи
        upcoming_appointments = Appointment.objects.filter(
            client=client,
            start_time__gte=timezone.now()
        ).order_by('start_time')[:5]

        # Неоплаченные счета
        unpaid_invoices = Invoice.objects.filter(
            client=client,
            status__in=['sent', 'overdue']
        ).exclude(paid_amount__gte=models.F('total_amount'))[:5]

        # Обновления по делам (раскомментируйте, если используете)
        # recent_updates = CaseUpdate.objects.filter(
        #     case__in=cases
        # ).order_by('-created_at')[:10]

        # Непрочитанные сообщения
        unread_messages = ClientMessage.objects.filter(
            case__in=cases,
            is_read=False
        ).exclude(sender=request.user).count()

        context = {
            'profile': profile,
            'client': client,
            'cases': cases,
            'active_cases': active_cases,
            'recent_documents': recent_documents,
            'upcoming_appointments': upcoming_appointments,
            'unpaid_invoices': unpaid_invoices,
            'total_cases': total_cases,
            'active_count': active_count,
            'completed_count': completed_count,
            'unread_messages': unread_messages,
            'cases_in_court': cases.filter(status='in_court').count(),
        }

        return render(request, 'client_portal/dashboard.html', context)

    except ClientProfile.DoesNotExist:
        messages.error(request, 'Профиль клиента не найден.')
        return redirect('client_home')
# client_portal/views.py - обновите функцию client_login
def client_login(request):
    """Вход в личный кабинет"""
    if request.user.is_authenticated:
        if request.user.is_staff or request.user.is_superuser:
            return redirect('dashboard')
        else:
            return redirect('client_dashboard')

    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        from django.contrib.auth import authenticate, login
        user = authenticate(request, username=username, password=password)

        if user is not None:
            if user.is_staff or user.is_superuser:
                messages.error(request, 'Для входа в панель управления используйте админский вход')
                return redirect('admin_login')

            try:
                ClientProfile.objects.get(user=user)
                login(request, user)
                return redirect('client_dashboard')
            except ClientProfile.DoesNotExist:
                messages.error(request, 'Доступ запрещен. Обратитесь к администратору.')
        else:
            messages.error(request, 'Неверное имя пользователя или пароль.')

    return render(request, 'client_portal/auth/login.html')  # ★ Используем существующий шаблон

@login_required
def client_cases(request):
    """Список дел клиента"""
    try:
        profile = ClientProfile.objects.get(user=request.user)
        cases = Case.objects.filter(client=profile.client)

        # Фильтрация
        status_filter = request.GET.get('status', '')
        if status_filter:
            cases = cases.filter(status=status_filter)

        # Поиск
        search_query = request.GET.get('search', '')
        if search_query:
            cases = cases.filter(
                Q(title__icontains=search_query) |
                Q(case_number__icontains=search_query) |
                Q(description__icontains(search_query))
            )

        # СТАТИСТИКА
        total_cases = cases.count()
        in_progress_count = cases.filter(status='in_progress').count()
        in_court_count = cases.filter(status='in_court').count()
        completed_count = cases.filter(status='completed').count()

        context = {
            'cases': cases,
            'status_filter': status_filter,
            'search_query': search_query,
            'total_cases': total_cases,
            'in_progress_count': in_progress_count,
            'in_court_count': in_court_count,
            'completed_count': completed_count,
        }

        return render(request, 'client_portal/cases/list.html', context)

    except ClientProfile.DoesNotExist:
        messages.error(request, 'Профиль клиента не найден.')
        return redirect('client_home')


@login_required
def case_detail(request, pk):
    """Детальная информация о деле"""
    try:
        profile = ClientProfile.objects.get(user=request.user)
        case = get_object_or_404(Case, pk=pk, client=profile.client)

        # Получаем связанные данные
        documents = Document.objects.filter(case=case)
        appointments = Appointment.objects.filter(case=case).order_by('start_time')
        invoices = Invoice.objects.filter(case=case)

        # Обновления по делу (если используете)
        updates = CaseUpdate.objects.filter(case=case).order_by('-created_at')

        # Сообщения
        messages_list = ClientMessage.objects.filter(case=case).order_by('-created_at')

        # Отмечаем сообщения как прочитанные
        if request.user.is_authenticated:
            ClientMessage.objects.filter(
                case=case,
                is_read=False
            ).exclude(sender=request.user).update(is_read=True)

        # Обработка отправки сообщения
        if request.method == 'POST':
            form = ClientMessageForm(request.POST, request.FILES)
            if form.is_valid():
                message = form.save(commit=False)
                message.case = case
                message.sender = request.user
                message.save()
                messages.success(request, 'Сообщение отправлено!')
                return redirect('client_case_detail', pk=pk)
        else:
            form = ClientMessageForm()

        context = {
            'case': case,
            'documents': documents,
            'appointments': appointments,
            'invoices': invoices,
            'updates': updates,
            'messages_list': messages_list,
            'message_form': form,
            'today': timezone.now().date(),
        }

        return render(request, 'client_portal/cases/detail.html', context)

    except ClientProfile.DoesNotExist:
        messages.error(request, 'Профиль клиента не найден.')
        return redirect('client_home')

@login_required
def client_documents(request):
    """Документы клиента"""
    try:
        profile = ClientProfile.objects.get(user=request.user)
        documents = Document.objects.filter(client=profile.client)

        # Фильтрация по типу
        doc_type = request.GET.get('type', '')
        if doc_type:
            documents = documents.filter(document_type=doc_type)

        # Поиск
        search_query = request.GET.get('search', '')
        if search_query:
            documents = documents.filter(
                Q(title__icontains=search_query) |
                Q(description__icontains=search_query)
            )

        context = {
            'documents': documents,
            'doc_type': doc_type,
            'search_query': search_query,
        }

        return render(request, 'client_portal/documents/list.html', context)

    except ClientProfile.DoesNotExist:
        messages.error(request, 'Профиль клиента не найден.')
        return redirect('client_home')
@login_required
def client_invoices(request):
    """Счета клиента"""
    try:
        profile = ClientProfile.objects.get(user=request.user)
        invoices = Invoice.objects.filter(client=profile.client)

        # Фильтрация по статусу
        status_filter = request.GET.get('status', '')
        if status_filter:
            invoices = invoices.filter(status=status_filter)

        # Расчет общей суммы
        total_amount = invoices.aggregate(total=models.Sum('total_amount'))['total'] or 0
        total_paid = invoices.aggregate(total=models.Sum('paid_amount'))['total'] or 0
        total_due = total_amount - total_paid

        # Статистика по статусам
        paid_count = invoices.filter(status='paid').count()
        sent_count = invoices.filter(status='sent').count()
        overdue_count = invoices.filter(status='overdue').count()
        draft_count = invoices.filter(status='draft').count()

        context = {
            'invoices': invoices,
            'status_filter': status_filter,
            'total_amount': total_amount,
            'total_paid': total_paid,
            'total_due': total_due,
            'paid_count': paid_count,
            'sent_count': sent_count,
            'overdue_count': overdue_count,
            'draft_count': draft_count,
        }

        return render(request, 'client_portal/invoices/list.html', context)

    except ClientProfile.DoesNotExist:
        messages.error(request, 'Профиль клиента не найден.')
        return redirect('client_home')


@login_required
def client_messages(request):
    """Сообщения клиента"""
    try:
        profile = ClientProfile.objects.get(user=request.user)
        cases = Case.objects.filter(client=profile.client)

        # Группируем сообщения по делам
        messages_by_case = {}
        for case in cases:
            case_messages = ClientMessage.objects.filter(case=case).order_by('-created_at')
            if case_messages.exists():
                messages_by_case[case] = case_messages

        # Непрочитанные сообщения
        unread_count = ClientMessage.objects.filter(
            case__in=cases,
            is_read=False
        ).exclude(sender=request.user).count()

        context = {
            'messages_by_case': messages_by_case,
            'unread_count': unread_count,
        }

        return render(request, 'client_portal/messages/list.html', context)

    except ClientProfile.DoesNotExist:
        messages.error(request, 'Профиль клиента не найден.')
        return redirect('client_home')

@login_required
def client_profile(request):
    """Профиль клиента"""
    try:
        profile = ClientProfile.objects.get(user=request.user)

        if request.method == 'POST':
            # Обновление данных пользователя
            user = request.user
            user.first_name = request.POST.get('first_name', user.first_name)
            user.last_name = request.POST.get('last_name', user.last_name)
            user.email = request.POST.get('email', user.email)
            user.save()

            # Обновление данных клиента
            client = profile.client
            client.first_name = request.POST.get('first_name', client.first_name)
            client.last_name = request.POST.get('last_name', client.last_name)
            client.email = request.POST.get('email', client.email)
            client.phone = request.POST.get('phone', client.phone)
            client.save()

            messages.success(request, 'Профиль успешно обновлен!')
            return redirect('client_profile')

        context = {
            'profile': profile,
            'client': profile.client,
        }

        return render(request, 'client_portal/profile.html', context)

    except ClientProfile.DoesNotExist:
        messages.error(request, 'Профиль клиента не найден.')
        return redirect('client_home')


def select_login_type(request):
    """Страница выбора типа входа"""
    if request.user.is_authenticated:
        # Если уже залогинен, перенаправляем куда нужно
        if request.user.is_staff or request.user.is_superuser:
            return redirect('dashboard')
        else:
            return redirect('client_dashboard')

    return render(request, 'core/select_login_type.html')


# В client_portal/views.py, найдите функцию login_redirect:

def login_redirect(request):
    """Редирект после входа в систему"""
    if request.user.is_authenticated:
        if request.user.is_staff or request.user.is_superuser:
            return redirect('dashboard')  # Измените на 'dashboard' (а не 'admin_dashboard')
        else:
            return redirect('client_dashboard')
    return redirect('select_login_type')


def custom_logout(request):
    """Выход из системы"""
    logout(request)
    messages.success(request, 'Вы успешно вышли из системы')
    return redirect('client_home')


@login_required
def check_new_messages(request):
    """API для проверки новых сообщений"""
    try:
        profile = ClientProfile.objects.get(user=request.user)
        cases = Case.objects.filter(client=profile.client)

        unread_count = ClientMessage.objects.filter(
            case__in=cases,
            is_read=False
        ).exclude(sender=request.user).count()

        return JsonResponse({
            'unread_count': unread_count,
            'has_new': unread_count > 0
        })
    except:
        return JsonResponse({'unread_count': 0, 'has_new': False})

from django.shortcuts import render, redirect
from django.contrib.auth import logout
from django.contrib import messages
from django.contrib.auth.decorators import login_required


# ДОБАВЛЯЕМ проверку ко ВСЕМ функциям личного кабинета:


# ТАКУЮ ЖЕ ПРОВЕРКУ ДОБАВЬТЕ КО ВСЕМ ФУНКЦИЯМ:
# client_cases, case_detail, client_documents,
# client_invoices, client_messages, client_profile