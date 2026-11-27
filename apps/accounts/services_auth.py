from django.contrib.auth import update_session_auth_hash


def update_user_profile(user, merchant, first_name='', last_name='', phone_prefix='', phone_number=''):
    """Met à jour les informations du profil utilisateur et marchand."""
    user.first_name = first_name.strip()
    user.last_name = last_name.strip()
    user.save(update_fields=['first_name', 'last_name'])

    phone_prefix = phone_prefix.strip()
    phone_number = phone_number.strip()
    if phone_prefix and phone_number:
        merchant.phone = f"{phone_prefix}{phone_number}"
        merchant.save(update_fields=['phone'])


def update_user_email(user, new_email):
    """Met à jour l'email et synchronise le username et les team memberships."""
    cleaned_email = new_email.strip().lower()
    user.email = cleaned_email
    if user.username.lower() == user.email.lower() or '@' in user.username:
        user.username = cleaned_email
    user.save(update_fields=['email', 'username'])

    if hasattr(user, 'team_memberships'):
        user.team_memberships.update(email=cleaned_email)


def update_user_password(request, user, new_password):
    """Met à jour le mot de passe et préserve la session utilisateur."""
    user.set_password(new_password)
    user.save(update_fields=['password'])
    if request:
        update_session_auth_hash(request, user)
