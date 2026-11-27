from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages

from apps.accounts.decorators import merchant_admin_required
from apps.dashboard.utils import get_current_program
from apps.dashboard.forms import ProfileUpdateForm, EmailUpdateForm, PasswordUpdateForm
from apps.accounts.services_auth import update_user_profile, update_user_email, update_user_password


def _merchant_context(request):
    merchant = request.user.merchant_profile
    program, programs = get_current_program(request, merchant)
    return merchant, program, programs


@login_required
@merchant_admin_required
def account(request):
    merchant, program, programs = _merchant_context(request)

    if request.method == 'POST':
        form_type = request.POST.get('form_type')

        if form_type == 'profile':
            form = ProfileUpdateForm(request.POST)
            if form.is_valid():
                update_user_profile(
                    request.user,
                    merchant,
                    first_name=form.cleaned_data.get('first_name', ''),
                    last_name=form.cleaned_data.get('last_name', ''),
                    phone_prefix=form.cleaned_data.get('phone_prefix', ''),
                    phone_number=form.cleaned_data.get('phone_number', '')
                )
                messages.success(request, "Vos informations de profil ont été mises à jour.")
            else:
                for error in form.errors.values():
                    messages.error(request, error.as_text())
            return redirect(f"{request.path}?tab=profil")

        elif form_type == 'email':
            form = EmailUpdateForm(request.user, request.POST)
            if form.is_valid():
                update_user_email(request.user, form.cleaned_data['new_email'])
                messages.success(request, "Votre adresse email a été mise à jour avec succès.")
            else:
                # Display errors nicely
                for err_list in form.errors.values():
                    for err in err_list:
                        messages.error(request, err)
            return redirect(f"{request.path}?tab=securite")

        elif form_type == 'password':
            form = PasswordUpdateForm(request.user, request.POST)
            if form.is_valid():
                update_user_password(request, request.user, form.cleaned_data['new_password'])
                messages.success(request, "Votre mot de passe a été modifié avec succès.")
            else:
                for err_list in form.errors.values():
                    for err in err_list:
                        messages.error(request, err)
                # Form-level non-field errors (e.g. passwords don't match)
                for err in form.non_field_errors():
                    messages.error(request, err)
            return redirect(f"{request.path}?tab=securite")

    from apps.billing.services import ensure_merchant_subscription
    from apps.billing.models import SubscriptionPayment

    subscription = ensure_merchant_subscription(merchant)
    if subscription:
        subscription.mark_past_due_if_needed()
    payments = SubscriptionPayment.objects.filter(
        merchant=merchant, status='completed'
    ).select_related('plan')[:5]

    return render(request, 'dashboard/account.html', {
        'program': program,
        'subscription': subscription,
        'payments': payments,
    })


@login_required
def help_page(request):
    merchant, program, programs = _merchant_context(request)
    return render(request, 'dashboard/help.html', {'program': program})
