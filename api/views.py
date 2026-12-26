from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Count, Q
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import AccessToken

from .models import KBEntry, QueryLog
from .permissions import IsAdminUser
from .serializers import (
    KBEntrySerializer,
    KBQuerySerializer,
    LoginSerializer,
    RegisterSerializer,
)


class RegisterView(APIView):
    """POST /api/auth/register/"""

    authentication_classes = []
    permission_classes = []

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # Atomic, so a failure never leaves a user with a half-set-up company.
        with transaction.atomic():
            user = User.objects.create_user(
                username=data['username'],
                email=data['email'],
                password=data['password'],
            )
            # The post_save signal has already created this row and its api_key.
            company = user.company
            company.company_name = data['company_name']
            company.save(update_fields=['company_name'])

        return Response(
            {
                'username': user.username,
                'company_name': company.company_name,
                'api_key': company.api_key,
                'access': str(AccessToken.for_user(user)),
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    """POST /api/auth/login/"""

    authentication_classes = []
    permission_classes = []

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = authenticate(request, **serializer.validated_data)
        if user is None:
            # Returned, not raised: with authentication_classes = [] DRF would
            # turn a raised AuthenticationFailed into a 403.
            return Response(
                {'detail': 'Invalid username or password.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        return Response(
            {
                'access': str(AccessToken.for_user(user)),
                'company_name': user.company.company_name,
                'api_key': user.company.api_key,
            }
        )


class KBQueryView(APIView):
    """POST /api/kb/query/ (uses the global JWT + IsAuthenticated defaults)"""

    def post(self, request):
        serializer = KBQuerySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        search_term = serializer.validated_data['search']
        company = request.user.company

        # Search and log together: if either fails, neither takes effect.
        with transaction.atomic():
            entries = list(
                KBEntry.objects.filter(
                    Q(question__icontains=search_term)
                    | Q(answer__icontains=search_term)
                ).order_by('id')
            )
            # Written even for zero results, because billing counts queries.
            QueryLog.objects.create(
                company=company,
                search_term=search_term,
                results_count=len(entries),
            )

        return Response(
            {
                'search': search_term,
                'count': len(entries),
                'results': KBEntrySerializer(entries, many=True).data,
            }
        )


class UsageSummaryView(APIView):
    """GET /api/admin/usage-summary/"""

    permission_classes = [IsAdminUser]

    def get(self, request):
        total = QueryLog.objects.aggregate(total=Count('id'))['total']
        active_companies = QueryLog.objects.values('company').distinct().count()
        top_search_terms = (
            QueryLog.objects.values('search_term')
            .annotate(count=Count('id'))
            .order_by('-count')[:5]
        )

        return Response(
            {
                'total_queries': total,
                'active_companies': active_companies,
                'top_search_terms': list(top_search_terms),
            }
        )
