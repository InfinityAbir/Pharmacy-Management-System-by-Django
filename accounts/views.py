from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import render, redirect


# ---------------- Login View ----------------
def login_view(request):
    if request.user.is_authenticated:
        # ✅ Both admin & staff go to index (custom dashboard)
        return redirect("index")

    if request.method == "POST":
        username = request.POST['username']
        password = request.POST['password']

        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)
            messages.success(request, f"✅ Welcome, {user.username}!")

            # ✅ Both roles redirected to your custom dashboard
            return redirect("index")
        else:
            messages.error(request, "❌ Invalid username or password.")
            return render(request, 'accounts/login.html')

    return render(request, 'accounts/login.html')


# ---------------- Logout View ----------------
def logout_view(request):
    logout(request)
    messages.success(request, "✅ You have been logged out.")
    return redirect('login')


# ---------------- Profile View ----------------
@login_required
def profile_view(request):
    user = request.user

    if request.method == "POST":
        email = request.POST.get('email', '').strip()
        current_password = request.POST.get('current_password', '')
        new_password = request.POST.get('new_password', '')

        user.email = email

        if new_password:
            if not user.check_password(current_password):
                messages.error(request, "❌ Current password is incorrect.")
                return render(request, 'accounts/profile.html')
            user.set_password(new_password)
            user.save()
            update_session_auth_hash(request, user)
            messages.success(request, "✅ Password changed successfully.")
        else:
            user.save()
            messages.success(request, "✅ Profile updated.")

        return redirect('profile')

    return render(request, 'accounts/profile.html')
