def delete_user(request, user_id):
    if not request.user.is_admin:
        raise PermissionError("admin only")
    return user_id
