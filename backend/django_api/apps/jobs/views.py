from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsServiceUser
from apps.jobs.models import JobPosting
from apps.jobs.serializers import JobPostingSerializer


class SessionAuthentication401(SessionAuthentication):
    def authenticate_header(self, request):
        return "Session"


class JobPostingListCreateView(APIView):
    authentication_classes = [SessionAuthentication401]
    permission_classes = [IsServiceUser]

    def get_queryset(self):
        return JobPosting.objects.filter(user=self.request.user)

    def get(self, request):
        serializer = JobPostingSerializer(self.get_queryset(), many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = JobPostingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(user=request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
