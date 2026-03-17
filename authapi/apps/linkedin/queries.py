from .models import SteelProfile


def get_or_create_steel_profile(user):
    profile, _ = SteelProfile.objects.get_or_create(user=user)
    return profile


def save_profile_id(user, profile_id):
    profile = get_or_create_steel_profile(user)
    profile.profile_id = profile_id
    profile.save()
    return profile


def get_profile_id(user):
    profile = get_or_create_steel_profile(user)
    return profile.profile_id
