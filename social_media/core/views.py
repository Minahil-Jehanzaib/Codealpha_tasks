from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.db.models import Q
from .models import Post, Comment, Profile, FriendRequest, Notification
from .forms import RegisterForm, PostForm, CommentForm, ProfileForm, SearchForm


def register_view(request):
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            Profile.objects.create(user=user)
            login(request, user)
            return redirect('home')
    else:
        form = RegisterForm()
    return render(request, 'core/register.html', {'form': form})


def login_view(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect('home')
        else:
            messages.error(request, "Invalid username or password.")
    return render(request, 'core/login.html')


def logout_view(request):
    logout(request)
    return redirect('login')


@login_required
def home(request):
    posts = Post.objects.all()
    form = PostForm()
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save(commit=False)
            post.user = request.user
            post.save()
            return redirect('home')
    unread_notifications = Notification.objects.filter(
        recipient=request.user, is_read=False).count()
    suggested_users = User.objects.exclude(
        id=request.user.id).exclude(
        id__in=Profile.objects.filter(
            followers=request.user).values_list('user', flat=True))[:5]
    return render(request, 'core/home.html', {
        'posts': posts,
        'form': form,
        'unread_notifications': unread_notifications,
        'suggested_users': suggested_users,
    })


@login_required
def post_detail(request, pk):
    post = get_object_or_404(Post, pk=pk)
    comments = post.comments.all()
    comment_form = CommentForm()
    if request.method == 'POST':
        comment_form = CommentForm(request.POST)
        if comment_form.is_valid():
            comment = comment_form.save(commit=False)
            comment.post = post
            comment.user = request.user
            comment.save()
            if post.user != request.user:
                Notification.objects.create(
                    recipient=post.user,
                    sender=request.user,
                    notification_type='comment',
                    post=post
                )
            return redirect('post_detail', pk=pk)
    return render(request, 'core/post_detail.html', {
        'post': post,
        'comments': comments,
        'comment_form': comment_form
    })


@login_required
def like_post(request, pk):
    post = get_object_or_404(Post, pk=pk)
    if request.user in post.likes.all():
        post.likes.remove(request.user)
    else:
        post.likes.add(request.user)
        if post.user != request.user:
            Notification.objects.create(
                recipient=post.user,
                sender=request.user,
                notification_type='like',
                post=post
            )
    return redirect(request.META.get('HTTP_REFERER', 'home'))


@login_required
def profile(request, username):
    user = get_object_or_404(User, username=username)
    profile = get_object_or_404(Profile, user=user)
    posts = Post.objects.filter(user=user)
    is_following = request.user in profile.followers.all()
    friend_request_sent = FriendRequest.objects.filter(
        from_user=request.user,
        to_user=user,
        status='pending'
    ).exists()
    friend_request_received = FriendRequest.objects.filter(
        from_user=user,
        to_user=request.user,
        status='pending'
    ).exists()
    are_friends = FriendRequest.objects.filter(
        Q(from_user=request.user, to_user=user) |
        Q(from_user=user, to_user=request.user),
        status='accepted'
    ).exists()
    return render(request, 'core/profile.html', {
        'profile': profile,
        'posts': posts,
        'is_following': is_following,
        'friend_request_sent': friend_request_sent,
        'friend_request_received': friend_request_received,
        'are_friends': are_friends,
    })


@login_required
def edit_profile(request):
    profile = get_object_or_404(Profile, user=request.user)
    if request.method == 'POST':
        form = ProfileForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Profile updated successfully!")
            return redirect('profile', username=request.user.username)
    else:
        form = ProfileForm(instance=profile)
    return render(request, 'core/edit_profile.html', {'form': form})


@login_required
def follow_user(request, username):
    user_to_follow = get_object_or_404(User, username=username)
    profile = get_object_or_404(Profile, user=user_to_follow)
    if request.user in profile.followers.all():
        profile.followers.remove(request.user)
    else:
        profile.followers.add(request.user)
        Notification.objects.create(
            recipient=user_to_follow,
            sender=request.user,
            notification_type='follow'
        )
    return redirect('profile', username=username)


@login_required
def delete_post(request, pk):
    post = get_object_or_404(Post, pk=pk)
    if post.user == request.user:
        post.delete()
    return redirect('home')


@login_required
def search_users(request):
    form = SearchForm(request.GET)
    users = []
    query = ''
    if form.is_valid():
        query = form.cleaned_data['query']
        users = User.objects.filter(
            Q(username__icontains=query) |
            Q(first_name__icontains=query) |
            Q(last_name__icontains=query)
        ).exclude(id=request.user.id)
    return render(request, 'core/search.html', {
        'form': form,
        'users': users,
        'query': query
    })


@login_required
def notifications(request):
    notifs = Notification.objects.filter(recipient=request.user)
    notifs.update(is_read=True)
    return render(request, 'core/notifications.html', {'notifications': notifs})


@login_required
def send_friend_request(request, username):
    to_user = get_object_or_404(User, username=username)
    friend_request, created = FriendRequest.objects.get_or_create(
        from_user=request.user,
        to_user=to_user
    )
    if created:
        Notification.objects.create(
            recipient=to_user,
            sender=request.user,
            notification_type='friend_request'
        )
        messages.success(request, f"Friend request sent to {to_user.username}!")
    return redirect('profile', username=username)


@login_required
def accept_friend_request(request, request_id):
    friend_request = get_object_or_404(FriendRequest, id=request_id)
    if friend_request.to_user == request.user:
        friend_request.status = 'accepted'
        friend_request.save()
        Notification.objects.create(
            recipient=friend_request.from_user,
            sender=request.user,
            notification_type='friend_accept'
        )
        messages.success(request, "Friend request accepted!")
    return redirect('notifications')


@login_required
def reject_friend_request(request, request_id):
    friend_request = get_object_or_404(FriendRequest, id=request_id)
    if friend_request.to_user == request.user:
        friend_request.status = 'rejected'
        friend_request.save()
    return redirect('notifications')